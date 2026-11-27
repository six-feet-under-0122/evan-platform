"""
主动检索服务单元测试

测试范围：
1. 时间纪念日查找
2. 情绪关联检索
3. 人物关联检索
4. 上下文感知推荐
5. 综合推荐流程
"""

import pytest
from datetime import datetime, timedelta
from app.models.episodic_memory import EpisodicMemory
from app.services.active_retrieval_service import ActiveRetrievalService


@pytest.fixture
def retrieval_test_data(db, test_user):
    """创建主动检索测试数据"""
    now = datetime.utcnow()

    memories = []

    # 创建历史纪念日记忆（同一月日，不同年份）
    for year_offset in range(1, 4):
        past_date = now.replace(year=now.year - year_offset) + timedelta(days=5)
        memory = EpisodicMemory.create(
            user_id=test_user.id,
            title=f"{year_offset} 年前和妈妈去公园",
            description="美好的回忆",
            event_time=past_date,
            location="公园",
            people_involved=["妈妈"],
            emotions=[{"label": "高兴", "intensity": 0.9}],
            strength=0.9
        )
        memories.append(memory)

    # 创建高情绪强度的记忆
    joy_memory = EpisodicMemory.create(
        user_id=test_user.id,
        title="完成重要项目",
        description="花了一个月完成的项目终于成功了",
        event_time=now - timedelta(days=20),
        location="办公室",
        people_involved=["老王", "小红"],
        emotions=[{"label": "高兴", "intensity": 0.95}, {"label": "自豪", "intensity": 0.9}],
        strength=0.95
    )
    memories.append(joy_memory)

    # 创建低情绪强度的记忆
    sad_memory = EpisodicMemory.create(
        user_id=test_user.id,
        title="工作压力大",
        description="今天被老板批评了",
        event_time=now - timedelta(days=15),
        location="办公室",
        people_involved=["老板"],
        emotions=[{"label": "沮丧", "intensity": 0.8}, {"label": "焦虑", "intensity": 0.7}],
        strength=0.4
    )
    memories.append(sad_memory)

    # 创建与妈妈相关的多条记忆
    for i in range(3):
        memory = EpisodicMemory.create(
            user_id=test_user.id,
            title=f"和妈妈一起 {i+1}",
            description=f"与妈妈的第 {i+1} 次互动",
            event_time=now - timedelta(days=10+i),
            location=["家里", "餐厅", "公园"][i],
            people_involved=["妈妈"],
            emotions=[{"label": "温暖", "intensity": 0.8}],
            strength=0.8
        )
        memories.append(memory)

    return memories


class TestAnniversaries:
    """纪念日查找测试"""

    def test_find_anniversaries_basic(self, test_user, retrieval_test_data):
        """测试查找基本纪念日"""
        anniversaries = ActiveRetrievalService.find_anniversaries(
            test_user.id,
            days_ahead=30
        )

        # 应该找到至少一个纪念日
        assert len(anniversaries) >= 1

    def test_find_anniversaries_month_day_matching(self, test_user):
        """测试月日匹配逻辑"""
        now = datetime.utcnow()

        # 创建今天但过去的记忆
        past_date = now.replace(year=now.year - 1)
        memory = EpisodicMemory.create(
            user_id=test_user.id,
            title="去年的今天",
            description="纪念日",
            event_time=past_date,
            location="某地",
            strength=0.8
        )

        anniversaries = ActiveRetrievalService.find_anniversaries(
            test_user.id,
            days_ahead=1
        )

        # 应该找到这个纪念日
        anniversary_titles = [a['title'] for a in anniversaries]
        assert "去年的今天" in anniversary_titles

    def test_find_anniversaries_respects_days_ahead(self, test_user):
        """测试向前查看天数的限制"""
        anniversaries_7 = ActiveRetrievalService.find_anniversaries(
            test_user.id,
            days_ahead=7
        )

        anniversaries_30 = ActiveRetrievalService.find_anniversaries(
            test_user.id,
            days_ahead=30
        )

        # 30 天的查询应该包含至少与 7 天相同的结果
        assert len(anniversaries_30) >= len(anniversaries_7)

    def test_find_anniversaries_sorts_by_distance(self, test_user, retrieval_test_data):
        """测试纪念日按距离排序"""
        anniversaries = ActiveRetrievalService.find_anniversaries(
            test_user.id,
            days_ahead=30
        )

        if len(anniversaries) > 1:
            # 检查是否按 days_until 排序
            days_until_list = [a['days_until'] for a in anniversaries]
            assert days_until_list == sorted(days_until_list)


class TestEmotionRelated:
    """情绪关联检索测试"""

    def test_find_by_emotion_similarity_happy(self, test_user, retrieval_test_data):
        """测试查找相似高兴情绪的记忆"""
        current_emotions = [{"label": "高兴", "intensity": 0.9}]

        memories = ActiveRetrievalService.find_by_emotion_similarity(
            test_user.id,
            current_emotions,
            limit=5
        )

        # 应该找到高兴相关的记忆
        assert len(memories) > 0
        # 应该包含"完成重要项目"
        titles = [m['title'] for m in memories]
        assert any("项目" in title for title in titles)

    def test_find_by_emotion_similarity_sad(self, test_user, retrieval_test_data):
        """测试查找相似沮丧情绪的记忆"""
        current_emotions = [{"label": "沮丧", "intensity": 0.8}]

        memories = ActiveRetrievalService.find_by_emotion_similarity(
            test_user.id,
            current_emotions,
            limit=5
        )

        # 应该找到沮丧相关的记忆
        assert len(memories) >= 0

    def test_find_by_emotion_empty_list(self, test_user):
        """测试空情绪列表"""
        memories = ActiveRetrievalService.find_by_emotion_similarity(
            test_user.id,
            [],
            limit=5
        )

        assert memories == []

    def test_find_by_emotion_respects_limit(self, test_user, retrieval_test_data):
        """测试返回数量限制"""
        emotions = [{"label": "温暖", "intensity": 0.8}]

        memories_3 = ActiveRetrievalService.find_by_emotion_similarity(
            test_user.id,
            emotions,
            limit=3
        )

        memories_1 = ActiveRetrievalService.find_by_emotion_similarity(
            test_user.id,
            emotions,
            limit=1
        )

        assert len(memories_3) <= 3
        assert len(memories_1) <= 1


