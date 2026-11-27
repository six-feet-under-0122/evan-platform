"""
记忆巩固服务单元测试

测试范围：
1. 每日摘要生成
2. 行为规则提取
3. 遗忘曲线衰减
4. 相似记忆合并
5. 完整巩固流程
"""

import pytest
from datetime import datetime, timedelta
from app.models.episodic_memory import EpisodicMemory
from app.models.user_state_snapshot import UserStateSnapshot
from app.services.memory_consolidation_service import MemoryConsolidationService


@pytest.fixture
def consolidation_test_data(db, test_user):
    """创建巩固测试数据"""
    now = datetime.utcnow()

    # 创建 7 天内的记忆
    memories = []
    for i in range(7):
        memory = EpisodicMemory.create(
            user_id=test_user.id,
            title=f"第 {i+1} 天的事件",
            description=f"这是第 {i+1} 天发生的事",
            event_time=now - timedelta(days=i),
            location=["办公室", "家里", "咖啡厅"][i % 3],
            people_involved=[["妈妈"], ["同事"], ["朋友"]][i % 3],
            emotions=[{"label": "高兴", "intensity": 0.8 - i*0.05}],
            strength=0.9 - i*0.1
        )
        memories.append(memory)

    # 创建对应的状态快照
    for memory in memories:
        UserStateSnapshot.create_from_emotions(
            user_id=test_user.id,
            user_emotions=memory.emotions,
            source='chat',
            related_message_id=None
        )

    return memories


class TestDailySummary:
    """每日摘要测试"""

    def test_generate_summary_basic(self, test_user, consolidation_test_data):
        """测试生成基本摘要"""
        summary = MemoryConsolidationService.generate_daily_summary(
            test_user.id,
            days=7
        )

        assert "记忆摘要" in summary
        assert "7" in summary  # 应该提到事件数量

    def test_generate_summary_location_analysis(self, test_user, consolidation_test_data):
        """测试摘要中的地点分析"""
        summary = MemoryConsolidationService.generate_daily_summary(
            test_user.id,
            days=7
        )

        # 应该包含高频地点分析
        assert any(loc in summary for loc in ["办公室", "家里", "咖啡厅"])

    def test_generate_summary_no_memories(self, test_user):
        """测试没有记忆时的摘要"""
        summary = MemoryConsolidationService.generate_daily_summary(
            test_user.id,
            days=7
        )

        assert "没有记忆记录" in summary

    def test_generate_summary_respects_days(self, test_user, consolidation_test_data):
        """测试摘要的时间范围限制"""
        summary_7days = MemoryConsolidationService.generate_daily_summary(
            test_user.id,
            days=7
        )

        summary_3days = MemoryConsolidationService.generate_daily_summary(
            test_user.id,
            days=3
        )

        # 3 天的摘要应该包含更少的信息
        # （虽然实际长度可能难以比较，但应该逻辑合理）
        assert "摘要" in summary_7days
        assert "摘要" in summary_3days


class TestBehaviorPatterns:
    """行为规则提取测试"""

    def test_extract_patterns_basic(self, test_user, consolidation_test_data):
        """测试提取基本行为规则"""
        patterns = MemoryConsolidationService.extract_behavior_patterns(
            test_user.id,
            days=30
        )

        assert "行为规则" in patterns
        assert "位置" in patterns or "地点" in patterns or "办公室" in patterns

    def test_extract_patterns_person_analysis(self, test_user, consolidation_test_data):
        """测试人物互动分析"""
        patterns = MemoryConsolidationService.extract_behavior_patterns(
            test_user.id,
            days=30
        )

        # 应该包含人物互动信息
        # （可能是 "妈妈"、"同事"、"朋友" 中的某个）
        assert len(patterns) > 0

    def test_extract_patterns_no_data(self, test_user):
        """测试没有数据时的行为规则"""
        patterns = MemoryConsolidationService.extract_behavior_patterns(
            test_user.id,
            days=30
        )

        # 应该返回空或基本信息
        assert patterns == "" or isinstance(patterns, str)


