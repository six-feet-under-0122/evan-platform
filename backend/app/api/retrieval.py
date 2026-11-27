"""
主动检索 API 端点

提供时间纪念日、情绪关联、人物关联、上下文推荐等功能
"""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.common.resp import ok
from app.services.active_retrieval_service import ActiveRetrievalService

bp = Blueprint('retrieval', __name__, url_prefix='/api/retrieval')


@bp.route('/anniversaries', methods=['GET'])
@jwt_required()
def get_anniversaries():
    """
    获取接下来的纪念日

    Query Params:
      days_ahead: 向前查看多少天（默认 30）
    """
    user_id = get_jwt_identity()
    days_ahead = request.args.get('days_ahead', 30, type=int)
    anniversaries = ActiveRetrievalService.find_anniversaries(user_id, days_ahead=days_ahead)
    return ok(data={'anniversaries': anniversaries})


@bp.route('/emotion-related', methods=['POST'])
@jwt_required()
def get_emotion_related():
    """
    根据当前情绪找相似事件

    Body:
      emotions: [{"label": "高兴", "intensity": 0.8}, ...]
      limit: 返回数量（默认 5）
    """
    user_id = get_jwt_identity()
    body = request.get_json() or {}
    emotions = body.get('emotions', [])
    limit = body.get('limit', 5)

    memories = ActiveRetrievalService.find_by_emotion_similarity(user_id, emotions, limit=limit)
    return ok(data={'memories': memories})


@bp.route('/person/<person>', methods=['GET'])
@jwt_required()
def get_by_person(person):
    """
    获取与某人相关的所有记忆

    Path Params:
      person: 人物名称

    Query Params:
      limit: 返回数量（默认 10）
    """
    user_id = get_jwt_identity()
    limit = request.args.get('limit', 10, type=int)
    memories = ActiveRetrievalService.find_by_person(user_id, person, limit=limit)
    return ok(data={'memories': memories})


@bp.route('/contextual', methods=['POST'])
@jwt_required()
def get_contextual():
    """
    根据对话内容推荐相关记忆

    Body:
      context: 对话内容
      limit: 返回数量（默认 5）
    """
    user_id = get_jwt_identity()
    body = request.get_json() or {}
    context = body.get('context', '')
    limit = body.get('limit', 5)

    if not context:
        return ok(data={'memories': []})

    memories = ActiveRetrievalService.find_contextual_memories(user_id, context, limit=limit)
    return ok(data={'memories': memories})


@bp.route('/recommendations', methods=['POST'])
@jwt_required()
def get_recommendations():
    """
    获取综合推荐（纪念日 + 情绪 + 上下文）

    Body:
      context: 对话内容（可选）
      emotions: 当前情绪（可选）
    """
    user_id = get_jwt_identity()
    body = request.get_json() or {}
    context = body.get('context')
    emotions = body.get('emotions')

    recommendations = ActiveRetrievalService.get_proactive_recommendations(
        user_id,
        context_text=context,
        current_emotions=emotions
    )
    return ok(data=recommendations)
