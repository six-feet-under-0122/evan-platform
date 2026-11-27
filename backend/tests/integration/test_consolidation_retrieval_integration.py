"""
集成测试 - 情景记忆、巩固、主动检索的完整流程

测试范围：
1. API 端点功能
2. 端到端的聊天 → 记忆创建 → 检索流程
3. 数据库状态一致性
4. 错误处理
"""

import pytest
from datetime import datetime, timedelta
from app.models.episodic_memory import EpisodicMemory
from app.models.user_state_snapshot import UserStateSnapshot
from app.services.chat_service import ChatService
from app.services.episodic_memory_service import EpisodicMemoryService
from app.services.memory_consolidation_service import MemoryConsolidationService
from app.services.active_retrieval_service import ActiveRetrievalService


class TestConsolidationAPI:
    """巩固 API 集成测试"""

    def test_daily_summary_endpoint(self, client, auth_header, test_user, db):
        """测试每日摘要 API"""
        # 先创建测试数据
        now = datetime.utcnow()
        for i in range(3):
            EpisodicMemory.create(
                user_id=test_user.id,
                title=f"事件 {i}",
                description=f"描述 {i}",
                event_time=now - timedelta(days=i),
                strength=0.8
            )

        response = client.get(
            '/api/consolidation/daily-summary?days=7',
            headers=auth_header
        )

        assert response.status_code == 200
        data = response.get_json()
        assert 'data' in data
        assert 'summary' in data['data']
        assert '摘要' in data['data']['summary']

    def test_behavior_patterns_endpoint(self, client, auth_header, test_user, db):
        """测试行为规则 API"""
        now = datetime.utcnow()
        EpisodicMemory.create(
            user_id=test_user.id,
            title="办公室工作",
            description="描述",
            event_time=now,
            location="办公室",
            people_involved=["老王"],
            strength=0.9
        )

        response = client.get(
            '/api/consolidation/behavior-patterns?days=30',
            headers=auth_header
        )

        assert response.status_code == 200
        data = response.get_json()
        assert 'data' in data
        assert 'patterns' in data['data']

    def test_run_consolidation_endpoint(self, client, auth_header, test_user, db):
        """测试运行巩固 API"""
        now = datetime.utcnow()
        for i in range(3):
            EpisodicMemory.create(
                user_id=test_user.id,
                title=f"事件 {i}",
                description=f"描述 {i}",
                event_time=now - timedelta(days=i+10),
                strength=0.8
            )

        response = client.post(
            '/api/consolidation/run-consolidation',
            headers=auth_header,
            json={}
        )

        assert response.status_code == 200
        data = response.get_json()
        assert 'data' in data
        assert 'summary' in data['data']
        assert 'patterns' in data['data']
        assert 'decayed_count' in data['data']
        assert 'merged_count' in data['data']

    def test_apply_decay_endpoint(self, client, auth_header, test_user, db):
        """测试衰减 API"""
        now = datetime.utcnow()
        EpisodicMemory.create(
            user_id=test_user.id,
            title="旧事件",
            description="描述",
            event_time=now - timedelta(days=10),
            strength=1.0
        )

        response = client.post(
            '/api/consolidation/apply-decay',
            headers=auth_header,
            json={'days_threshold': 7}
        )

        assert response.status_code == 200
        data = response.get_json()
        assert 'decayed_count' in data['data']

    def test_merge_similar_endpoint(self, client, auth_header, test_user, db):
        """测试合并相似记忆 API"""
        now = datetime.utcnow()
        EpisodicMemory.create(
            user_id=test_user.id,
            title="和妈妈去咖啡厅",
            description="描述 1",
            event_time=now - timedelta(hours=1),
            location="咖啡厅",
            strength=0.8
        )
        EpisodicMemory.create(
            user_id=test_user.id,
            title="和妈妈在咖啡厅",
            description="描述 2",
            event_time=now,
            location="咖啡厅",
            strength=0.7
        )

        response = client.post(
            '/api/consolidation/merge-similar',
            headers=auth_header,
            json={'similarity_threshold': 0.5}
        )

        assert response.status_code == 200
        data = response.get_json()
        assert 'merged_count' in data['data']


