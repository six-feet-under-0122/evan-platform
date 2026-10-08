"""
情绪状态 API

用户可以查看 Evan 当前对自己的情绪状态
（可选：支持手动设置情绪，用于测试或"哄 Evan"的功能）
"""

from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.models.emotion_state import EmotionState, Emotion
from app.services.emotion_engine import EmotionEngine
from app.common.resp import ok
from app.common.errors import AppError, ErrorCode
from app.extensions import db

bp = Blueprint('emotions', __name__)


@bp.route('/', methods=['GET'])
@jwt_required()
def get_emotion():
    """
    获取 Evan 对当前用户的情绪状态

    返回：
    {
        "emotion": "jealous",
        "intensity": 0.75,
        "last_trigger": "关键词触发: 学长",
        "last_interaction_at": "2024-10-01T12:34:56",
        "modifier": "你现在很吃醋..."  // 当前情绪的 prompt 修饰符
    }
    """
    user_id = get_jwt_identity()
    state = EmotionState.get_or_create(user_id)
    modifier = EmotionEngine.get_emotion_modifier(user_id)

    data = state.to_dict()
    data['modifier'] = modifier
    data['available_emotions'] = list(Emotion.ALL)  # 前端下拉框用

    return ok(data)


@bp.route('/set', methods=['POST'])
@jwt_required()
def set_emotion():
    """
    手动设置情绪（测试用，或未来做"哄 Evan"功能）

    Body:
    {
        "emotion": "happy",
        "intensity": 0.8,
        "trigger": "手动设置"
    }
    """
    user_id = get_jwt_identity()
    data = request.get_json()

    if 'emotion' not in data:
        raise AppError(ErrorCode.INVALID_REQUEST, '缺少 emotion 字段')

    if data['emotion'] not in Emotion.ALL:
        raise AppError(ErrorCode.INVALID_REQUEST, f'非法的情绪类型: {data["emotion"]}')

    state = EmotionState.get_or_create(user_id)
    state.emotion = data['emotion']
    state.intensity = data.get('intensity', 0.6)
    state.last_trigger = data.get('trigger', '手动设置')

    db.session.commit()

    return ok(state.to_dict(), '情绪设置成功')
