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