"""
主动检索服务（ActiveRetrievalService）

职责：
1. 时间纪念日提醒
2. 情绪关联检索
3. 人物关联检索
4. 上下文感知推荐
"""

from datetime import datetime, timedelta
from app.extensions import db
from app.models.episodic_memory import EpisodicMemory
from app.models.user_state_snapshot import UserStateSnapshot
from app.models.semantic_memory import SemanticMemory
from app.services.episodic_memory_service import EpisodicMemoryService


class ActiveRetrievalService:

    # ============ 1. 时间纪念日提醒 ============

    @staticmethod
    def find_anniversaries(user_id: str, days_ahead: int = 30) -> list:
        """
        找出接下来 N 天内的纪念日

        纪念日定义：
        - 同日期的记忆（不同年份）
        - 高强度、高情绪的记忆

        Returns:
            [
                {
                    'date': '2026-12-15',
                    'title': '和妈妈一起去公园',
                    'memory_id': '...',
                    'days_until': 17,
                    'years_ago': 1,
                    'strength': 0.9,
                }
            ]
        """
        today = datetime.utcnow().date()
        future_date = today + timedelta(days=days_ahead)

        all_memories = EpisodicMemory.query.filter_by(user_id=user_id).all()

        anniversaries = []
        for memory in all_memories:
            # 获取下一个这个月日的日期（今年或明年）
            next_anniversary = memory.event_time.date().replace(year=today.year)
            if next_anniversary < today:
                next_anniversary = next_anniversary.replace(year=today.year + 1)

            # 检查是否在未来 N 天内
            if today <= next_anniversary <= future_date:
                # 计算距离和年份差
                days_until = (next_anniversary - today).days
                years_ago = today.year - memory.event_time.year

                # 只筛选高强度的纪念日（避免推荐无关的日期）
                if memory.strength >= 0.5:
                    anniversaries.append({
                        'date': next_anniversary.isoformat(),
                        'title': memory.title,
                        'memory_id': memory.id,
                        'days_until': days_until,
                        'years_ago': years_ago,
                        'strength': memory.strength,
                        'description': memory.description[:100] if memory.description else '',
                    })

        # 按距离排序
        anniversaries.sort(key=lambda x: x['days_until'])
        return anniversaries[:10]  # 返回最近的 10 个

    # ============ 2. 情绪关联检索 ============

    @staticmethod
    def find_by_emotion_similarity(user_id: str, emotions: list, limit: int = 5) -> list:
        """
        根据当前情绪，找出过去的相似情绪事件

        Args:
            user_id: 用户 ID
            emotions: 当前情绪列表 [{"label": "高兴", "intensity": 0.8}, ...]
            limit: 返回数量

        Returns:
            相似情绪事件的记忆列表（按相似度排序）
        """
        if not emotions:
            return []

        current_emotion_labels = {e.get('label') for e in emotions}
        current_avg_intensity = sum(e.get('intensity', 0.5) for e in emotions) / len(emotions)

        all_memories = EpisodicMemory.query.filter_by(user_id=user_id).all()

        scored_memories = []
        for memory in all_memories:
            if not memory.emotions:
                continue

            mem_emotion_labels = {e.get('label') for e in memory.emotions}
            mem_avg_intensity = sum(e.get('intensity', 0.5) for e in memory.emotions) / len(memory.emotions)

            # 相似度 = 情绪标签交集比例 + 强度接近度
            label_similarity = len(current_emotion_labels & mem_emotion_labels) / \
                             max(len(current_emotion_labels | mem_emotion_labels), 1)
            intensity_similarity = 1.0 - abs(current_avg_intensity - mem_avg_intensity)

            similarity_score = label_similarity * 0.7 + intensity_similarity * 0.3

            if similarity_score > 0.3:  # 最低相似度阈值
                scored_memories.append({
                    'memory': memory.to_dict(),
                    'similarity': similarity_score,
                })

        # 按相似度排序
        scored_memories.sort(key=lambda x: x['similarity'], reverse=True)
        return [item['memory'] for item in scored_memories[:limit]]

    # ============ 3. 人物关联检索 ============

    @staticmethod
    def find_by_person(user_id: str, person: str, limit: int = 10) -> list:
        """
        找出与特定人物相关的所有记忆

        Args:
            user_id: 用户 ID
            person: 人物名称
            limit: 返回数量

        Returns:
            相关记忆列表（按时间倒序）
        """
        memories = EpisodicMemoryService.list_by_person(user_id, person, limit=limit)
        return [m.to_dict() for m in memories]

    # ============ 4. 上下文感知推荐 ============

    @staticmethod
    def find_contextual_memories(user_id: str, context_text: str, limit: int = 5) -> list:
        """
        根据对话内容智能推荐相关记忆

        策略：
        1. 提取关键词（人物、地点、情绪等）
        2. 在记忆中搜索匹配项
        3. 返回排序后的相关记忆

        Args:
            user_id: 用户 ID
            context_text: 对话文本
            limit: 返回数量

        Returns:
            相关记忆列表（按相关性排序）
        """
        # 简单的关键词提取（实际项目可用 NLP）
        keywords = extract_keywords(context_text)

        all_memories = EpisodicMemory.query.filter_by(user_id=user_id).all()

        scored_memories = []
        for memory in all_memories:
            score = 0

            # 标题匹配
            if any(kw.lower() in memory.title.lower() for kw in keywords):
                score += 1.0

            # 描述匹配
            if any(kw.lower() in memory.description.lower() for kw in keywords):
                score += 0.5

            # 地点匹配
            if memory.location and any(kw.lower() == memory.location.lower() for kw in keywords):
                score += 0.8

            # 人物匹配
            if memory.people_involved:
                matching_people = [p for p in memory.people_involved
                                 if any(kw.lower() == p.lower() for kw in keywords)]
                score += len(matching_people) * 0.8

            if score > 0:
                scored_memories.append({
                    'memory': memory.to_dict(),
                    'relevance_score': score,
                })

        # 按相关性排序
        scored_memories.sort(key=lambda x: x['relevance_score'], reverse=True)
        return [item['memory'] for item in scored_memories[:limit]]

    # ============ 5. 完整主动检索流程 ============

    @staticmethod
    def get_proactive_recommendations(user_id: str, context_text: str = None,
                                     current_emotions: list = None) -> dict:
        """
        生成综合的主动检索推荐

        Returns:
            {
                'anniversaries': [纪念日列表],
                'emotion_related': [情绪关联记忆],
                'contextual': [上下文相关记忆],
                'summary': '推荐摘要文本',
            }
        """
        result = {
            'anniversaries': ActiveRetrievalService.find_anniversaries(user_id, days_ahead=30),
            'emotion_related': [],
            'contextual': [],
            'summary': '',
        }

        # 情绪关联推荐
        if current_emotions:
            result['emotion_related'] = ActiveRetrievalService.find_by_emotion_similarity(
                user_id, current_emotions, limit=3
            )

        # 上下文推荐
        if context_text:
            result['contextual'] = ActiveRetrievalService.find_contextual_memories(
                user_id, context_text, limit=3
            )

        # 生成摘要
        summary_parts = []
        if result['anniversaries']:
            next_anniversary = result['anniversaries'][0]
            summary_parts.append(
                f"📅 即将到来的纪念日：{next_anniversary['days_until']} 天后 - "
                f"{next_anniversary['title']}"
            )

        if result['emotion_related']:
            summary_parts.append(f"💭 找到 {len(result['emotion_related'])} 个相似情绪的回忆")

        if result['contextual']:
            summary_parts.append(f"🔗 找到 {len(result['contextual'])} 个相关的记忆")

        result['summary'] = '\n'.join(summary_parts)
        return result


def extract_keywords(text: str, limit: int = 10) -> list:
    """
    从文本中提取关键词

    简单实现：分词 + 过滤停用词

    实际项目可用：
    - jieba（中文分词）
    - spaCy（NLP）
    - TextRank（关键词提取）
    """
    import re

    # 中文停用词
    stopwords = {
        '的', '和', '在', '是', '了', '有', '我', '你', '他', '她', '它',
        '这', '那', '什么', '哪', '多', '很', '也', '要', '被', '把',
        '从', '对', '给', '中', '里', '到', '为', '以', '与', '及',
        '但', '或', '能', '可', '会', '应', '按', '得', '等', '等等'
    }

    # 分词：逐字分割中文，分词提取英文
    chinese_chars = re.findall(r'[一-鿿]', text)
    english_words = re.findall(r'[a-zA-Z]{2,}', text)

    words = chinese_chars + english_words

    # 过滤停用词
    keywords = [w for w in words if w not in stopwords]

    # 去重并保留高频词
    from collections import Counter
    counter = Counter(keywords)

    return [word for word, _ in counter.most_common(limit)]
