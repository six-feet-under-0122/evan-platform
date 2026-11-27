"""
记忆巩固 API 端点

提供每日摘要、行为规则提取、衰减和合并功能
"""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.common.resp import ok
from app.services.memory_consolidation_service import MemoryConsolidationService

bp = Blueprint('consolidation', __name__, url_prefix='/api/consolidation')


@bp.route('/daily-summary', methods=['GET'])
@jwt_required()
def get_daily_summary():
    """
    获取每日摘要

    Query Params:
      days: 摘要范围（默认 7 天）
    """
    user_id = get_jwt_identity()
    days = request.args.get('days', 7, type=int)
    summary = MemoryConsolidationService.generate_daily_summary(user_id, days=days)
    return ok(data={'summary': summary})


@bp.route('/behavior-patterns', methods=['GET'])
@jwt_required()
def get_behavior_patterns():
    """
    获取用户行为规则

    Query Params:
      days: 分析范围（默认 30 天）
    """
    user_id = get_jwt_identity()
    days = request.args.get('days', 30, type=int)
    patterns = MemoryConsolidationService.extract_behavior_patterns(user_id, days=days)
    return ok(data={'patterns': patterns})


@bp.route('/run-consolidation', methods=['POST'])
@jwt_required()
def run_consolidation():
    """
    运行完整的每日巩固流程

    包括：
    - 生成摘要
    - 提取行为规则
    - 应用遗忘曲线衰减
    - 合并相似记忆
    """
    user_id = get_jwt_identity()
    result = MemoryConsolidationService.run_daily_consolidation(user_id)
    return ok(data=result)


@bp.route('/apply-decay', methods=['POST'])
@jwt_required()
def apply_decay():
    """
    手动应用遗忘曲线衰减

    Body:
      days_threshold: 超过多少天的记忆需要衰减（默认 7）
    """
    user_id = get_jwt_identity()
    body = request.get_json() or {}
    days_threshold = body.get('days_threshold', 7)
    count = MemoryConsolidationService.apply_forgetting_curve(user_id, days_threshold)
    return ok(data={'decayed_count': count})


@bp.route('/merge-similar', methods=['POST'])
@jwt_required()
def merge_similar():
    """
    合并相似的记忆

    Body:
      similarity_threshold: 相似度阈值 (0.0-1.0, 默认 0.75)
    """
    user_id = get_jwt_identity()
    body = request.get_json() or {}
    threshold = body.get('similarity_threshold', 0.75)
    count = MemoryConsolidationService.merge_similar_memories(user_id, threshold)
    return ok(data={'merged_count': count})
