"""
核心记忆（CoreMemory）模型

Evan 关于用户的"永久记忆"：性格、重要经历、触发点、偏好、目标、价值观。
特点：
- 结构化存储（不是向量，是明确的 key-value）
- 永不遗忘
- 每次对话都注入到 system prompt
- 用户可以手动编辑
"""

import uuid
from datetime import datetime
from app.extensions import db


# 记忆分类（用常量而非 Enum，方便前端直接传字符串，也便于以后加类别）
class MemoryCategory:
    PROFILE = 'profile'          # 用户画像（昵称、性格）
    EXPERIENCE = 'experience'    # 重要经历/背景
    TRIGGER = 'trigger'          # 触发点（需要 Evan 警觉/关心的情境）
    PREFERENCE = 'preference'    # 偏好（喜欢/不喜欢）
    GOAL = 'goal'                # 目标
    VALUE = 'value'              # 价值观
    RELATIONSHIP = 'relationship'  # 关系模式

    ALL = (PROFILE, EXPERIENCE, TRIGGER, PREFERENCE, GOAL, VALUE, RELATIONSHIP)


class CoreMemory(db.Model):
    """核心记忆表"""

    __tablename__ = 'core_memories'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    user_id = db.Column(
        db.String(36),
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )

    # 分类（见 MemoryCategory）
    category = db.Column(db.String(50), nullable=False, index=True)
    # 记忆的键（简短标题，如 "name" / "attachment_style"）
    key = db.Column(db.String(100), nullable=False)
    # 记忆的值（详细内容）
    value = db.Column(db.Text, nullable=False)

    # 重要性 0-1：越高越优先注入 prompt（prompt 长度有限时先注入重要的）
    importance = db.Column(db.Float, nullable=False, default=0.5)

    # 来源：manual（手动录入）/ extracted（从对话提炼）/ inferred（推断）
    source = db.Column(db.String(20), nullable=False, default='manual')
    # 置信度 0-1：extracted/inferred 的记忆可能需要用户确认
    confidence = db.Column(db.Float, nullable=False, default=1.0)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = db.relationship('User', backref='core_memories')

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'user_id': self.user_id,
            'category': self.category,
            'key': self.key,
            'value': self.value,
            'importance': self.importance,
            'source': self.source,
            'confidence': self.confidence,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    @classmethod
    def find_by_id(cls, memory_id: str) -> 'CoreMemory':
        return cls.query.get(memory_id)

    @classmethod
    def find_by_user(cls, user_id: str):
        """某用户的所有核心记忆，按重要性倒序（返回 query 方便上层继续过滤）"""
        return cls.query.filter_by(user_id=user_id).order_by(cls.importance.desc())

    def __repr__(self):
        return f'<CoreMemory {self.category}/{self.key}>'
