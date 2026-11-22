import uuid
from datetime import datetime
from app.extensions import db


class Message(db.Model):
    __tablename__ = 'messages'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    session_id = db.Column(
        db.String(36),
        db.ForeignKey('sessions.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.String(36),
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )

    role = db.Column(db.String(20), nullable=False)  # user / assistant / system / tool
    content_json = db.Column(db.JSON, nullable=False)  # blocks 结构
    content_text = db.Column(db.Text, nullable=True)  # 纯文本冗余，方便搜索

    model = db.Column(db.String(100), nullable=True)  # 生成时用的模型，user 消息为 None

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    # 额，外键连接+relationship连接+backref双向+messages.session.name链式调用对面表的数据；
    # session = db.relationship('Session', backref='messages')
    # 这句话的意思就是在Massage里塞了session,在Session里塞了messages 然后非必要不连接省内存

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'session_id': self.session_id,
            'user_id': self.user_id,
            'role': self.role,
            'content_json': self.content_json,
            'content_text': self.content_text,
            'model': self.model,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

    @classmethod
    def find_by_session(cls, session_id: str, limit: int = 50, before_id: str = None):
        # 前端无限滚动专用：正序 + before_id 游标，从旧到新一页页往上翻
        q = cls.query.filter_by(session_id=session_id)
        if before_id:
            # 无限滚动：拿比 before_id 更早的消息
            anchor = cls.query.get(before_id)
            if anchor:
                q = q.filter(cls.created_at < anchor.created_at)
        return q.order_by(cls.created_at.asc()).limit(limit)

    @classmethod
    def find_recent_by_session(cls, session_id: str, limit: int = 20):
        """
        取某 session 最近的 limit 条消息，返回时间正序（旧→新）。

        给 LLM 当"工作记忆"用，和 find_by_session 的区别：
        - find_by_session：前端翻聊天记录，正序 + before_id 游标分页
        - 这个：只要最近 N 条，先 desc + limit 取到最近的，再 reversed 回正序喂给 LLM
        """
        rows = (cls.query
                .filter_by(session_id=session_id)
                .order_by(cls.created_at.desc())   # ① 倒序取 → 拿到最近的 N 条
                .limit(limit)
                .all())
        return list(reversed(rows))                # ② 再正序过来 → LLM 需要旧→新
    
    @classmethod
    def find_by_user_time_range(cls, user_id: str, start_time=None, end_time=None):
        """
        取某用户一段时间内的消息,按 created_at 升序。
        start_time / end_time 为 None 表示不限。
        """
        q = cls.query.filter_by(user_id=user_id)
        if start_time:
            q = q.filter(cls.created_at >= start_time)
        if end_time:
            q = q.filter(cls.created_at < end_time)
        return q.order_by(cls.created_at.asc())

    @classmethod
    def find_unprocessed_by_user(cls, user_id: str, processed_ids: set):
        """
        取某用户所有消息,排除 processed_ids 里的。
        processed_ids 是已被 ingest 的消息 id 集合。
        """
        q = cls.query.filter_by(user_id=user_id)
        if processed_ids:
            q = q.filter(~cls.id.in_(processed_ids))
        return q.order_by(cls.created_at.asc())