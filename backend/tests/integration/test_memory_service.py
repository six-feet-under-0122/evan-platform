"""
记忆服务集成测试

测试 MemoryService 的核心功能：CRUD + 注入逻辑
"""
import pytest
from app.services.memory_service import MemoryService
from app.models.core_memory import CoreMemory, MemoryCategory
from app.common.errors import AppError


@pytest.mark.integration
class TestMemoryServiceCRUD:
    """记忆服务 CRUD 测试"""

    def test_create_memory_success(self, app, test_user):
        """测试创建记忆（正常流程）"""
        with app.app_context():
            memory = MemoryService.create(
                user_id=test_user.id,
                category=MemoryCategory.PROFILE,
                key='nickname',
                value='小兔',
                importance=1.0
            )

            assert memory.id is not None
            assert memory.user_id == test_user.id
            assert memory.category == MemoryCategory.PROFILE
            assert memory.key == 'nickname'
            assert memory.value == '小兔'
            assert memory.importance == 1.0
            assert memory.source == 'manual'
            assert memory.confidence == 1.0

    def test_create_memory_invalid_category(self, app, test_user):
        """测试创建记忆（非法分类）"""
        with app.app_context():
            with pytest.raises(AppError) as exc_info:
                MemoryService.create(
                    user_id=test_user.id,
                    category='invalid_category',  # ← 非法分类
                    key='test',
                    value='test'
                )

            assert '非法的记忆分类' in str(exc_info.value)

    def test_list_memories_empty(self, app, test_user):
        """测试列出空记忆列表"""
        with app.app_context():
            memories = MemoryService.list_by_user(test_user.id)
            assert len(memories) == 0

    def test_list_memories_by_category(self, app, test_user):
        """测试按分类查询记忆"""
        with app.app_context():
            # 创建不同分类的记忆
            MemoryService.create(test_user.id, 'profile', 'name', 'Alice', 1.0)
            MemoryService.create(test_user.id, 'profile', 'age', '25', 0.8)
            MemoryService.create(test_user.id, 'trigger', 'danger', '深夜孤独', 1.0)
            MemoryService.create(test_user.id, 'preference', 'food', '喜欢草莓', 0.5)

            # 查询所有
            all_memories = MemoryService.list_by_user(test_user.id)
            assert len(all_memories) == 4

            # 只查询 profile
            profile_memories = MemoryService.list_by_user(test_user.id, category='profile')
            assert len(profile_memories) == 2
            assert all(m.category == 'profile' for m in profile_memories)

            # 只查询 trigger
            trigger_memories = MemoryService.list_by_user(test_user.id, category='trigger')
            assert len(trigger_memories) == 1
            assert trigger_memories[0].key == 'danger'

    def test_update_memory_success(self, app, test_user):
        """测试更新记忆"""
        with app.app_context():
            # 创建
            memory = MemoryService.create(test_user.id, 'profile', 'name', '旧名字', 0.5)
            memory_id = memory.id

            # 更新
            updated = MemoryService.update(
                memory_id,
                test_user.id,
                value='新名字',
                importance=0.9
            )

            assert updated.value == '新名字'
            assert updated.importance == 0.9
            assert updated.key == 'name'  # 未更新的字段保持不变

    def test_update_memory_not_found(self, app, test_user):
        """测试更新不存在的记忆"""
        with app.app_context():
            with pytest.raises(AppError) as exc_info:
                MemoryService.update('non-existent-id', test_user.id, value='test')

            assert exc_info.value.status == 404
            assert '记忆不存在' in str(exc_info.value)

    def test_update_memory_wrong_user(self, app, test_user, another_user):
        """测试更新别人的记忆（应该失败）"""
        with app.app_context():
            # test_user 创建记忆
            memory = MemoryService.create(test_user.id, 'profile', 'secret', '秘密', 1.0)

            # another_user 尝试更新（应该失败）
            with pytest.raises(AppError) as exc_info:
                MemoryService.update(memory.id, another_user.id, value='窃取数据')

            assert exc_info.value.status == 404

    def test_delete_memory_success(self, app, test_user):
        """测试删除记忆"""
        with app.app_context():
            # 创建
            memory = MemoryService.create(test_user.id, 'profile', 'temp', '临时数据')
            memory_id = memory.id

            # 删除
            MemoryService.delete(memory_id, test_user.id)

            # 验证已删除
            assert CoreMemory.find_by_id(memory_id) is None

    def test_delete_memory_wrong_user(self, app, test_user, another_user):
        """测试删除别人的记忆（应该失败）"""
        with app.app_context():
            # test_user 创建记忆
            memory = MemoryService.create(test_user.id, 'profile', 'secret', '秘密', 1.0)

            # another_user 尝试删除（应该失败）
            with pytest.raises(AppError) as exc_info:
                MemoryService.delete(memory.id, another_user.id)

            assert exc_info.value.status == 404


