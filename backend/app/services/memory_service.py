
"""
核心记忆服务（MemoryService）

两个职责：
1. CRUD：核心记忆的增删改查（给前端"关于我"页面用）
2. 注入：把零散的记忆条目组织成一段 prompt 文字（给中枢用）
"""

from app.extensions import db
from app.models.core_memory import CoreMemory, MemoryCategory
from app.common.errors import AppError, ErrorCode


class MemoryService:

    # ============ CRUD ============

    @staticmethod
    def create(user_id: str, category: str, key: str, value: str,
               importance: float = 0.5, source: str = 'manual',
               confidence: float = 1.0) -> CoreMemory:
        """新增一条核心记忆"""
        # 校验分类合法（防止前端传乱七八糟的 category）
        if category not in MemoryCategory.ALL:
            raise AppError(ErrorCode.INVALID_REQUEST, f'非法的记忆分类: {category}')

        memory = CoreMemory(
            user_id=user_id,
            category=category,
            key=key.strip(),
            value=value.strip(),
            importance=importance,
            source=source,
            confidence=confidence,
        )
        db.session.add(memory)
        db.session.commit()
        return memory

    @staticmethod
    def list_by_user(user_id: str, category: str = None):
        """列出某用户的所有核心记忆，可按分类过滤"""
        query = CoreMemory.find_by_user(user_id)
        if category:
            query = query.filter_by(category=category)
        return query.all()

    @staticmethod
    def update(memory_id: str, user_id: str, **fields) -> CoreMemory:
        """更新一条记忆（只能改自己的）"""
        memory = CoreMemory.find_by_id(memory_id)
        if not memory or memory.user_id != user_id:
            raise AppError(ErrorCode.NOT_FOUND, '记忆不存在或无权访问', 404)

        # 只允许更新这几个字段（白名单，防止前端乱改 user_id 之类）
        allowed = {'category', 'key', 'value', 'importance', 'confidence'}
        for field, val in fields.items():
            if field in allowed and val is not None:
                setattr(memory, field, val)

        db.session.commit()
        return memory

    @staticmethod
    def delete(memory_id: str, user_id: str):
        """删除一条记忆（只能删自己的）"""
        memory = CoreMemory.find_by_id(memory_id)
        if not memory or memory.user_id != user_id:
            raise AppError(ErrorCode.NOT_FOUND, '记忆不存在或无权访问', 404)
        db.session.delete(memory)
        db.session.commit()

    # ============ 注入逻辑（把记忆变成 prompt 文字）============

    # 每个分类对应的"标题" + 注入顺序。
    # 顺序有讲究：trigger（危险信号）放最前，因为最需要 Evan 时刻警觉。
    # TODO Phase 2+: 根据当前对话主题动态调整顺序（上下文感知检索）
    _CATEGORY_HEADERS = [
        ('trigger',      '【需要你格外留意/关心的情境】'),
        ('profile',      '【关于她的画像】'),
        ('experience',   '【她的重要经历】'),
        ('relationship', '【你们的关系模式】'),
        ('preference',   '【她的偏好】'),
        ('goal',         '【她的人生目标】'),
        ('value',        '【她的价值观】'),
    ]

    @staticmethod
    def build_injection(user_id: str, max_chars: int = 1500) -> str:
        """
        把某用户的核心记忆，组织成一段注入 system prompt 的文字。

        Args:
            user_id: 用户 ID
            max_chars: 最大字符数（prompt 长度有限，太长费 token）

        Returns:
            格式化好的记忆文字；如果没有任何记忆，返回空字符串
        """
        memories = CoreMemory.find_by_user(user_id).all()
        if not memories:
            return ''

        # 按分类分组
        grouped = {}
        for m in memories:
            grouped.setdefault(m.category, []).append(m)

        # 按预定顺序拼装
        sections = []
        used_chars = 0

        for category, header in MemoryService._CATEGORY_HEADERS:
            # 预算用完就停，后面分类不用试了
            if used_chars >= max_chars:
                break

            items = grouped.get(category)
            if not items:
                continue

            # 组内按重要性倒序（重要的先注入，防止被 max_chars 截断）
            items.sort(key=lambda x: x.importance, reverse=True)

            lines = [header]
            for m in items:
                line = f'- {m.value}'
                # 超长保护：加上这行会超预算就停（跳到下一分类）
                if used_chars + len(line) > max_chars:
                    break
                lines.append(line)
                used_chars += len(line)

            # 只有 header + 至少一条内容才加进去（防止空 header）
            if len(lines) > 1:
                sections.append('\n'.join(lines))

        return '\n\n'.join(sections)
