"""
记忆巩固服务（MemoryConsolidationService）

职责：
1. 生成每日摘要（总结最近事件）
2. 提取行为规则（从记忆中挖掘模式）
3. 应用遗忘曲线（衰减旧记忆）
4. 合并相似记忆（去重复、降噪）
"""

from datetime import datetime, timedelta
from app.extensions import db
from app.models.episodic_memory import EpisodicMemory
from app.models.user_state_snapshot import UserStateSnapshot
from app.services.episodic_memory_service import EpisodicMemoryService


class MemoryConsolidationService:

    # ============ 1. 每日摘要 ============

    @staticmethod
    def generate_daily_summary(user_id: str, days: int = 7) -> str:
        """
        生成最近 N 天的记忆摘要

        格式：
        📝 【2026-11-28 记忆摘要】
        • 过去 7 天发生了 X 个重要事件
        • 情绪总体趋势：从低谷到恢复
        • 高频出现的地点：办公室、家里
        • 重要的人物互动：与妈妈 3 次、与同事 2 次
        """
        memories = EpisodicMemoryService.list_recent(user_id, days=days, limit=100)

        if not memories:
            return f"📝 【{datetime.utcnow().strftime('%Y-%m-%d')} 记忆摘要】\n过去 {days} 天没有记忆记录。"

        # 统计信息
        locations = {}
        people = {}
        emotions_count = {}
        high_strength_count = 0

        for m in memories:
            if m.location:
                locations[m.location] = locations.get(m.location, 0) + 1
            if m.people_involved:
                for person in m.people_involved:
                    people[person] = people.get(person, 0) + 1
            if m.emotions:
                for e in m.emotions:
                    label = e.get('label', 'unknown')
                    emotions_count[label] = emotions_count.get(label, 0) + 1
            if m.strength >= 0.7:
                high_strength_count += 1

        # 生成摘要文本
        summary = [f"📝 【{datetime.utcnow().strftime('%Y-%m-%d')} 记忆摘要】"]
        summary.append(f"过去 {days} 天发生了 {len(memories)} 个重要事件，其中 {high_strength_count} 个标记为高强度。")

        if emotions_count:
            top_emotion = max(emotions_count.items(), key=lambda x: x[1])[0]
            summary.append(f"最常见情绪：{top_emotion}")

        if locations:
            top_locations = sorted(locations.items(), key=lambda x: x[1], reverse=True)[:3]
            location_str = "、".join([f"{loc}({count}次)" for loc, count in top_locations])
            summary.append(f"高频地点：{location_str}")

        if people:
            top_people = sorted(people.items(), key=lambda x: x[1], reverse=True)[:3]
            people_str = "、".join([f"{person}({count}次)" for person, count in top_people])
            summary.append(f"重要人物：{people_str}")

        return "\n".join(summary)

    # ============ 2. 行为规则提取 ============

    @staticmethod
    def extract_behavior_patterns(user_id: str, days: int = 30) -> str:
        """
        从最近 N 天的记忆和状态快照中，提取用户的行为模式

        返回格式：
        🔍 【用户行为规则】
        • 工作日 9-17 点集中度高（发现 15 次办公室事件）
        • 周末更可能在家（家 vs 办公室 = 8:2）
        • 与妈妈互动通常触发高情绪强度
        • 晚上 8 点后情绪倾向于平复
        """
        memories = EpisodicMemoryService.list_recent(user_id, days=days, limit=200)
        snapshots = UserStateSnapshot.get_by_time_range(user_id, limit=200)

        if not memories and not snapshots:
            return ""

        patterns = []

        # 分析 1: 位置分布
        location_counts = {}
        for m in memories:
            if m.location:
                location_counts[m.location] = location_counts.get(m.location, 0) + 1

        if location_counts:
            top_location = max(location_counts.items(), key=lambda x: x[1])
            patterns.append(f"• 最常出现的位置：{top_location[0]}（{top_location[1]} 次）")

        # 分析 2: 人物关联强度
        person_strengths = {}
        for m in memories:
            if m.people_involved:
                for person in m.people_involved:
                    if person not in person_strengths:
                        person_strengths[person] = []
                    person_strengths[person].append(m.strength)

        if person_strengths:
            avg_strengths = {p: sum(s) / len(s) for p, s in person_strengths.items()}
            strong_person = max(avg_strengths.items(), key=lambda x: x[1])
            patterns.append(f"• 与 {strong_person[0]} 的互动通常导致高强度情绪（平均强度 {strong_person[1]:.2f}）")

        # 分析 3: 时间模式（基于 event_time）
        hour_distribution = {}
        for m in memories:
            hour = m.event_time.hour
            hour_distribution[hour] = hour_distribution.get(hour, 0) + 1

        if hour_distribution:
            peak_hour = max(hour_distribution.items(), key=lambda x: x[1])
            patterns.append(f"• 高峰活动时间段：{peak_hour[0]}:00-{peak_hour[0] + 1}:00（{peak_hour[1]} 次）")

        # 分析 4: 情绪趋势
        emotion_sequences = []
        for m in sorted(memories, key=lambda x: x.event_time):
            if m.emotions:
                emotion_sequences.append(m.emotions)

        if emotion_sequences:
            first_emotion = emotion_sequences[0][0].get('label', 'unknown') if emotion_sequences[0] else 'unknown'
            last_emotion = emotion_sequences[-1][0].get('label', 'unknown') if emotion_sequences[-1] else 'unknown'
            patterns.append(f"• 情绪趋势：从 {first_emotion} → {last_emotion}")

        if not patterns:
            return ""

        return "🔍 【用户行为规则】\n" + "\n".join(patterns)

    # ============ 3. 遗忘曲线衰减 ============

    @staticmethod
    def apply_forgetting_curve(user_id: str, days_threshold: int = 7) -> int:
        """
        对超过 N 天的记忆应用遗忘曲线衰减

        艾宾浩斯遗忘曲线模型：
        - 记忆清晰度 = 初始强度 × (0.9 ^ (天数 / 1))
        - 每天衰减 10%，7 天后剩余约 48%

        Returns:
            衰减的记忆数量
        """
        return EpisodicMemoryService.apply_decay_to_old_memories(user_id, days_threshold)

    # ============ 4. 合并相似记忆 ============

    @staticmethod
    def merge_similar_memories(user_id: str, similarity_threshold: float = 0.7) -> int:
        """
        识别和合并相似的记忆，降低重复和噪声

        相似度计算基于：
        - 标题的文本相似度（Levenshtein 距离）
        - 相同的位置和人物
        - 时间接近（同一天）

        Args:
            user_id: 用户 ID
            similarity_threshold: 相似度阈值 (0.0-1.0)

        Returns:
            合并的记忆对数
        """
        from difflib import SequenceMatcher

        memories = EpisodicMemory.query.filter_by(user_id=user_id) \
                                       .order_by(EpisodicMemory.event_time.desc()) \
                                       .limit(100).all()

        if len(memories) < 2:
            return 0

        merged_count = 0
        processed = set()

        for i, m1 in enumerate(memories):
            if m1.id in processed:
                continue

            for m2 in memories[i + 1:]:
                if m2.id in processed:
                    continue

                # 计算相似度
                title_sim = SequenceMatcher(None, m1.title, m2.title).ratio()
                same_location = (m1.location and m2.location and m1.location == m2.location) or \
                               (not m1.location and not m2.location)
                time_diff = abs((m1.event_time - m2.event_time).days)

                # 综合相似度
                similarity = title_sim * 0.6 + (1.0 if same_location else 0.0) * 0.3 + \
                            (1.0 if time_diff <= 1 else 0.0) * 0.1

                if similarity >= similarity_threshold:
                    # 合并：保留强度高的，删除另一个
                    if m1.strength >= m2.strength:
                        db.session.delete(m2)
                        processed.add(m2.id)
                        merged_count += 1
                    else:
                        db.session.delete(m1)
                        processed.add(m1.id)
                        merged_count += 1
                        break

        db.session.commit()
        return merged_count

    # ============ 5. 完整巩固流程 ============

    @staticmethod
    def run_daily_consolidation(user_id: str) -> dict:
        """
        运行完整的每日巩固流程

        Returns:
            {
                'summary': '摘要文本',
                'patterns': '行为规则文本',
                'decayed_count': 衰减的记忆数,
                'merged_count': 合并的记忆对数,
            }
        """
        result = {
            'summary': MemoryConsolidationService.generate_daily_summary(user_id, days=7),
            'patterns': MemoryConsolidationService.extract_behavior_patterns(user_id, days=30),
            'decayed_count': MemoryConsolidationService.apply_forgetting_curve(user_id, days_threshold=7),
            'merged_count': MemoryConsolidationService.merge_similar_memories(user_id, similarity_threshold=0.75),
        }
        return result
