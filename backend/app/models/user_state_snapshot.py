"""
用户状态快照（UserStateSnapshot）

记录用户在某个时刻的完整状态：情绪、能量、社交需求等。
用于长期状态分析、主动感知、记忆巩固。

设计：
- 每条用户消息都创建一个快照
- state_data 是 JSON，开放结构（可灵活扩展）
- 现在只填 emotions，其他字段后续补充
"""

import uuid
from datetime import datetime
from app.extensions import db


class UserStateSnapshot(db.Model):
    __tablename__ = 'user_state_snapshots'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    user_id = db.Column(
        db.String(36),
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )

    # 完整状态数据（JSON，开放结构）
    # 格式：{
    #   "emotions": [{"label": "自豪", "intensity": 0.7}, ...],
    #   "energy": 0.6,
    #   "social_need": 0.8,
    #   "sleep_quality": 0.5,
    #   "environment": "work",
    #   "physical_state": "tired",
    #   "focus_level": 0.4,
    #   "notes": "..."
    # }
    state_data = db.Column(db.JSON, nullable=False)

    # 触发来源
    source = db.Column(db.String(50), nullable=False)  # "chat"、"ingest"、"manual"

    # 相关消息（optional）
    related_message_id = db.Column(
        db.String(36),
        db.ForeignKey('messages.id', ondelete='SET NULL'),
        nullable=True,
        index=True,
    )

    # 记录时刻
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)

    # 复合索引：加速"查询某用户某时间段的状态"
    __table_args__ = (
        db.Index('idx_user_created', 'user_id', 'created_at'),
        db.Index('idx_source', 'source'),
    )

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'user_id': self.user_id,
            'state_data': self.state_data,
            'source': self.source,
            'related_message_id': self.related_message_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

    @classmethod
    def create_from_emotions(cls, user_id: str, user_emotions: list,
                            source: str = 'chat',
                            related_message_id: str = None) -> 'UserStateSnapshot':
        """
        从用户情绪创建快照。

        Args:
            user_id: 用户 ID
            user_emotions: [{"label": str, "intensity": float}, ...]
            source: 来源（"chat"、"ingest"、"manual"）
            related_message_id: 相关消息 ID

        Returns:
            新建的 UserStateSnapshot 对象（已 commit）
        """
        snapshot = cls(
            user_id=user_id,
            state_data={'emotions': user_emotions or []},
            source=source,
            related_message_id=related_message_id,
        )
        db.session.add(snapshot)
        db.session.commit()
        return snapshot

    @classmethod
    def get_by_time_range(cls, user_id: str, start_time: datetime = None,
                          end_time: datetime = None, limit: int = 100) -> list:
        """
        查询某用户某时间段的状态快照。

        Args:
            user_id: 用户 ID
            start_time: 开始时间（None = 不限）
            end_time: 结束时间（None = 不限）
            limit: 返回条数

        Returns:
            UserStateSnapshot 对象列表（按时间正序）
        """
        q = cls.query.filter_by(user_id=user_id)
        if start_time:
            q = q.filter(cls.created_at >= start_time)
        if end_time:
            q = q.filter(cls.created_at < end_time)
        return q.order_by(cls.created_at.asc()).limit(limit).all()

    def __repr__(self):
        emotions = self.state_data.get('emotions', []) if self.state_data else []
        emotion_str = ', '.join([e.get('label', 'unknown') for e in emotions[:3]])
        return f'<UserStateSnapshot {self.user_id} emotions=[{emotion_str}]>'
