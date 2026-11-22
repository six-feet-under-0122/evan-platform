
"""
ingest_memories 的 postgres 集成测试

需要 TEST_DATABASE_URL 指向名字以 _test 结尾的 postgres 库，否则跳过。
数据全部由测试造，LLM 和 embedding 用 monkeypatch 替换，不调外部 API。
"""
import json
import os
from datetime import datetime, timedelta

import pytest
from flask import current_app
from sqlalchemy.engine import make_url

from app import create_app
from app.common.errors import AppError, ErrorCode
from app.config import TestingConfig, config
from app.extensions import db
from app.models.message import Message
from app.models.semantic_memory import SemanticMemory
from app.models.session import Session
from app.models.user import User
from app.providers.embedding.chatanywhere import ChatAnywhereEmbeddingProvider
from app.providers.llm.chatanywhere import ChatAnywhereProvider
from app.services.memory_ingest import ingest_memories

pytestmark = [pytest.mark.integration, pytest.mark.pg]


class PgTestConfig(TestingConfig):
    SQLALCHEMY_DATABASE_URI = os.environ.get('TEST_DATABASE_URL', '')


config['pgtest'] = PgTestConfig


def _assert_test_database(url_str):
    url = make_url(url_str)
    if url.get_backend_name() != 'postgresql' or not (url.database or '').endswith('_test'):
        pytest.exit(
            f'拒绝运行：TEST_DATABASE_URL 必须是 postgres 且库名以 _test 结尾，当前库名是 {url.database}',
            returncode=2,
        )


@pytest.fixture
def pg_app():
    url = os.environ.get('TEST_DATABASE_URL')
    if not url:
        pytest.skip('未设置 TEST_DATABASE_URL')
    _assert_test_database(url)

    app = create_app('pgtest')
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def seeded(pg_app):
    now = datetime.utcnow()
    base = now - timedelta(hours=3)

    user = User(username='pg_ingest_user', email='pg_ingest@example.com', display_name='pg 测试')
    user.set_password('test-pass-123')
    db.session.add(user)
    db.session.flush()

    session_a = Session(user_id=user.id, title='会话A')
    session_b = Session(user_id=user.id, title='会话B')
    db.session.add_all([session_a, session_b])
    db.session.flush()

    def add(session, when, text):
        msg = Message(
            session_id=session.id,
            user_id=user.id,
            role='user',
            content_json={'blocks': [{'type': 'text', 'text': text}]},
            content_text=text,
            created_at=when,
        )
        db.session.add(msg)
        return msg

    # 三段已关闭：A 前半、A 后半（间隔 55 分钟）、B 单独一条（和 A 时间交错但属于另一会话）
    closed = [
        add(session_a, base, 'A1-a'),
        add(session_a, base + timedelta(minutes=5), 'A1-b'),
        add(session_a, base + timedelta(minutes=60), 'A2-a'),
        add(session_a, base + timedelta(minutes=70), 'A2-b'),
        add(session_a, base + timedelta(minutes=80), 'A2-c'),
        add(session_b, base + timedelta(minutes=2), 'B1-a'),
    ]
    # 一段未关闭：5 分钟前才发的消息，应当留到下次
    open_msg = add(session_a, now - timedelta(minutes=5), 'A-未关闭')
    db.session.commit()

    return {
        'user_id': user.id,
        'closed_ids': {m.id for m in closed},
        'open_id': open_msg.id,
    }


@pytest.fixture
def fake_providers(monkeypatch):
    calls = {'llm': 0, 'embed': 0}
    fail_on_embed_call = set()

    def fake_chat(self, messages, model, **kwargs):
        calls['llm'] += 1
        return json.dumps({
            'content': f'总结{calls["llm"]}',
            'emotion': 'calm',
            'importance': 0.5,
            'memory_type': 'conversation',
        }, ensure_ascii=False)

    def fake_embed(self, texts, model=None):
        calls['embed'] += 1
        if calls['embed'] in fail_on_embed_call:
            raise AppError(ErrorCode.EMBEDDING_REQUEST_FAILED, '模拟 embedding 失败', 502)
        return [[0.01] * 1536 for _ in texts]

    monkeypatch.setattr(ChatAnywhereProvider, 'chat', fake_chat)
    monkeypatch.setattr(ChatAnywhereEmbeddingProvider, 'embed', fake_embed)
    return calls, fail_on_embed_call


def test_writes_only_closed_segments(seeded, fake_providers):
    count = ingest_memories(seeded['user_id'])

    assert count == 3
    rows = SemanticMemory.query.filter_by(user_id=seeded['user_id']).all()
    written = set()
    for row in rows:
        written.update(row.source_message_ids)
    assert written == seeded['closed_ids']
    assert seeded['open_id'] not in written


def test_vector_dim_and_model_recorded(seeded, fake_providers):
    ingest_memories(seeded['user_id'])

    for row in SemanticMemory.query.all():
        assert len(row.embedding) == 1536
        assert row.embedding_model == current_app.config['EMBEDDING_MODEL']


def test_second_run_writes_nothing_and_calls_no_api(seeded, fake_providers):
    calls, _ = fake_providers
    ingest_memories(seeded['user_id'])
    before = dict(calls)

    assert ingest_memories(seeded['user_id']) == 0
    assert calls == before
    assert SemanticMemory.query.count() == 3



def test_failed_segment_does_not_block_others_and_is_retried(seeded, fake_providers):
    _, fail_on = fake_providers
    fail_on.add(2)

    assert ingest_memories(seeded['user_id']) == 2
    assert SemanticMemory.query.count() == 2

    fail_on.clear()
    assert ingest_memories(seeded['user_id']) == 1
    assert SemanticMemory.query.count() == 3

def _unit(*dims):
    vec = [0.0] * 1536
    for i, v in enumerate(dims):
        vec[i] = v
    return vec

@pytest.fixture
def search_user(pg_app):
    user = User(username='pg_search_user', email='pg_search@example.com', display_name='pg 检索')
    user.set_password('test-pass-123')
    other = User(username='pg_search_other', email='pg_search_other@example.com', display_name='别人')
    other.set_password('test-pass-123')
    db.session.add_all([user, other])
    db.session.flush()

    def mem(owner, content, vec):
        return SemanticMemory(
            user_id=owner.id,
            content=content,
            embedding=vec,
            memory_type='conversation',
            importance=0.5,
            occurred_at=datetime.utcnow(),
            embedding_model='test-model',
        )

    db.session.add_all([
        mem(user, 'near', _unit(1.0)),
        mem(user, 'mid', _unit(1.0, 1.0)),
        mem(user, 'far', _unit(0.0, 1.0)),
        mem(other, 'other-user-near', _unit(1.0)),
    ])
    db.session.commit()
    return user.id

QUERY = _unit(1.0)

def test_search_similar_orders_by_distance_and_scopes_user(search_user):
    rows = SemanticMemory.search_similar(search_user, QUERY, top_k=5).all()
    assert [r.content for r in rows] == ['near', 'mid', 'far']


def test_search_similar_max_distance_with_limit(search_user):
    rows = SemanticMemory.search_similar(
        search_user, QUERY, top_k=5, max_distance=0.5
    ).all()
    assert [r.content for r in rows] == ['near', 'mid']

    rows = SemanticMemory.search_similar(
        search_user, QUERY, top_k=1, max_distance=0.5
    ).all()
    assert [r.content for r in rows] == ['near']