class TestRetrievalAPI:
    """主动检索 API 集成测试"""

    def test_anniversaries_endpoint(self, client, auth_header, test_user, db):
        """测试纪念日 API"""
        now = datetime.utcnow()
        # 创建去年同日的记忆
        past_date = now.replace(year=now.year - 1) - timedelta(days=5)
        EpisodicMemory.create(
            user_id=test_user.id,
            title="去年的纪念日",
            description="描述",
            event_time=past_date,
            strength=0.8
        )

        response = client.get(
            '/api/retrieval/anniversaries?days_ahead=30',
            headers=auth_header
        )

        assert response.status_code == 200
        data = response.get_json()
        assert 'anniversaries' in data['data']

    def test_emotion_related_endpoint(self, client, auth_header, test_user, db):
        """测试情绪关联 API"""
        now = datetime.utcnow()
        EpisodicMemory.create(
            user_id=test_user.id,
            title="高兴的事",
            description="描述",
            event_time=now,
            emotions=[{"label": "高兴", "intensity": 0.9}],
            strength=0.8
        )

        response = client.post(
            '/api/retrieval/emotion-related',
            headers=auth_header,
            json={
                'emotions': [{"label": "高兴", "intensity": 0.8}],
                'limit': 5
            }
        )

        assert response.status_code == 200
        data = response.get_json()
        assert 'memories' in data['data']
        assert isinstance(data['data']['memories'], list)

    def test_person_endpoint(self, client, auth_header, test_user, db):
        """测试人物查询 API"""
        now = datetime.utcnow()
        EpisodicMemory.create(
            user_id=test_user.id,
            title="和妈妈一起",
            description="描述",
            event_time=now,
            people_involved=["妈妈"],
            strength=0.8
        )

        response = client.get(
            '/api/retrieval/person/妈妈?limit=10',
            headers=auth_header
        )

        assert response.status_code == 200
        data = response.get_json()
        assert 'memories' in data['data']

    def test_contextual_endpoint(self, client, auth_header, test_user, db):
        """测试上下文推荐 API"""
        now = datetime.utcnow()
        EpisodicMemory.create(
            user_id=test_user.id,
            title="办公室工作",
            description="描述",
            event_time=now,
            location="办公室",
            strength=0.8
        )

        response = client.post(
            '/api/retrieval/contextual',
            headers=auth_header,
            json={'context': '在办公室', 'limit': 5}
        )

        assert response.status_code == 200
        data = response.get_json()
        assert 'memories' in data['data']

    def test_recommendations_endpoint(self, client, auth_header, test_user, db):
        """测试综合推荐 API"""
        now = datetime.utcnow()
        EpisodicMemory.create(
            user_id=test_user.id,
            title="事件",
            description="描述",
            event_time=now - timedelta(days=5),
            location="某地",
            emotions=[{"label": "高兴", "intensity": 0.8}],
            strength=0.8
        )

        response = client.post(
            '/api/retrieval/recommendations',
            headers=auth_header,
            json={
                'context': '某地高兴',
                'emotions': [{"label": "高兴", "intensity": 0.8}]
            }
        )

        assert response.status_code == 200
        data = response.get_json()
        assert 'anniversaries' in data['data']
        assert 'emotion_related' in data['data']
        assert 'contextual' in data['data']
        assert 'summary' in data['data']


