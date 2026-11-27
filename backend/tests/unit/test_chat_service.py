import pytest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.common.errors import AppError, ErrorCode
from app.services.chat_service import _build_messages


@pytest.fixture
def mocks(app):
    with (
        patch('app.services.chat_service._embedding_provider') as embed_provider,
        patch('app.services.chat_service.SemanticMemory') as semantic,
        patch('app.services.chat_service.Persona') as persona,
        patch('app.services.chat_service.MemoryService') as memory_svc,
        patch('app.services.chat_service.EmotionEngine') as emotion,
    ):
        embed_provider.embed.return_value = [[0.0] * 1536]
        persona.get_active.return_value = SimpleNamespace(content='')
        memory_svc.build_injection.return_value = ''
        emotion.get_emotion_modifier.return_value = ''
        yield SimpleNamespace(embed_provider=embed_provider, semantic=semantic)


def make_session():
    return SimpleNamespace(system_prompt='你是 Evan。', persona='evan')


def user_msg(text):
    return SimpleNamespace(
        role='user',
        content_text=text,
        content_json={'blocks': [{'type': 'text', 'text': text}]},
    )


def test_injects_semantic_memories(mocks):
    fake_memory = SimpleNamespace(
        occurred_at=datetime(2026, 11, 20, 10, 0),
        memory_type='conversation',
        content='用户感到很难过',
    )
    query = MagicMock()
    query.all.return_value = [fake_memory]
    mocks.semantic.search_similar.return_value = query

    messages = _build_messages(make_session(), [user_msg('我今天很难过')], 'u1', '/uploads')

    mocks.embed_provider.embed.assert_called_once_with(['我今天很难过'])
    kwargs = mocks.semantic.search_similar.call_args.kwargs
    assert kwargs['query_embedding'] == [0.0] * 1536
    assert '# 相关记忆' in messages[0]['content']
    assert '用户感到很难过' in messages[0]['content']


def test_skips_injection_on_embedding_failure(mocks):
    mocks.embed_provider.embed.side_effect = AppError(
        ErrorCode.EMBEDDING_REQUEST_FAILED, 'API 调用失败', 502
    )

    messages = _build_messages(make_session(), [user_msg('你好')], 'u1', '/uploads')

    assert '# 相关记忆' not in messages[0]['content']
    mocks.semantic.search_similar.assert_not_called()


def test_skips_retrieval_when_history_empty(mocks):
    _build_messages(make_session(), [], 'u1', '/uploads')

    mocks.embed_provider.embed.assert_not_called()
    mocks.semantic.search_similar.assert_not_called()


def test_injects_multiple_semantic_memories(mocks):
    """验证多条语义记忆都被正确注入"""
    memories = [
        SimpleNamespace(
            occurred_at=datetime(2026, 11, 20, 10, 0),
            memory_type='conversation',
            content='用户昨天提到了压力',
        ),
        SimpleNamespace(
            occurred_at=datetime(2026, 11, 19, 15, 30),
            memory_type='emotion',
            content='用户当时感到焦虑',
        ),
    ]
    query = MagicMock()
    query.all.return_value = memories
    mocks.semantic.search_similar.return_value = query

    messages = _build_messages(make_session(), [user_msg('今天还是压力大')], 'u1', '/uploads')

    system_prompt = messages[0]['content']
    assert '# 相关记忆' in system_prompt
    assert '[2026-11-20 10:00] conversation: 用户昨天提到了压力' in system_prompt
    assert '[2026-11-19 15:30] emotion: 用户当时感到焦虑' in system_prompt


def test_skips_injection_on_database_failure(mocks):
    """验证数据库查询失败时正确降级"""
    from sqlalchemy.exc import SQLAlchemyError

    query = MagicMock()
    query.all.side_effect = SQLAlchemyError('DB connection lost')
    mocks.semantic.search_similar.return_value = query

    messages = _build_messages(make_session(), [user_msg('你好')], 'u1', '/uploads')

    assert '# 相关记忆' not in messages[0]['content']