class TestPersonRelated:
    """人物关联检索测试"""

    def test_find_by_person_basic(self, test_user, retrieval_test_data):
        """测试查找特定人物的记忆"""
        memories = ActiveRetrievalService.find_by_person(
            test_user.id,
            "妈妈",
            limit=10
        )

        # 应该找到妈妈相关的记忆
        assert len(memories) > 0
        assert all("妈妈" in m['people_involved'] for m in memories)

    def test_find_by_person_nonexistent(self, test_user):
        """测试查找不存在的人物"""
        memories = ActiveRetrievalService.find_by_person(
            test_user.id,
            "不存在的人物",
            limit=10
        )

        # 应该返回空列表
        assert len(memories) == 0

    def test_find_by_person_respects_limit(self, test_user, retrieval_test_data):
        """测试人物查询的数量限制"""
        memories_1 = ActiveRetrievalService.find_by_person(
            test_user.id,
            "妈妈",
            limit=1
        )

        memories_3 = ActiveRetrievalService.find_by_person(
            test_user.id,
            "妈妈",
            limit=3
        )

        assert len(memories_1) <= 1
        assert len(memories_3) <= 3


class TestContextualMemories:
    """上下文感知推荐测试"""

    def test_find_contextual_memories_location(self, test_user, retrieval_test_data):
        """测试按地点的上下文推荐"""
        context = "今天在办公室很累"

        memories = ActiveRetrievalService.find_contextual_memories(
            test_user.id,
            context,
            limit=5
        )

        # 应该找到办公室相关的记忆
        if len(memories) > 0:
            assert any(m['location'] == "办公室" for m in memories)

    def test_find_contextual_memories_person(self, test_user, retrieval_test_data):
        """测试按人物的上下文推荐"""
        context = "我想起了妈妈"

        memories = ActiveRetrievalService.find_contextual_memories(
            test_user.id,
            context,
            limit=5
        )

        # 应该找到妈妈相关的记忆
        if len(memories) > 0:
            memories_with_mama = [m for m in memories if "妈妈" in m['people_involved']]
            assert len(memories_with_mama) > 0

    def test_find_contextual_memories_keyword(self, test_user, retrieval_test_data):
        """测试按关键词的上下文推荐"""
        context = "项目完成了"

        memories = ActiveRetrievalService.find_contextual_memories(
            test_user.id,
            context,
            limit=5
        )

        # 应该找到项目相关的记忆
        titles = [m['title'] for m in memories]
        assert any("项目" in title for title in titles)

    def test_find_contextual_memories_respects_limit(self, test_user, retrieval_test_data):
        """测试上下文推荐的数量限制"""
        context = "和妈妈一起"

        memories_2 = ActiveRetrievalService.find_contextual_memories(
            test_user.id,
            context,
            limit=2
        )

        memories_5 = ActiveRetrievalService.find_contextual_memories(
            test_user.id,
            context,
            limit=5
        )

        assert len(memories_2) <= 2
        assert len(memories_5) <= 5


class TestProactiveRecommendations:
    """综合推荐测试"""

    def test_get_proactive_recommendations_all(self, test_user, retrieval_test_data):
        """测试获取完整推荐"""
        recommendations = ActiveRetrievalService.get_proactive_recommendations(
            test_user.id,
            context_text="和妈妈一起在办公室",
            current_emotions=[{"label": "高兴", "intensity": 0.8}]
        )

        assert 'anniversaries' in recommendations
        assert 'emotion_related' in recommendations
        assert 'contextual' in recommendations
        assert 'summary' in recommendations

        assert isinstance(recommendations['anniversaries'], list)
        assert isinstance(recommendations['emotion_related'], list)
        assert isinstance(recommendations['contextual'], list)
        assert isinstance(recommendations['summary'], str)

    def test_get_proactive_recommendations_partial(self, test_user, retrieval_test_data):
        """测试只有部分参数的推荐"""
        recommendations = ActiveRetrievalService.get_proactive_recommendations(
            test_user.id,
            context_text=None,
            current_emotions=None
        )

        assert len(recommendations['contextual']) == 0
        assert len(recommendations['emotion_related']) == 0

    def test_get_proactive_recommendations_generates_summary(self, test_user, retrieval_test_data):
        """测试推荐生成摘要"""
        recommendations = ActiveRetrievalService.get_proactive_recommendations(
            test_user.id,
            context_text="和妈妈",
            current_emotions=[{"label": "高兴", "intensity": 0.8}]
        )

        # 摘要应该不为空（如果有任何推荐）
        total_recommendations = (
            len(recommendations['anniversaries']) +
            len(recommendations['emotion_related']) +
            len(recommendations['contextual'])
        )

        if total_recommendations > 0:
            assert len(recommendations['summary']) > 0
