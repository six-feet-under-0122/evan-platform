
import json
from datetime import datetime, timedelta

from flask import current_app
from sqlalchemy.exc import SQLAlchemyError
from app.common.errors import AppError
from app.extensions import db
from app.models.emotion_state import Emotion
from app.models.message import Message
from app.models.semantic_memory import SemanticMemory, SemanticMemoryType
from app.providers.embedding.chatanywhere import ChatAnywhereEmbeddingProvider
from app.providers.llm.chatanywhere import ChatAnywhereProvider

_embedding_provider = ChatAnywhereEmbeddingProvider()
_llm = ChatAnywhereProvider()

SUMMARY_PROMPT_TEMPLATE = """你是 Evan 的记忆系统。请将下面这段对话总结成一条完整记忆,用 JSON 格式返回。

对话内容:
{conversation}

要求:
1. content: 总结成一句话或一小段,保留关键信息(人物、偏好、事件、情绪)
2. emotion: Evan 在这段对话中的情绪（不是用户的情绪），从 {emotions} 中选一个最贴合的
3. importance: 0-1 的浮点数,越重要(涉及偏好/目标/关系)越接近 1
4. memory_type: 从 {memory_types} 中选一个

只返回 JSON,不要有其他文字:
{{"content": "...", "emotion": "...", "importance": 0.x, "memory_type": "..."}}"""



SEGMENT_GAP = timedelta(minutes=30)


def split_into_segments(messages, gap=SEGMENT_GAP):
    """
    把消息切成若干段,一段只属于一个会话。
    先按 (session_id, created_at) 排序,再切:会话变了,或相邻两条间隔超过 gap,
    就开新的一段(恰好等于 gap 算同一段)。
    """
    ordered = sorted(messages, key=lambda m: (m.session_id, m.created_at))
    segments = []
    for msg in ordered:
        last = segments[-1][-1] if segments else None
        if (
            last is not None
            and last.session_id == msg.session_id
            and msg.created_at - last.created_at <= gap
        ):
            segments[-1].append(msg)
        else:
            segments.append([msg])
    return segments


def is_segment_closed(segment, now, gap=SEGMENT_GAP):
    """最后一条消息距 now 超过 gap,说明这段话题已结束,可以 ingest。"""
    return now - segment[-1].created_at > gap


def summarize_segment(messages: list, model: str = 'gpt-4o-mini') -> dict:
    """
    调用 LLM 将一段消息总结成结构化记忆。
    返回 dict: {content, emotion, importance, memory_type}
    失败时抛 AppError。
    """
    # 拼对话文本:每条消息一行 "角色: 内容"
    lines = []
    for m in messages:
        role_label = {'user': '用户', 'assistant': 'Evan'}.get(m.role, m.role)
        lines.append(f'{role_label}: {m.content_text}')
    conversation = '\n'.join(lines)

    prompt = SUMMARY_PROMPT_TEMPLATE.format(
        conversation=conversation,
        emotions=', '.join(Emotion.ALL),
        memory_types=', '.join(SemanticMemoryType.ALL),
    )

    try:
        reply = _llm.chat([{'role': 'user', 'content': prompt}], model)
        data = json.loads(reply.strip())

        # 校验字段
        assert 'content' in data and isinstance(data['content'], str)
        assert data.get('emotion') in Emotion.ALL
        assert data.get('memory_type') in SemanticMemoryType.ALL
        assert isinstance(data.get('importance'), (int, float)) and 0 <= data['importance'] <= 1

        return data

    except (json.JSONDecodeError, AssertionError, KeyError) as e:
        raise AppError('SUMMARY_INVALID_JSON', f'LLM 返回格式错误: {e}', 500)
    except AppError:
        raise  # LLM 调用本身的超时/失败,直接上抛


def ingest_memories(user_id: str, start_time=None, end_time=None, model: str = 'gpt-4o-mini'):
    """
    批量 ingest:读消息 → 切段 → 总结 → embed → 写入。

    Args:
        user_id: 用户 id
        start_time / end_time: 时间范围,None 表示不限
        model: 总结用的 LLM 模型

    Returns:
        创建的记忆数量
    """
    # 1. 读已处理的消息 id
    processed_ids = SemanticMemory.get_processed_message_ids(user_id)

    # 2. 读未处理的消息
    if start_time or end_time:
        messages = Message.find_by_user_time_range(user_id, start_time, end_time).all()
        # 过滤掉已处理的
        messages = [m for m in messages if m.id not in processed_ids]
    else:
        messages = Message.find_unprocessed_by_user(user_id, processed_ids).all()

    if not messages:
        return 0

    # 3. 切段,只保留已关闭的段
    now = datetime.utcnow()
    segments = split_into_segments(messages)
    closed_segments = [seg for seg in segments if is_segment_closed(seg, now)]

    if not closed_segments:
        return 0

    # 4. 逐段:总结 → embed → 写入,每段成功后立即 commit
    created_count = 0
    for seg in closed_segments:
        try:
            summary = summarize_segment(seg, model)
            embedding = _embedding_provider.embed([summary['content']])[0]

            db.session.add(SemanticMemory(
                user_id=user_id,
                content=summary['content'],
                embedding=embedding,
                memory_type=summary['memory_type'],
                emotion=summary.get('emotion'),
                importance=summary['importance'],
                occurred_at=seg[0].created_at,
                session_id=seg[0].session_id,
                source_message_ids=[m.id for m in seg],
                embedding_model=current_app.config['EMBEDDING_MODEL'],
            ))
            db.session.commit()
            created_count += 1

        except AppError as e:
            current_app.logger.warning(f'Failed to ingest segment: {e}')
        except SQLAlchemyError as e:
            db.session.rollback()
            current_app.logger.warning(f'Failed to write segment: {e}')

    return created_count