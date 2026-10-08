"""
人格（Persona）模型

Evan"是谁"的定义，存数据库、不进代码仓库（隐私）。
- 每个用户可以有多个 persona（通过 name 区分，默认 'evan'）
- session.persona 字段记录这个会话用哪个 persona
- 中枢加载时按 (user_id, name) 取出对应人格文字，拼进 system prompt

为什么存数据库而不是代码：
1. 隐私：恋人人格设定不该出现在公开的 GitHub 仓库
2. 可编辑：以后前端做个界面就能直接改 Evan 的性格，改完立即生效
3. 跟数据走：换服务器时人格随数据库迁移，不依赖某个代码文件
"""

import uuid
from datetime import datetime
from app.extensions import db


class Persona(db.Model):
    """Evan 的人格定义"""

    __tablename__ = 'personas'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    user_id = db.Column(
        db.String(36),
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )

    # persona 名称，对应 session.persona 字段（默认 'evan'）
    name = db.Column(db.String(50), nullable=False, default='evan')
    # 人格 prompt 正文（Evan 的性格底色）
    content = db.Column(db.Text, nullable=False)
    # 是否启用（未来支持多 persona 切换）
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = db.relationship('User', backref='personas')

    # 同一个用户下，persona 名称唯一（避免出现两个 'evan'）
    __table_args__ = (
        db.UniqueConstraint('user_id', 'name', name='uq_persona_user_name'),
    )

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'user_id': self.user_id,
            'name': self.name,
            'content': self.content,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    @classmethod
    def find_by_id(cls, persona_id: str) -> 'Persona':
        return cls.query.get(persona_id)

    @classmethod
    def get_active(cls, user_id: str, name: str = 'evan') -> 'Persona':
        """取某用户指定名称的启用中人格"""
        return cls.query.filter_by(user_id=user_id, name=name, is_active=True).first()

    def __repr__(self):
        return f'<Persona {self.name} user={self.user_id}>'
