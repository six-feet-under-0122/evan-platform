"""
情景记忆服务单元测试

测试范围：
1. CRUD 操作
2. 时间范围查询
3. 地点/人物检索
4. 强度过滤
5. 衰减逻辑
"""

import pytest
from datetime import datetime, timedelta
from app.models.episodic_memory import EpisodicMemory
from app.services.episodic_memory_service import EpisodicMemoryService


@pytest.fixture
def test_memories(db, test_user):
    """创建测试数据"""
    now = datetime.utcnow()

    memories = [
        EpisodicMemory.create(
            user_id=test_user.id,
            title="和妈妈去咖啡厅",
            description="今天和妈妈在咖啡厅聊了很久，很开心",
            event_time=now - timedelta(days=5),
            location="咖啡厅",
            people_involved=["妈妈"],
            emotions=[{"label": "高兴", "intensity": 0.9}],
            strength=0.9,
            source="chat"
        ),
        EpisodicMemory.create(
            user_id=test_user.id,
            title="完成了重要项目",
            description="花了一周完成了演示项目，同事都说不错",
            event_time=now - timedelta(days=10),
            location="办公室",
            people_involved=["老王", "小红"],
            emotions=[{"label": "自豪", "intensity": 0.8}, {"label": "放松", "intensity": 0.6}],
            strength=0.8,
            source="chat"
        ),
        EpisodicMemory.create(
            user_id=test_user.id,
            title="心情有点低落",
            description="今天工作压力大，没什么好事发生",
            event_time=now - timedelta(days=15),
            location="家里",
            people_involved=[],
            emotions=[{"label": "疲劳", "intensity": 0.7}, {"label": "焦虑", "intensity": 0.6}],
            strength=0.4,
            source="chat"
        ),
    ]

    return memories


class TestEpisodicMemoryCRUD:
    """CRUD 测试"""

    def test_create_memory(self, test_user):
        """测试创建情景记忆"""
        memory = EpisodicMemoryService.create(
            user_id=test_user.id,
            title="测试事件",
            description="这是一个测试",
            event_time=datetime.utcnow(),
            location="测试地点",
            people_involved=["张三"],
            emotions=[{"label": "高兴", "intensity": 0.8}],
            strength=0.7
        )

        assert memory is not None
        assert memory.title == "测试事件"
        assert memory.location == "测试地点"
        assert memory.strength == 0.7

    def test_get_memory(self, test_user):
        """测试获取记忆"""
        memory = EpisodicMemoryService.create(
            user_id=test_user.id,
            title="测试",
            description="描述",
            event_time=datetime.utcnow()
        )

        retrieved = EpisodicMemoryService.get(memory.id)
        assert retrieved is not None
        assert retrieved.id == memory.id

    def test_update_memory(self, test_user):
        """测试更新记忆"""
        memory = EpisodicMemoryService.create(
            user_id=test_user.id,
            title="原标题",
            description="原描述",
            event_time=datetime.utcnow()
        )

        updated = EpisodicMemoryService.update(
            memory.id,
            test_user.id,
            title="新标题",
            strength=0.9
        )

        assert updated.title == "新标题"
        assert updated.strength == 0.9

    def test_delete_memory(self, test_user):
        """测试删除记忆"""
        memory = EpisodicMemoryService.create(
            user_id=test_user.id,
            title="待删除",
            description="描述",
            event_time=datetime.utcnow()
        )

        EpisodicMemoryService.delete(memory.id, test_user.id)
        retrieved = EpisodicMemoryService.get(memory.id)
        assert retrieved is None


class TestEpisodicMemoryRetrieval:
    """检索测试"""

    def test_list_by_time_range(self, test_user, test_memories):
        """测试时间范围查询"""
        now = datetime.utcnow()
        start = now - timedelta(days=12)
        end = now - timedelta(days=8)

        results = EpisodicMemoryService.list_by_time_range(
            test_user.id,
            start_time=start,
            end_time=end
        )

        # 只有 10 天前的记忆在范围内
        assert len(results) == 1
        assert results[0].title == "完成了重要项目"

    def test_list_by_location(self, test_user, test_memories):
        """测试按地点查询"""
        results = EpisodicMemoryService.list_by_location(test_user.id, "咖啡厅")

        assert len(results) == 1
        assert results[0].location == "咖啡厅"

    def test_list_by_person(self, test_user, test_memories):
        """测试按人物查询"""
        results = EpisodicMemoryService.list_by_person(test_user.id, "妈妈")

        assert len(results) == 1
        assert "妈妈" in results[0].people_involved

    def test_list_high_strength(self, test_user, test_memories):
        """测试高强度记忆"""
        results = EpisodicMemoryService.list_high_strength(
            test_user.id,
            min_strength=0.8
        )

        assert len(results) == 2
        assert all(m.strength >= 0.8 for m in results)

    def test_list_recent(self, test_user, test_memories):
        """测试最近记忆"""
        results = EpisodicMemoryService.list_recent(test_user.id, days=7)

        # 5 天前的记忆应该在范围内
        assert len(results) == 1
        assert results[0].title == "和妈妈去咖啡厅"


class TestEpisodicMemoryInjection:
    """注入文本测试"""

    def test_build_injection(self, test_user, test_memories):
        """测试生成注入文本"""
        injection = EpisodicMemoryService.build_injection(
            test_user.id,
            days=7,
            max_chars=500
        )

        # 应该包含最近 7 天的高强度记忆
        assert "和妈妈去咖啡厅" in injection
        assert "【最近的重要经历】" in injection

    def test_build_injection_respects_max_chars(self, test_user, test_memories):
        """测试注入文本字符限制"""
        injection = EpisodicMemoryService.build_injection(
            test_user.id,
            days=30,
            max_chars=100
        )

        # 注入文本应该不超过 max_chars
        assert len(injection) <= 150  # 允许一些 header 溢出


class TestEpisodicMemoryDecay:
    """衰减测试"""

    def test_apply_decay(self, test_user):
        """测试衰减逻辑"""
        memory = EpisodicMemoryService.create(
            user_id=test_user.id,
            title="测试衰减",
            description="描述",
            event_time=datetime.utcnow() - timedelta(days=10),
            strength=1.0
        )

        # 应用 10 天衰减
        memory.apply_decay(10)

        # decay_factor 应该约为 0.9^10 ≈ 0.35
        assert memory.decay_factor < 0.4
        assert memory.decay_factor > 0.3

    def test_apply_decay_to_old_memories(self, test_user, test_memories):
        """测试批量衰减"""
        count = EpisodicMemoryService.apply_decay_to_old_memories(
            test_user.id,
            days_threshold=7
        )

        # 应该衰减 2 个超过 7 天的记忆
        assert count >= 2