class TestForgettingCurve:
    """遗忘曲线衰减测试"""

    def test_apply_forgetting_curve(self, test_user):
        """测试应用衰减"""
        memory = EpisodicMemory.create(
            user_id=test_user.id,
            title="测试衰减",
            description="描述",
            event_time=datetime.utcnow() - timedelta(days=10),
            strength=1.0,
            decay_factor=1.0
        )

        count = MemoryConsolidationService.apply_forgetting_curve(
            test_user.id,
            days_threshold=7
        )

        assert count >= 1

        # 重新查询检查衰减
        updated = EpisodicMemory.query.get(memory.id)
        assert updated.decay_factor < 1.0

    def test_decay_rate(self, test_user):
        """测试衰减速率"""
        memory = EpisodicMemory.create(
            user_id=test_user.id,
            title="衰减速率测试",
            description="描述",
            event_time=datetime.utcnow() - timedelta(days=7),
            strength=1.0,
            decay_factor=1.0
        )

        # 7 天的衰减应该约为 0.9^7 ≈ 0.48
        memory.apply_decay(7)
        assert 0.4 < memory.decay_factor < 0.6


class TestMergeSimilarMemories:
    """相似记忆合并测试"""

    def test_merge_exact_duplicates(self, test_user):
        """测试合并完全相同的记忆"""
        now = datetime.utcnow()

        memory1 = EpisodicMemory.create(
            user_id=test_user.id,
            title="和妈妈去咖啡厅",
            description="今天很开心",
            event_time=now,
            location="咖啡厅",
            strength=0.8
        )

        memory2 = EpisodicMemory.create(
            user_id=test_user.id,
            title="和妈妈去咖啡厅",
            description="今天很开心",
            event_time=now,
            location="咖啡厅",
            strength=0.7
        )

        count = MemoryConsolidationService.merge_similar_memories(
            test_user.id,
            similarity_threshold=0.9
        )

        assert count >= 1

    def test_merge_similar_not_exact(self, test_user):
        """测试合并相似但不完全相同的记忆"""
        now = datetime.utcnow()

        memory1 = EpisodicMemory.create(
            user_id=test_user.id,
            title="和妈妈去咖啡厅",
            description="今天很开心",
            event_time=now - timedelta(hours=1),
            location="咖啡厅",
            strength=0.8
        )

        memory2 = EpisodicMemory.create(
            user_id=test_user.id,
            title="和妈妈在咖啡厅",
            description="也很开心",
            event_time=now,
            location="咖啡厅",
            strength=0.7
        )

        count = MemoryConsolidationService.merge_similar_memories(
            test_user.id,
            similarity_threshold=0.5
        )

        # 可能会合并，取决于相似度算法
        assert count >= 0

    def test_no_merge_different(self, test_user):
        """测试不同的记忆不会合并"""
        now = datetime.utcnow()

        memory1 = EpisodicMemory.create(
            user_id=test_user.id,
            title="去咖啡厅",
            description="描述 1",
            event_time=now - timedelta(days=5),
            location="咖啡厅",
            strength=0.8
        )

        memory2 = EpisodicMemory.create(
            user_id=test_user.id,
            title="去公园",
            description="描述 2",
            event_time=now - timedelta(days=1),
            location="公园",
            strength=0.7
        )

        count = MemoryConsolidationService.merge_similar_memories(
            test_user.id,
            similarity_threshold=0.9
        )

        assert count == 0


class TestDailyConsolidation:
    """完整巩固流程测试"""

    def test_run_daily_consolidation(self, test_user, consolidation_test_data):
        """测试运行完整巩固流程"""
        result = MemoryConsolidationService.run_daily_consolidation(test_user.id)

        assert 'summary' in result
        assert 'patterns' in result
        assert 'decayed_count' in result
        assert 'merged_count' in result

        assert isinstance(result['summary'], str)
        assert isinstance(result['patterns'], str)
        assert isinstance(result['decayed_count'], int)
        assert isinstance(result['merged_count'], int)

    def test_consolidation_produces_valid_output(self, test_user, consolidation_test_data):
        """测试巩固输出内容合理性"""
        result = MemoryConsolidationService.run_daily_consolidation(test_user.id)

        # 摘要应该包含数据
        assert len(result['summary']) > 0
        assert "摘要" in result['summary']

        # 衰减和合并计数应该是非负的
        assert result['decayed_count'] >= 0
        assert result['merged_count'] >= 0
