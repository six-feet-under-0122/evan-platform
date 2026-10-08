"""
核心记忆管理 API

用户可以通过前端界面管理 Evan 对自己的记忆：
- 查看所有记忆（分类展示）
- 新增记忆
- 编辑记忆
- 删除记忆
"""

from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.memory_service import MemoryService
from app.models.core_memory import MemoryCategory
from app.common.resp import ok
from app.common.errors import AppError, ErrorCode

bp = Blueprint('memories', __name__)


@bp.route('/', methods=['GET'])
@jwt_required()
def list_memories():
    """
    获取当前用户的所有核心记忆

    Query 参数：
    - category: 可选，按分类过滤（profile/experience/trigger/...）
    """
    user_id = get_jwt_identity()
    category = request.args.get('category')

    if category and category not in MemoryCategory.ALL:
        raise AppError(ErrorCode.INVALID_REQUEST, f'非法的分类: {category}')

    memories = MemoryService.list_by_user(user_id, category)

    # 按分类分组返回（方便前端展示）
    grouped = {}
    for m in memories:
        grouped.setdefault(m.category, []).append(m.to_dict())

    return ok({
        'memories': [m.to_dict() for m in memories],
        'grouped': grouped,
        'categories': list(MemoryCategory.ALL),  # 前端下拉框用
    })


@bp.route('/', methods=['POST'])
@jwt_required()
def create_memory():
    """
    新增一条核心记忆

    Body:
    {
        "category": "profile",
        "key": "name",
        "value": "她叫小雨",
        "importance": 0.8,  // 可选，默认 0.5
        "source": "manual"  // 可选，默认 manual
    }
    """
    user_id = get_jwt_identity()
    data = request.get_json()

    required = ['category', 'key', 'value']
    if not all(k in data for k in required):
        raise AppError(ErrorCode.INVALID_REQUEST, f'缺少必填字段: {required}')

    memory = MemoryService.create(
        user_id=user_id,
        category=data['category'],
        key=data['key'],
        value=data['value'],
        importance=data.get('importance', 0.5),
        source=data.get('source', 'manual'),
        confidence=data.get('confidence', 1.0),
    )

    return ok(memory.to_dict(), '记忆创建成功', 201)


@bp.route('/<memory_id>', methods=['PATCH'])
@jwt_required()
def update_memory(memory_id):
    """
    更新一条记忆

    Body: 可选字段，传什么改什么
    {
        "value": "新的内容",
        "importance": 0.9
    }
    """
    user_id = get_jwt_identity()
    data = request.get_json()

    memory = MemoryService.update(memory_id, user_id, **data)

    return ok(memory.to_dict(), '记忆更新成功')


@bp.route('/<memory_id>', methods=['DELETE'])
@jwt_required()
def delete_memory(memory_id):
    """删除一条记忆"""
    user_id = get_jwt_identity()
    MemoryService.delete(memory_id, user_id)
    return ok({'message': '记忆已删除'})


@bp.route('/preview', methods=['GET'])
@jwt_required()
def preview_injection():
    """
    预览当前的记忆注入效果

    返回当前会被注入到 system prompt 的记忆文字
    （调试用，也可以给前端"关于我"页面展示）
    """
    user_id = get_jwt_identity()
    injection = MemoryService.build_injection(user_id, max_chars=2000)

    return ok({
        'injection': injection,
        'char_count': len(injection),
    })
