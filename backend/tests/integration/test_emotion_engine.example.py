"""
情绪引擎测试示例

实际测试文件 test_emotion_engine.py 包含完整测试，但因包含敏感数据已在 .gitignore。
本文件展示测试结构供参考。
"""
import pytest
from app.services.emotion_engine import EmotionEngine
from app.models.emotion_state import EmotionState, Emotion


@pytest.mark.integration
class TestEmotionDetection:
    """情绪检测测试"""

    def test_detect_emotion_keywords(self):
        """测试关键词触发情绪"""
        # 实际测试中应使用 emotion_rules.yaml 中配置的关键词
        emotion, intensity, trigger = EmotionEngine.detect_emotion("测试消息")

        # 验证返回格式
        assert emotion is None or isinstance(emotion, str)
        assert isinstance(intensity, (int, float))
        assert trigger is None or isinstance(trigger, str)

    def test_detect_no_emotion(self):
        """测试没有情绪触发的情况"""
        emotion, intensity, trigger = EmotionEngine.detect_emotion("今天天气不错")
        assert emotion is None
        assert intensity == 0.0
        assert trigger is None


    # 完整测试包括：
    # - 情绪更新测试 (TestEmotionUpdate)
    # - 情绪衰减测试 (TestEmotionDecay)
    # - 情绪修饰符测试 (TestEmotionModifier)
    # - 模型测试 (TestEmotionStateModel)
    # 详见实际 test_emotion_engine.py
