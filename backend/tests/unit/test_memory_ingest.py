import json
import pytest
from app.services.memory_ingest import summarize_segment
from app.common.errors import AppError

from datetime import datetime, timedelta
from types import SimpleNamespace

from app.services.memory_ingest import is_segment_closed, split_into_segments

BASE = datetime(2026, 11, 20, 10, 0)


def msg(minute, session='s1', role='user', content='测试消息'):
    return SimpleNamespace(
        id=f'{session}:m{minute}',
        session_id=session,
        created_at=BASE + timedelta(minutes=minute),
        role=role,
        content_text=content,
    )

def ids(segments):
    return [[m.id for m in seg] for seg in segments]


def test_empty_returns_no_segments():
    assert split_into_segments([]) == []


def test_messages_within_gap_stay_together():
    segs = split_into_segments([msg(0), msg(10), msg(35)])
    assert len(segs) == 1


def test_gap_exceeded_starts_new_segment():
    segs = split_into_segments([msg(0), msg(10), msg(41)])
    assert [len(s) for s in segs] == [2, 1]


def test_gap_exactly_equal_stays_together():
    segs = split_into_segments([msg(0), msg(30)])
    assert len(segs) == 1


def test_unsorted_input_is_sorted_first():
    segs = split_into_segments([msg(41), msg(0), msg(10)])
    assert ids(segs) == [['s1:m0', 's1:m10'], ['s1:m41']]


def test_different_sessions_never_share_a_segment():
    # 时间上交错、间隔都在 30 分钟内,但属于两个会话,必须分开
    segs = split_into_segments([msg(0, 's1'), msg(5, 's2'), msg(10, 's1')])
    assert ids(segs) == [['s1:m0', 's1:m10'], ['s2:m5']]


def test_is_segment_closed():
    seg = [msg(0), msg(10)]
    assert not is_segment_closed(seg, BASE + timedelta(minutes=40))
    assert is_segment_closed(seg, BASE + timedelta(minutes=41))

def test_summarize_segment_returns_structured_data(monkeypatch):
    fake_json = json.dumps({
        'content': '用户提到对猫过敏',
        'emotion': 'calm',
        'importance': 0.6,
        'memory_type': 'preference_note',
    })

    def fake_chat(messages, model):
        return fake_json

    monkeypatch.setattr('app.services.memory_ingest._llm.chat', fake_chat)

    msgs = [msg(0), msg(5)]
    result = summarize_segment(msgs)
    assert result['content'] == '用户提到对猫过敏'
    assert result['emotion'] == 'calm'
    assert result['importance'] == 0.6
    assert result['memory_type'] == 'preference_note'


def test_summarize_segment_rejects_invalid_emotion(monkeypatch):
    fake_json = json.dumps({
        'content': 'xxx',
        'emotion': 'unknown_emotion',
        'importance': 0.5,
        'memory_type': 'fact',
    })
    monkeypatch.setattr('app.services.memory_ingest._llm.chat', lambda m, model: fake_json)

    with pytest.raises(AppError, match='LLM 返回格式错误'):
        summarize_segment([msg(0)])