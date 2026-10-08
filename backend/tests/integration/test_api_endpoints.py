"""
记忆 API 端到端测试

测试 /api/memories/ 相关接口
"""
import pytest


@pytest.mark.integration
class TestMemoryAPI:
    """记忆 API 测试"""

    def test_list_memories_empty(self, client, auth_headers):
        """测试空记忆列表"""
        response = client.get('/api/memories/', headers=auth_headers)

        assert response.status_code == 200
        data = response.json['data']
        assert len(data['memories']) == 0
        assert 'grouped' in data
        assert 'categories' in data

    def test_create_memory_success(self, client, auth_headers):
        """测试创建记忆（正常流程）"""
        response = client.post('/api/memories/',
            headers=auth_headers,
            json={
                'category': 'profile',
                'key': 'nickname',
                'value': '小兔',
                'importance': 1.0
            }
        )

        assert response.status_code == 201
        data = response.json['data']
        assert data['category'] == 'profile'
        assert data['key'] == 'nickname'
        assert data['value'] == '小兔'
        assert data['importance'] == 1.0
        assert data['id'] is not None

    def test_create_memory_missing_fields(self, client, auth_headers):
        """测试创建记忆（缺少必填字段）"""
        response = client.post('/api/memories/',
            headers=auth_headers,
            json={
                'category': 'profile',
                # 缺少 key 和 value
            }
        )

        assert response.status_code == 400
        # TODO: 改成更严谨的断言，检查具体错误内容
        # assert '缺少必填字段' in response.json['error']['message']
        assert 'message' in response.json.get('error', {})

    def test_create_memory_invalid_category(self, client, auth_headers):
        """测试创建记忆（非法分类）"""
        response = client.post('/api/memories/',
            headers=auth_headers,
            json={
                'category': 'invalid_category',
                'key': 'test',
                'value': 'test'
            }
        )

        assert response.status_code == 400
        # TODO: 改成更严谨的断言，检查具体错误内容
        # assert '非法的记忆分类' in response.json['error']['message']
        assert 'message' in response.json.get('error', {})

    def test_create_memory_unauthorized(self, client):
        """测试创建记忆（未登录）"""
        response = client.post('/api/memories/',
            json={'category': 'profile', 'key': 'test', 'value': 'test'}
        )

        assert response.status_code == 401

    def test_list_memories_with_data(self, client, auth_headers):
        """测试列出记忆（有数据）"""
        # 先创建几条记忆
        client.post('/api/memories/', headers=auth_headers,
            json={'category': 'profile', 'key': 'name', 'value': 'Alice', 'importance': 1.0})
        client.post('/api/memories/', headers=auth_headers,
            json={'category': 'trigger', 'key': 'danger', 'value': '深夜孤独', 'importance': 1.0})
        client.post('/api/memories/', headers=auth_headers,
            json={'category': 'preference', 'key': 'food', 'value': '草莓', 'importance': 0.5})

        # 获取列表
        response = client.get('/api/memories/', headers=auth_headers)

        assert response.status_code == 200
        data = response.json['data']
        assert len(data['memories']) == 3

        # 验证分组
        grouped = data['grouped']
        assert 'profile' in grouped
        assert 'trigger' in grouped
        assert 'preference' in grouped
        assert len(grouped['profile']) == 1
        assert len(grouped['trigger']) == 1

    def test_list_memories_filter_by_category(self, client, auth_headers):
        """测试按分类过滤"""
        # 创建记忆
        client.post('/api/memories/', headers=auth_headers,
            json={'category': 'profile', 'key': 'name', 'value': 'Alice'})
        client.post('/api/memories/', headers=auth_headers,
            json={'category': 'trigger', 'key': 'danger', 'value': '深夜孤独'})

        # 只查询 profile
        response = client.get('/api/memories/?category=profile', headers=auth_headers)

        assert response.status_code == 200
        memories = response.json['data']['memories']
        assert len(memories) == 1
        assert memories[0]['category'] == 'profile'

    def test_update_memory_success(self, client, auth_headers):
        """测试更新记忆"""
        # 先创建
        create_resp = client.post('/api/memories/',
            headers=auth_headers,
            json={'category': 'profile', 'key': 'name', 'value': '旧名字'}
        )
        memory_id = create_resp.json['data']['id']

        # 更新
        update_resp = client.patch(f'/api/memories/{memory_id}',
            headers=auth_headers,
            json={'value': '新名字', 'importance': 0.9}
        )

        assert update_resp.status_code == 200
        data = update_resp.json['data']
        assert data['value'] == '新名字'
        assert data['importance'] == 0.9

    def test_update_memory_not_found(self, client, auth_headers):
        """测试更新不存在的记忆"""
        response = client.patch('/api/memories/non-existent-id',
            headers=auth_headers,
            json={'value': '新值'}
        )

        assert response.status_code == 404

    def test_delete_memory_success(self, client, auth_headers):
        """测试删除记忆"""
        # 先创建
        create_resp = client.post('/api/memories/',
            headers=auth_headers,
            json={'category': 'profile', 'key': 'temp', 'value': '临时'}
        )
        memory_id = create_resp.json['data']['id']

        # 删除
        delete_resp = client.delete(f'/api/memories/{memory_id}', headers=auth_headers)

        assert delete_resp.status_code == 200

        # 验证已删除
        get_resp = client.get('/api/memories/', headers=auth_headers)
        assert len(get_resp.json['data']['memories']) == 0

    def test_delete_memory_not_found(self, client, auth_headers):
        """测试删除不存在的记忆"""
        response = client.delete('/api/memories/non-existent-id', headers=auth_headers)

        assert response.status_code == 404

    def test_preview_injection_empty(self, client, auth_headers):
        """测试预览注入（空记忆）"""
        response = client.get('/api/memories/preview', headers=auth_headers)

        assert response.status_code == 200
        data = response.json['data']
        assert data['injection'] == ''
        assert data['char_count'] == 0

    def test_preview_injection_with_data(self, client, auth_headers):
        """测试预览注入（有数据）"""
        # 创建记忆
        client.post('/api/memories/', headers=auth_headers,
            json={'category': 'profile', 'key': 'nickname', 'value': '小兔', 'importance': 1.0})
        client.post('/api/memories/', headers=auth_headers,
            json={'category': 'trigger', 'key': 'danger', 'value': '深夜孤独', 'importance': 1.0})

        # 预览注入
        response = client.get('/api/memories/preview', headers=auth_headers)

        assert response.status_code == 200
        data = response.json['data']
        assert '小兔' in data['injection']
        assert '深夜孤独' in data['injection']
        assert data['char_count'] > 0


