from typing import Generator
from datetime import datetime
from flask import current_app
from app.models.message import Message
from app.models.file import File
from app.models.persona import Persona
from app.models.user_state_snapshot import UserStateSnapshot
from app.services.message_service import MessageService
from app.services.session_service import SessionService
from app.services.memory_service import MemoryService
from app.services.emotion_engine import EmotionEngine
from app.services.episodic_memory_service import EpisodicMemoryService
from app.providers.llm.chatanywhere import ChatAnywhereProvider, blocks_to_openai_content
from app.common.errors import AppError, ErrorCode
from app.models.semantic_memory import SemanticMemory
from app.providers.embedding.chatanywhere import ChatAnywhereEmbeddingProvider

from sqlalchemy.exc import SQLAlchemyError
from app.extensions import db

_embedding_provider = ChatAnywhereEmbeddingProvider()
_provider = ChatAnywhereProvider()


class ChatService:

    @staticmethod
    def run_turn(session_id: str, user_id: str,
                 user_text: str, model: str,
                 file_id: str = None) -> Message:  # ← 新增 file_id 参数

        # 1. 验证 session 归属
        session = SessionService.get_or_404(session_id, user_id)

        # 2. 【Phase 1 集成】更新 Evan 的情绪状态，并获取用户情绪
        user_emotions = EmotionEngine.update_emotion(user_id, user_text)

        # 3. 组装用户消息的 blocks
        blocks = [{'type': 'text', 'text': user_text}]

        if file_id:
            # 找到文件记录，把图片信息加进 blocks
            file = File.find_by_id(file_id)
            if not file or file.user_id != user_id:
                raise AppError(ErrorCode.NOT_FOUND, '文件不存在或无权访问', 404)

            blocks.append({
                'type': 'image',
                'file_id': file.id,
                'storage_path': file.storage_path,  # 磁盘路径（给 provider 读文件用）
                'content_type': file.content_type,  # 'image/png'（给 base64 前缀用）
                #provider之后会从block里面拿地址id什么的再转换成base64(暂时)
                'filename': file.filename,
            })

        # 4. 保存用户消息
        user_msg = MessageService.create(
            session_id=session_id,
            user_id=user_id,
            role='user',
            content_json={'blocks': blocks},
            content_text=user_text,  # 纯文本冗余（图片不计入纯文本）
        )

        # 4.5 创建用户状态快照（记录该消息时的用户情绪）
        if user_emotions:
            UserStateSnapshot.create_from_emotions(
                user_id=user_id,
                user_emotions=user_emotions,
                source='chat',
                related_message_id=user_msg.id,
            )

            # 同时创建情景记忆
            # 标题：从用户消息中提取前 50 个字符
            title = user_text[:50].replace('\n', ' ').strip()
            if len(user_text) > 50:
                title += '...'

            # 强度：根据情绪强度平均值计算
            avg_intensity = sum(e.get('intensity', 0.5) for e in user_emotions) / len(user_emotions)
            strength = min(1.0, avg_intensity)

            EpisodicMemoryService.create(
                user_id=user_id,
                title=title,
                description=user_text,
                event_time=datetime.utcnow(),
                emotions=user_emotions,
                strength=strength,
                source='chat',
                related_message_id=user_msg.id,
            )

        # 5. 拉取最近 20 条历史，组装成 LLM 格式（注入记忆和情绪）
        history = MessageService.list_recent_by_session(session_id, limit=20)
        messages = _build_messages(session, history, user_id, current_app.config['UPLOAD_FOLDER'])

        # 6. 调用 LLM
        reply_text = _provider.chat(messages, model)

        # 7. 保存 assistant 回复
        assistant_msg = MessageService.create(
            session_id=session_id,
            user_id=user_id,
            role='assistant',
            content_json={'blocks': [{'type': 'text', 'text': reply_text}]},
            content_text=reply_text,
            model=model,
        )

        return user_msg, assistant_msg

    @staticmethod
    def run_turn_stream(session_id: str, user_id: str,
                        user_text: str, model: str,
                        file_id: str = None) -> Generator[str, None, None]:

        import json

        # 1. 验证 session 归属
        session = SessionService.get_or_404(session_id, user_id)

        # 2. 【Phase 1 集成】更新 Evan 的情绪状态，并获取用户情绪
        user_emotions = EmotionEngine.update_emotion(user_id, user_text)

        # 3. 组装用户消息 blocks
        blocks = [{'type': 'text', 'text': user_text}]

        if file_id:
            file = File.find_by_id(file_id)
            if not file or file.user_id != user_id:
                raise AppError(ErrorCode.NOT_FOUND, '文件不存在或无权访问', 404)
            blocks.append({
                'type': 'image',
                'file_id': file.id,
                'storage_path': file.storage_path,
                'content_type': file.content_type,
                'filename': file.filename,
            })

        # 4. 保存用户消息
        user_msg = MessageService.create(
            session_id=session_id,
            user_id=user_id,
            role='user',
            content_json={'blocks': blocks},
            content_text=user_text,
        )

        # 4.5 创建用户状态快照（记录该消息时的用户情绪）
        if user_emotions:
            UserStateSnapshot.create_from_emotions(
                user_id=user_id,
                user_emotions=user_emotions,
                source='chat',
                related_message_id=user_msg.id,
            )

            # 同时创建情景记忆
            title = user_text[:50].replace('\n', ' ').strip()
            if len(user_text) > 50:
                title += '...'

            avg_intensity = sum(e.get('intensity', 0.5) for e in user_emotions) / len(user_emotions)
            strength = min(1.0, avg_intensity)

            EpisodicMemoryService.create(
                user_id=user_id,
                title=title,
                description=user_text,
                event_time=datetime.utcnow(),
                emotions=user_emotions,
                strength=strength,
                source='chat',
                related_message_id=user_msg.id,
            )
            # current_app.logger.info(f'【快照创建】user_id={user_id}, 快照数据={user_emotions}')

        yield json.dumps({'user_message': user_msg.to_dict()}, ensure_ascii=False)

        # 5. 拉取历史，组装 LLM 格式（注入记忆和情绪）
        history = MessageService.list_recent_by_session(session_id, limit=20)
        messages = _build_messages(session, history, user_id, current_app.config['UPLOAD_FOLDER'])

        # 6. 流式调用 LLM，边收边 yield，同时拼接完整回复
        full_reply = []
        for chunk in _provider.stream(messages, model):
            full_reply.append(chunk)
            yield json.dumps({'chunk': chunk}, ensure_ascii=False)

        # 7. 流结束后，把完整回复存库
        reply_text = ''.join(full_reply)
        assistant_msg = MessageService.create(
            session_id=session_id,
            user_id=user_id,
            role='assistant',
            content_json={'blocks': [{'type': 'text', 'text': reply_text}]},
            content_text=reply_text,
            model=model,
        )
        yield json.dumps({'assistant_message': assistant_msg.to_dict()}, ensure_ascii=False)


