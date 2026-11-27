"""
情景记忆服务（EpisodicMemoryService）

职责：
1. CRUD：创建、读取、更新、删除情景记忆
2. 检索：按时间、地点、人物、情绪查询
3. 注入：生成情景记忆的 prompt 注入文本
4. 衰减：应用遗忘曲线
"""

from datetime import datetime, timedelta
from app.extensions import db
from app.models.episodic_memory import EpisodicMemory
from app.common.errors import AppError, ErrorCode


class EpisodicMemoryService:

    # ============ CRUD ============

    @staticmethod
    def create(user_id: str, title: str, description: str,
               event_time: datetime, location: str = None,
               people_involved: list = None, emotions: list = None,
               strength: float = 0.5, source: str = 'manual',
               related_message_id: str = None) -> EpisodicMemory:
        """创建新的情景记忆"""
        return EpisodicMemory.create(
            user_id=user_id,
            title=title,
            description=description,
            event_time=event_time,
            location=location,
            people_involved=people_involved,
            emotions=emotions,
            strength=strength,
            source=source,
            related_message_id=related_message_id,
        )

    @staticmethod
    def get(memory_id: str) -> EpisodicMemory:
        """获取单条记忆"""
        return EpisodicMemory.query.get(memory_id)

    @staticmethod
    def update(memory_id: str, user_id: str, **fields) -> EpisodicMemory:
        """更新记忆（只能改自己的）"""
        memory = EpisodicMemory.query.get(memory_id)
        if not memory or memory.user_id != user_id:
            raise AppError(ErrorCode.NOT_FOUND, '记忆不存在或无权访问', 404)

        allowed = {'title', 'description', 'location', 'people_involved', 'emotions', 'strength', 'event_time'}
        for field, val in fields.items():
            if field in allowed and val is not None:
                setattr(memory, field, val)

        memory.updated_at = datetime.utcnow()
        db.session.commit()
        return memory

    @staticmethod
    def delete(memory_id: str, user_id: str) -> None:
        """删除记忆（只能删自己的）"""
        memory = EpisodicMemory.query.get(memory_id)
        if not memory or memory.user_id != user_id:
            raise AppError(ErrorCode.NOT_FOUND, '记忆不存在或无权访问', 404)
        db.session.delete(memory)
        db.session.commit()

    # ============ 检索 ============

    @staticmethod
    def list_by_time_range(user_id: str, start_time: datetime = None,
                           end_time: datetime = None, limit: int = 50) -> list:
        """查询时间范围内的记忆"""
        return EpisodicMemory.get_by_time_range(user_id, start_time, end_time, limit)

    @staticmethod
    def list_by_location(user_id: str, location: str, limit: int = 20) -> list:
        """查询特定地点的记忆"""
        return EpisodicMemory.get_by_location(user_id, location, limit)

    @staticmethod
    def list_by_person(user_id: str, person: str, limit: int = 20) -> list:
        """查询与特定人物相关的记忆"""
        return EpisodicMemory.get_by_person(user_id, person, limit)

    @staticmethod
    def list_high_strength(user_id: str, min_strength: float = 0.7, limit: int = 20) -> list:
        """查询高强度记忆"""
        return EpisodicMemory.get_high_strength(user_id, min_strength, limit)

    @staticmethod
    def list_recent(user_id: str, days: int = 7, limit: int = 20) -> list:
        """查询最近 N 天的记忆"""
        start_time = datetime.utcnow() - timedelta(days=days)
        return EpisodicMemory.get_by_time_range(user_id, start_time=start_time, limit=limit)

    # ============ 注入逻辑 ============

    @staticmethod
    def build_injection(user_id: str, days: int = 7, min_strength: float = 0.3,
                       max_chars: int = 2000) -> str:
        """
        生成情景记忆的 prompt 注入文本

        Args:
            user_id: 用户 ID
            days: 查询最近 N 天的记忆（0 = 不限）
            min_strength: 最小强度过滤
            max_chars: 最大字符数

        Returns:
            格式化的注入文本
        """
        # 查询记忆
        if days > 0:
            start_time = datetime.utcnow() - timedelta(days=days)
            memories = EpisodicMemory.query.filter_by(user_id=user_id) \
                                           .filter(EpisodicMemory.event_time >= start_time) \
                                           .filter(EpisodicMemory.strength >= min_strength) \
                                           .order_by(EpisodicMemory.event_time.desc()) \
                                           .all()
        else:
            memories = EpisodicMemory.query.filter_by(user_id=user_id) \
                                           .filter(EpisodicMemory.strength >= min_strength) \
                                           .order_by(EpisodicMemory.event_time.desc()) \
                                           .all()

        if not memories:
            return ''

        # 按强度排序，优先级高的先注入
        memories.sort(key=lambda x: x.strength, reverse=True)

        sections = []
        used_chars = 0

        for m in memories:
            if used_chars >= max_chars:
                break

            timestamp = m.event_time.strftime('%Y-%m-%d %H:%M')
            location_str = f" @ {m.location}" if m.location else ""
            people_str = f" (与 {', '.join(m.people_involved)})" if m.people_involved else ""

            line = f"- [{timestamp}]{location_str}{people_str}: {m.title}\n  {m.description}"

            if used_chars + len(line) > max_chars:
                break

            sections.append(line)
            used_chars += len(line)

        if not sections:
            return ''

        header = "【最近的重要经历】"
        return header + "\n" + "\n".join(sections)

    # ============ 衰减与巩固 ============

    @staticmethod
    def apply_decay_to_old_memories(user_id: str, days_threshold: int = 7) -> int:
        """
        对超过 N 天的记忆应用衰减

        Args:
            user_id: 用户 ID
            days_threshold: 超过多少天的记忆需要衰减

        Returns:
            衰减的记忆数量
        """
        cutoff_time = datetime.utcnow() - timedelta(days=days_threshold)
        old_memories = EpisodicMemory.query.filter_by(user_id=user_id) \
                                           .filter(EpisodicMemory.event_time < cutoff_time) \
                                           .all()

        count = 0
        for memory in old_memories:
            days_elapsed = (datetime.utcnow() - memory.event_time).days
            memory.apply_decay(days_elapsed)
            count += 1

        return count

    @staticmethod
    def consolidate_summary(user_id: str, days: int = 7) -> str:
        """
        生成最近 N 天的记忆摘要（用于记忆巩固）

        Args:
            user_id: 用户 ID
            days: 总结最近 N 天

        Returns:
            摘要文本
        """
        memories = EpisodicMemoryService.list_recent(user_id, days=days, limit=100)

        if not memories:
            return ''

        # 按日期分组
        grouped = {}
        for m in memories:
            date_key = m.event_time.strftime('%Y-%m-%d')
            if date_key not in grouped:
                grouped[date_key] = []
            grouped[date_key].append(m)

        # 生成摘要
        summary_lines = [f"📝 过去 {days} 天的记忆摘要："]
        for date in sorted(grouped.keys(), reverse=True):
            summary_lines.append(f"\n【{date}】")
            for m in grouped[date]:
                summary_lines.append(f"  • {m.title}")

        return "\n".join(summary_lines)