@pytest.mark.integration
class TestEmotionAPI:
    """情绪 API 测试"""

    def test_get_emotion_initial(self, client, auth_headers):
        """测试获取初始情绪状态"""
        response = client.get('/api/emotions/', headers=auth_headers)

        assert response.status_code == 200
        data = response.json['data']
        assert data['emotion'] == 'calm'
        assert data['intensity'] == 0.0
        assert 'modifier' in data
        assert 'available_emotions' in data

    def test_set_emotion_success(self, client, auth_headers):
        """测试手动设置情绪"""
        response = client.post('/api/emotions/set',
            headers=auth_headers,
            json={
                'emotion': 'happy',
                'intensity': 0.8,
                'trigger': '手动测试'
            }
        )

        assert response.status_code == 200
        data = response.json['data']
        assert data['emotion'] == 'happy'
        assert data['intensity'] == 0.8
        assert data['last_trigger'] == '手动测试'

    def test_set_emotion_invalid(self, client, auth_headers):
        """测试设置非法情绪"""
        response = client.post('/api/emotions/set',
            headers=auth_headers,
            json={'emotion': 'invalid_emotion'}
        )

        assert response.status_code == 400
        # TODO: 改成更严谨的断言，检查具体错误码和内容
        # assert response.json['error']['code'] == 'INVALID_REQUEST'
        # assert '非法的情绪类型' in response.json['error']['message']
        assert 'message' in response.json.get('error', {})

    def test_set_emotion_missing_field(self, client, auth_headers):
        """测试设置情绪（缺少必填字段）"""
        response = client.post('/api/emotions/set',
            headers=auth_headers,
            json={'intensity': 0.8}  # 缺少 emotion
        )

        assert response.status_code == 400
        # TODO: 改成更严谨的断言
        # assert '缺少 emotion 字段' in response.json['error']['message']
        assert 'message' in response.json.get('error', {})

    def test_emotion_unauthorized(self, client):
        """测试未登录访问情绪 API"""
        response = client.get('/api/emotions/')
        assert response.status_code == 401