def _build_messages(session, history: list, user_id: str, upload_folder: str) -> list:
    """
    把数据库里的消息组装成 LLM API 需要的格式

    【Phase 1 核心改动】注入五层 system prompt：
    1. 基础层：session 级别的自定义指令
    2. 人格层（Persona）：Evan 是谁
    3. 核心记忆层（CoreMemory）：关于用户的永久记忆
    4. 情绪层（EmotionState）：Evan 当前的情绪状态
    5. 语义记忆层（SemanticMemory）：按最新一条用户消息检索的相关记忆，检索失败时跳过
    """
    messages = []

    # ============ 构建增强版 system prompt ============

    # 第一层：基础 system prompt（session 级别，可自定义）
    base_prompt = session.system_prompt or '你是 Evan，一个智能助理。'

    # 第二层：人格定义（从数据库加载，支持用户自定义）
    persona_name = getattr(session, 'persona', 'evan')  # session 可指定用哪个人格
    persona = Persona.get_active(user_id, persona_name)
    persona_content = persona.content if persona else ''

    # 第三层：核心记忆注入（关于用户的永久记忆）
    memory_injection = MemoryService.build_injection(user_id, max_chars=1500)

    # 第三层加强版：情景记忆注入（最近的重要经历）
    episodic_injection = EpisodicMemoryService.build_injection(user_id, days=7, max_chars=1000)

    # 第四层：情绪修饰符（当前情绪状态影响语气）
    emotion_modifier = EmotionEngine.get_emotion_modifier(user_id)

    # 第五层:语义记忆检索(RAG)。检索失败只跳过注入,不影响聊天。
    semantic_memories_text = ''
    query_text = history[-1].content_text if history and history[-1].role == 'user' else ''
    if query_text:
        try:
            # current_app.logger.info(f'【RAG检索开始】查询="{query_text[:50]}"')
            query_embedding = _embedding_provider.embed([query_text])[0]
            similar = SemanticMemory.search_similar(
                user_id=user_id,
                query_embedding=query_embedding,
                top_k=current_app.config['RAG_TOP_K'],
                max_distance=current_app.config['RAG_MAX_DISTANCE'],
            ).all()
            # current_app.logger.info(f'【RAG检索结果】命中={len(similar)}条')
        except AppError as e:
            current_app.logger.warning('【RAG检索异常】embedding失败: %s', e)
            similar = []
        except SQLAlchemyError as e:
            db.session.rollback()
            current_app.logger.warning('【RAG检索异常】数据库查询失败: %s', e)
            similar = []
        semantic_memories_text = '\n'.join(
            f'[{m.occurred_at:%Y-%m-%d %H:%M}] {m.memory_type}: {m.content}' for m in similar
        )
        # if similar:
        #     current_app.logger.info(f'【RAG检索】注入了={len(similar)}条记忆')

    # 拼装完整 system prompt
    parts = [base_prompt]

    if persona_content:
        parts.append('\n\n# 你的人格\n' + persona_content)

    if memory_injection:
        parts.append('\n\n# 关于她的核心记忆\n' + memory_injection)

    if episodic_injection:
        parts.append('\n\n# 她最近的重要经历\n' + episodic_injection)

    if emotion_modifier:
        parts.append('\n\n# 当前情绪\n' + emotion_modifier)

    if semantic_memories_text:
        parts.append('\n\n# 相关记忆\n' + semantic_memories_text)

    system_prompt = '\n'.join(parts)
    messages.append({'role': 'system', 'content': system_prompt})

    # 【调试日志】输出完整的 system_prompt，这是 LLM 看到的所有注入内容
    # current_app.logger.info(f'【System Prompt】\n{system_prompt}\n【End】')

    for msg in history:
        if msg.role not in ('user', 'assistant'):
            continue

        blocks = msg.content_json.get('blocks', [])

        # 判断这条消息有没有图片
        has_image = any(b['type'] == 'image' for b in blocks)

        if has_image:
            # 有图片：用 blocks 转换成 OpenAI 视觉格式（content 是列表）
            content = blocks_to_openai_content(blocks, upload_folder)
        else:
            # 纯文本：content 直接是字符串（省 token）
            content = msg.content_text or ''

        messages.append({'role': msg.role, 'content': content})

    return messages
