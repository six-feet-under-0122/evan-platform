"""
消息取数测试

重点：工作记忆 bug 回归测试
—— find_recent_by_session 必须返回"最近"的 N 条，且时间正序（旧→新）。
"""
from datetime import datetime, timedelta

import pytest

from app.extensions import db
from app.models.message import Message
from app.models.session import Session


@pytest.mark.integration
class TestFindRecentBySession:

    def test_find_recent_returns_latest_in_order(self, app, test_user):
        """
        回归测试：锁住之前的工作记忆 bug。

        原 bug：用 asc()+limit(20) 取成了"最早"的 20 条。
        正确：取"最近"的 20 条，且正序（旧→新）喂给 LLM。
        """
        with app.app_context():
            # 造一个 session
            session = Session(user_id=test_user.id, title='测试会话')
            db.session.add(session)
            db.session.commit()

            # 造 25 条消息，内容是序号 0~24，created_at 递增保证顺序确定
            base = datetime(2026, 1, 1, 0, 0, 0)
            for i in range(25):
                db.session.add(Message(
                    session_id=session.id,
                    user_id=test_user.id,
                    role='user',
                    content_json={'blocks': [{'type': 'text', 'text': str(i)}]},
                    content_text=str(i),
                    created_at=base + timedelta(minutes=i),
                ))
            db.session.commit()

            # 取最近 20 条
            recent = Message.find_recent_by_session(session.id, limit=20)

            texts = [m.content_text for m in recent]
            # 1) 数量对
            assert len(recent) == 20
            # 2) 拿到的是"最近"20 条 → 5~24（原 bug 会是 0~19）
            assert texts == [str(i) for i in range(5, 25)]
            # 3) 正序（旧→新）
            assert texts[0] == '5'
            assert texts[-1] == '24'

    def test_find_recent_fewer_than_limit(self, app, test_user):
        """消息数少于 limit：全部返回，仍是正序。"""
        with app.app_context():
            session = Session(user_id=test_user.id, title='会话少')
            db.session.add(session)
            db.session.commit()

            base = datetime(2026, 1, 1, 0, 0, 0)
            for i in range(3):
                db.session.add(Message(
                    session_id=session.id,
                    user_id=test_user.id,
                    role='user',
                    content_json={'blocks': [{'type': 'text', 'text': str(i)}]},
                    content_text=str(i),
                    created_at=base + timedelta(minutes=i),
                ))
            db.session.commit()

            recent = Message.find_recent_by_session(session.id, limit=20)
            texts = [m.content_text for m in recent]
            assert texts == ['0', '1', '2']
