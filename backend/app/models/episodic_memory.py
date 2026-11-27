"""
情景记忆（Episodic Memory）

记录用户的具体事件/经历，带时间戳、地点、人物、情绪标签。
与 CoreMemory（结构化知识）不同，情景记忆是叙事性的、有时间维度的。

用途：
1. 长期回忆：用户可以查询某个时间段发生了什么
2. 情绪关联检索：在相似情绪下推荐相关回忆
3. 人物关联检索：与特定人物相关的回忆
4. 记忆巩固：定期摘要和归纳
"""

import uuid
from datetime import datetime
from app.extensions import db


class EpisodicMemory(db.Model):
    __tablename__ = 'episodic_memories'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    user_id = db.Column(
        db.String(36),
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )

    # 事件标题（用户或系统提取的简短描述）
    # 例如："和妈妈去咖啡厅"、"完成了项目演示"
    title = db.Column(db.String(255), nullable=False)

    # 详细的事件描述/叙述
    # 自然语言文本，记录具体发生了什么、感受等
    description = db.Column(db.Text, nullable=False)

    # 事件发生的时间（用户报告或系统推断）
    event_time = db.Column(db.DateTime, nullable=False, index=True)

    # 地点标签（可选）
    # 例如："办公室"、"家里"、"咖啡厅"、"公园"
    location = db.Column(db.String(100), nullable=True)

    # 相关人物（JSON 数组）
    # 格式：["妈妈", "小红", "老王"]
    people_involved = db.Column(db.JSON, nullable=True)

    # 情绪标签（JSON 数组）
    # 格式：[{"label": "高兴", "intensity": 0.8}, {"label": "放松", "intensity": 0.7}]
    emotions = db.Column(db.JSON, nullable=True)

    # 记忆强度（0.0-1.0）
    # 用户手动评分或系统计算（高情绪强度 → 高强度）
    # 高强度的记忆优先级高
    strength = db.Column(db.Float, default=0.5)

    # 衰减值（0.0-1.0，0 = 完全遗忘，1 = 完全清晰）
    # 用于遗忘曲线衰减，记忆巩固系统会定期更新
    decay_factor = db.Column(db.Float, default=1.0)

    # 记忆来源
    source = db.Column(db.String(50), nullable=False)  # "chat"、"ingest"、"manual"

    # 相关消息（optional）
    related_message_id = db.Column(
        db.String(36),
        db.ForeignKey('messages.id', ondelete='SET NULL'),
        nullable=True,
    )

    # 创建时刻（系统记录时间）
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    # 最后更新时刻（衰减、巩固时更新）
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 复合索引
    __table_args__ = (
        db.Index('idx_user_event_time', 'user_id', 'event_time'),
        db.Index('idx_location', 'location'),
        db.Index('idx_strength', 'strength'),
        db.Index('idx_decay', 'decay_factor'),
    )

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'user_id': self.user_id,
            'title': self.title,
            'description': self.description,
            'event_time': self.event_time.isoformat() if self.event_time else None,
            'location': self.location,
            'people_involved': self.people_involved or [],
            'emotions': self.emotions or [],
            'strength': self.strength,
            'decay_factor': self.decay_factor,
            'source': self.source,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    @classmethod
    def create(cls, user_id: str, title: str, description: str,
               event_time: datetime, location: str = None,
               people_involved: list = None, emotions: list = None,
               strength: float = 0.5, decay_factor: float = 0.9,
               source: str = 'manual',
               related_message_id: str = None) -> 'EpisodicMemory':
        """创建新的情景记忆"""
        memory = cls(
            user_id=user_id,
            title=title,
            description=description,
            event_time=event_time,
            location=location,
            people_involved=people_involved or [],
            emotions=emotions or [],
            strength=strength,
            decay_factor=decay_factor,
            source=source,
            related_message_id=related_message_id,
        )
        db.session.add(memory)
        db.session.commit()
        return memory

    @classmethod
    def get_by_time_range(cls, user_id: str, start_time: datetime = None,
                          end_time: datetime = None, limit: int = 50) -> list:
        """查询某用户某时间段的情景记忆（按时间倒序）"""
        q = cls.query.filter_by(user_id=user_id)
        if start_time:
            q = q.filter(cls.event_time >= start_time)
        if end_time:
            q = q.filter(cls.event_time < end_time)
        return q.order_by(cls.event_time.desc()).limit(limit).all()

    @classmethod
    def get_by_location(cls, user_id: str, location: str, limit: int = 20) -> list:
        """查询某用户在特定地点的记忆"""
        return cls.query.filter_by(user_id=user_id, location=location) \
                        .order_by(cls.event_time.desc()) \
                        .limit(limit).all()

    @classmethod
    def get_by_person(cls, user_id: str, person: str, limit: int = 20) -> list:
        """查询与特定人物相关的记忆（JSON 数组搜索）"""
        all_memories = cls.query.filter_by(user_id=user_id).all()
        matched = [m for m in all_memories if m.people_involved and person in m.people_involved]
        return sorted(matched, key=lambda x: x.event_time, reverse=True)[:limit]

    @classmethod
    def get_high_strength(cls, user_id: str, min_strength: float = 0.7, limit: int = 20) -> list:
        """查询高强度记忆（优先展示）"""
        return cls.query.filter_by(user_id=user_id) \
                        .filter(cls.strength >= min_strength) \
                        .order_by(cls.strength.desc(), cls.event_time.desc()) \
                        .limit(limit).all()

    def apply_decay(self, days_elapsed: int) -> None:
        """应用遗忘曲线衰减（艾宾浩斯遗忘曲线）"""
        decay_rate = 0.9 ** (days_elapsed / 1.0)
        self.decay_factor = max(0.0, self.decay_factor * decay_rate)
        self.updated_at = datetime.utcnow()
        db.session.commit()

    def __repr__(self):
        return f'<EpisodicMemory {self.user_id} {self.title} @ {self.event_time}>'