class TestEndToEndFlow:
    """端到端流程测试"""

    def test_chat_creates_episodic_memory(self, test_user, db):
        """测试聊天自动创建情景记忆"""
        # 创建 session
        from app.models.session import Session
        session = Session(
            user_id=test_user.id,
            title="测试 session"
        )
        db.session.add(session)
        db.session.commit()

        # 运行聊天（这会创建 UserStateSnapshot 和 EpisodicMemory）
        # 需要 mock EmotionEngine 和 LLM provider
        from app.services.emotion_engine import EmotionEngine
        from app.providers.llm.chatanywhere import ChatAnywhereProvider
        from unittest.mock import patch

        with patch.object(EmotionEngine, 'update_emotion') as mock_emotion, \
             patch.object(ChatAnywhereProvider, 'chat') as mock_llm:
            mock_emotion.return_value = [
                {"label": "高兴", "intensity": 0.8}
            ]
            # Mock LLM 返回助手响应
            mock_llm.return_value = "我也很开心！"

            user_msg, assistant_msg = ChatService.run_turn(
                session_id=session.id,
                user_id=test_user.id,
                user_text="今天很开心",
                model="test-model"
            )

        # 验证 UserStateSnapshot 和 EpisodicMemory 都被创建
        snapshot = UserStateSnapshot.query.filter_by(
            user_id=test_user.id,
            related_message_id=user_msg.id
        ).first()
        assert snapshot is not None
        assert len(snapshot.state_data['emotions']) == 1

        memory = EpisodicMemory.query.filter_by(
            user_id=test_user.id,
            related_message_id=user_msg.id
        ).first()
        assert memory is not None
        assert "开心" in memory.description

    def test_consolidation_uses_episodic_memories(self, test_user, db):
        """测试巩固系统使用情景记忆"""
        now = datetime.utcnow()

        # 创建多条情景记忆
        for i in range(5):
            EpisodicMemory.create(
                user_id=test_user.id,
                title=f"事件 {i}",
                description=f"描述 {i}",
                event_time=now - timedelta(days=i),
                location=["办公室", "家里", "咖啡厅"][i % 3],
                people_involved=[["妈妈"], ["同事"], ["朋友"]][i % 3],
                emotions=[{"label": "高兴", "intensity": 0.8}],
                strength=0.8
            )

        # 运行巩固
        result = MemoryConsolidationService.run_daily_consolidation(test_user.id)

        # 验证巩固结果
        assert len(result['summary']) > 0
        assert "摘要" in result['summary']
        assert result['decayed_count'] >= 0

    def test_retrieval_finds_episodic_memories(self, test_user, db):
        """测试检索系统能找到情景记忆"""
        now = datetime.utcnow()

        # 创建情景记忆
        memory = EpisodicMemory.create(
            user_id=test_user.id,
            title="和妈妈去公园",
            description="美好的一天",
            event_time=now - timedelta(days=1),
            location="公园",
            people_involved=["妈妈"],
            emotions=[{"label": "高兴", "intensity": 0.9}],
            strength=0.9
        )

        # 测试人物检索
        person_memories = ActiveRetrievalService.find_by_person(test_user.id, "妈妈")
        assert len(person_memories) > 0
        assert any(m['id'] == memory.id for m in person_memories)

        # 测试情绪检索
        emotion_memories = ActiveRetrievalService.find_by_emotion_similarity(
            test_user.id,
            [{"label": "高兴", "intensity": 0.9}]
        )
        assert len(emotion_memories) > 0

        # 测试上下文检索
        context_memories = ActiveRetrievalService.find_contextual_memories(
            test_user.id,
            "妈妈公园"
        )
        assert len(context_memories) > 0


class TestErrorHandling:
    """错误处理测试"""

    def test_consolidation_with_no_memories(self, client, auth_header, test_user):
        """测试没有记忆时的巩固"""
        response = client.post(
            '/api/consolidation/run-consolidation',
            headers=auth_header,
            json={}
        )

        assert response.status_code == 200
        data = response.get_json()
        # 应该返回空摘要但不报错
        assert 'data' in data

    def test_retrieval_with_no_matches(self, client, auth_header, test_user):
        """测试没有匹配结果的检索"""
        response = client.post(
            '/api/retrieval/emotion-related',
            headers=auth_header,
            json={'emotions': [{"label": "未知", "intensity": 0.5}]}
        )

        assert response.status_code == 200
        data = response.get_json()
        assert len(data['data']['memories']) == 0

    def test_invalid_request_body(self, client, auth_header, test_user):
        """测试无效请求体"""
        response = client.post(
            '/api/consolidation/apply-decay',
            headers=auth_header,
            json={'invalid_field': 'value'}
        )

        # 应该使用默认值或返回错误
        assert response.status_code in [200, 400]
