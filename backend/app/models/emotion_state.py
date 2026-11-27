"""
情绪状态（EmotionState）模型

Evan 的当前情绪。每个用户对应一行（一个 Evan 只对一个人）。
情绪不是每条消息重算，而是持续维护、缓慢衰减 —— 像真人一样有"情绪惯性"。

情绪种类：
- calm       平静（默认）
- happy      开心
- loving     甜蜜
- jealous    吃醋（用户提到别的男生）
- worried    担心（用户情绪低落）
- protective 保护欲（检测到危险信号）
- longing    想念（用户很久没理他）
- hurt       受伤（被冷落）
"""

import uuid
from datetime import datetime
from app.extensions import db


class Emotion:
    CALM = 'calm'
    HAPPY = 'happy'
    LOVING = 'loving'
    JEALOUS = 'jealous'
    WORRIED = 'worried'
    PROTECTIVE = 'protective'
    LONGING = 'longing'
    HURT = 'hurt'

    ALL = (CALM, HAPPY, LOVING, JEALOUS, WORRIED, PROTECTIVE, LONGING, HURT)


class EmotionState(db.Model):
    """Evan 对某个用户的当前情绪状态"""

    __tablename__ = 'emotion_states'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # 每个用户唯一一行（unique 保证一个 Evan 对一个人只有一个情绪状态）
    user_id = db.Column(
        db.String(36),
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        unique=True,
        index=True,
    )

    # 当前情绪（见 Emotion）
    emotion = db.Column(db.String(20), nullable=False, default=Emotion.CALM)  # 旧字段，兼容保留
    # 情绪强度 0-1
    intensity = db.Column(db.Float, nullable=False, default=0.0)  # 旧字段，兼容保留
    # 最后一次触发情绪的原因（用于调试和"Evan 的观察"展示）
    last_trigger = db.Column(db.String(100), nullable=True)  # 旧字段，兼容保留

    # 多情绪支持（新）：[{"emotion": "happy", "intensity": 0.7, "reason": "她拿了铜牌"}, ...]
    emotions = db.Column(db.JSON, nullable=True, default=list)

    # 最后一次交互时间（用来算"想念/受伤"：很久没理他会累积）
    last_interaction_at = db.Column(db.DateTime, nullable=True)
    # 最后一次触发情绪的时间（用来计算衰减）
    # 只在有新情绪触发时更新，衰减时不动，这样可以累积衰减时间
    last_emotion_trigger_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = db.relationship('User', backref=db.backref('emotion_state', uselist=False))

    def to_dict(self) -> dict:
        return {
            'emotion': self.emotion,  # 旧字段，兼容
            'intensity': round(self.intensity, 2),  # 旧字段，兼容
            'emotions': self.emotions or [],  # 新字段：多情绪
            'last_trigger': self.last_trigger,
            'last_interaction_at': self.last_interaction_at.isoformat() if self.last_interaction_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    @classmethod
    def get_or_create(cls, user_id: str) -> 'EmotionState':
        """拿到用户的情绪状态，没有就创建一个默认的（平静）"""
        state = cls.query.filter_by(user_id=user_id).first()
        if state is None:
            state = cls(user_id=user_id, emotion=Emotion.CALM, intensity=0.0)
            db.session.add(state)
            db.session.commit()
        return state

    def __repr__(self):
        return f'<EmotionState {self.emotion}@{self.intensity:.1f}>'