@pytest.mark.integration
class TestMemoryInjection:
    """记忆注入逻辑测试"""

    def test_build_injection_empty(self, app, test_user):
        """测试空记忆注入"""
        with app.app_context():
            injection = MemoryService.build_injection(test_user.id)
            assert injection == ''

    def test_build_injection_with_data(self, app, test_user):
        """测试记忆注入（有数据）"""
        with app.app_context():
            # 创建不同分类的记忆
            MemoryService.create(test_user.id, 'trigger', 'danger', '深夜孤独预警', 1.0)
            MemoryService.create(test_user.id, 'profile', 'nickname', '小兔', 1.0)
            MemoryService.create(test_user.id, 'preference', 'food', '喜欢草莓', 0.6)
            MemoryService.create(test_user.id, 'goal', 'career', '进大厂', 0.9)

            injection = MemoryService.build_injection(test_user.id, max_chars=1000)

            # 验证内容存在
            assert '深夜孤独预警' in injection
            assert '小兔' in injection
            assert '喜欢草莓' in injection
            assert '进大厂' in injection

            # 验证分类标题存在
            assert '【需要你格外留意/关心的情境】' in injection
            assert '【关于她的画像】' in injection
            assert '【她的偏好】' in injection
            assert '【她的人生目标】' in injection

    def test_build_injection_category_order(self, app, test_user):
        """测试注入时分类顺序（trigger 最先）"""
        with app.app_context():
            MemoryService.create(test_user.id, 'preference', 'food', '喜欢草莓', 0.6)
            MemoryService.create(test_user.id, 'trigger', 'danger', '深夜孤独', 1.0)
            MemoryService.create(test_user.id, 'profile', 'nickname', '小兔', 1.0)

            injection = MemoryService.build_injection(test_user.id)

            # trigger 应该最先出现
            trigger_pos = injection.find('深夜孤独')
            profile_pos = injection.find('小兔')
            preference_pos = injection.find('喜欢草莓')

            assert trigger_pos < profile_pos < preference_pos

    def test_build_injection_importance_order(self, app, test_user):
        """测试同一分类内按重要性排序"""
        with app.app_context():
            # 创建不同重要性的记忆（同一分类）
            MemoryService.create(test_user.id, 'profile', 'low', '低重要性', 0.3)
            MemoryService.create(test_user.id, 'profile', 'high', '高重要性', 0.9)
            MemoryService.create(test_user.id, 'profile', 'medium', '中重要性', 0.6)

            injection = MemoryService.build_injection(test_user.id)

            # 同一分类内，高重要性应该在前面
            high_pos = injection.find('高重要性')
            medium_pos = injection.find('中重要性')
            low_pos = injection.find('低重要性')

            assert high_pos < medium_pos < low_pos

    def test_build_injection_max_chars(self, app, test_user):
        """测试字符数限制"""
        with app.app_context():
            # 创建很多长记忆
            for i in range(20):
                MemoryService.create(
                    test_user.id,
                    'preference',
                    f'item_{i}',
                    f'这是第 {i} 条很长的记忆内容，包含很多文字' * 3,
                    importance=0.5
                )

            # 设置严格的字符限制
            injection = MemoryService.build_injection(test_user.id, max_chars=200)

            # 验证不会超出太多（允许一行的误差）
            assert len(injection) <= 300, f"注入内容过长: {len(injection)} 字符"

    def test_build_injection_user_isolation(self, app, test_user, another_user):
        """测试用户间的记忆隔离"""
        with app.app_context():
            # 给 test_user 创建记忆
            MemoryService.create(test_user.id, 'profile', 'secret', 'user1 的秘密', 1.0)

            # 给 another_user 创建记忆
            MemoryService.create(another_user.id, 'profile', 'secret', 'user2 的秘密', 1.0)

            # 验证隔离
            injection1 = MemoryService.build_injection(test_user.id)
            injection2 = MemoryService.build_injection(another_user.id)

            assert 'user1 的秘密' in injection1
            assert 'user1 的秘密' not in injection2

            assert 'user2 的秘密' in injection2
            assert 'user2 的秘密' not in injection1

    @pytest.mark.parametrize("max_chars,min_expected", [
        (2000, 4),  # 足够长，至少 4 条应该在
        (100, 1),   # 很短，至少 1 条高重要性的
    ])
    def test_build_injection_truncation(self, app, test_user, max_chars, min_expected):
        """测试注入截断（参数化测试）"""
        with app.app_context():
            # 创建 5 条不同重要性的记忆
            for i in range(5):
                MemoryService.create(
                    test_user.id,
                    'profile',
                    f'item_{i}',
                    f'内容 {i}',
                    importance=1.0 - i * 0.15  # 1.0, 0.85, 0.7, 0.55, 0.4
                )

            injection = MemoryService.build_injection(test_user.id, max_chars=max_chars)

            # 统计实际出现的项目数
            actual_items = sum(1 for i in range(5) if f'内容 {i}' in injection)

            # 应该至少有 min_expected 条（高重要性的）
            assert actual_items >= min_expected