def test_no_semantic_memories_found(mocks):
    """验证没有检索结果时正确处理"""
    query = MagicMock()
    query.all.return_value = []  # 没有匹配的记忆
    mocks.semantic.search_similar.return_value = query

    messages = _build_messages(make_session(), [user_msg('随机问题')], 'u1', '/uploads')

    # semantic_memories_text 是空字符串，不会加入 parts
    assert '# 相关记忆' not in messages[0]['content']


def test_full_system_prompt_assembly(mocks):
    """验证完整的 system prompt 拼装（所有层都有内容）"""
    from app.services.chat_service import Persona, MemoryService, EmotionEngine

    # 准备数据
    with patch('app.services.chat_service.Persona') as persona_mock:
        with patch('app.services.chat_service.MemoryService') as memory_mock:
            with patch('app.services.chat_service.EmotionEngine') as emotion_mock:
                persona_mock.get_active.return_value = SimpleNamespace(content='你是个温柔的伴侣。')
                memory_mock.build_injection.return_value = '她很看重陪伴。'
                emotion_mock.get_emotion_modifier.return_value = '你现在有点想她。'

                fake_memory = SimpleNamespace(
                    occurred_at=datetime(2026, 11, 20, 10, 0),
                    memory_type='conversation',
                    content='她说过喜欢晚上聊天',
                )
                query = MagicMock()
                query.all.return_value = [fake_memory]
                mocks.semantic.search_similar.return_value = query

                messages = _build_messages(
                    make_session(),
                    [user_msg('晚上好')],
                    'u1',
                    '/uploads'
                )

                system_prompt = messages[0]['content']
                # 验证所有层都被注入
                assert '你是 Evan。' in system_prompt  # base_prompt
                assert '# 你的人格' in system_prompt
                assert '你是个温柔的伴侣。' in system_prompt
                assert '# 关于她的核心记忆' in system_prompt
                assert '她很看重陪伴。' in system_prompt
                assert '# 当前情绪' in system_prompt
                assert '你现在有点想她。' in system_prompt
                assert '# 相关记忆' in system_prompt
                assert '她说过喜欢晚上聊天' in system_prompt


def test_semantic_memory_format(mocks):
    """验证语义记忆的格式是否正确"""
    fake_memory = SimpleNamespace(
        occurred_at=datetime(2026, 11, 20, 14, 35),
        memory_type='user_preference',
        content='喜欢蓝色',
    )
    query = MagicMock()
    query.all.return_value = [fake_memory]
    mocks.semantic.search_similar.return_value = query

    messages = _build_messages(make_session(), [user_msg('什么是你的喜好')], 'u1', '/uploads')

    system_prompt = messages[0]['content']
    # 验证格式：[YYYY-MM-DD HH:MM] memory_type: content
    assert '[2026-11-20 14:35] user_preference: 喜欢蓝色' in system_prompt


def test_query_embedding_uses_latest_message(mocks):
    """验证用最新的用户消息进行 embedding"""
    messages_history = [
        user_msg('昨天的问题'),
        user_msg('最新的问题'),
    ]
    query = MagicMock()
    query.all.return_value = []
    mocks.semantic.search_similar.return_value = query

    _build_messages(make_session(), messages_history, 'u1', '/uploads')

    # 验证只对最后一条消息 embedding
    mocks.embed_provider.embed.assert_called_once_with(['最新的问题'])


def test_respects_rag_config_params(mocks):
    """验证 RAG 检索使用了配置参数（top_k、max_distance）"""
    query = MagicMock()
    query.all.return_value = []
    mocks.semantic.search_similar.return_value = query

    with patch('app.services.chat_service.current_app') as app_mock:
        app_mock.config = {'RAG_TOP_K': 7, 'RAG_MAX_DISTANCE': 0.65}

        _build_messages(make_session(), [user_msg('测试')], 'u1', '/uploads')

        # 验证调用时传入了正确的参数
        call_kwargs = mocks.semantic.search_similar.call_args.kwargs
        assert call_kwargs['top_k'] == 7
        assert call_kwargs['max_distance'] == 0.65