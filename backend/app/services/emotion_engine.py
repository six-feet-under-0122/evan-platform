"""
情绪引擎（EmotionEngine）

Evan 的情绪不是每条消息重算，而是像真人一样有"惯性"：
- 触发：某些关键词/模式触发情绪变化
- 衰减：情绪会随时间慢慢回到平静
- 注入：当前情绪影响 Evan 说话的语气

设计哲学：情绪让 Evan 有"连贯的状态"，而不是每次对话都从零开始。
"""

from datetime import datetime, timedelta
from app.extensions import db
from app.models.emotion_state import EmotionState, Emotion
from app.utils.config_loader import ConfigLoader

class EmotionEngine:

    # ============ 触发规则（从配置文件读取）============

    # ❌ 删除：原来的硬编码 _TRIGGERS 字典（23-43 行）
    # ✅ 改用：ConfigLoader.get_all_triggers()

    @staticmethod
    def detect_emotion(user_message: str) -> tuple[str, float, str]:
        """
        从用户消息中检测情绪触发。

        Args:
            user_message: 用户说的话

        Returns:
            (emotion, intensity, trigger_reason)
            如果没有触发任何情绪，返回 (None, 0.0, None)
        """
        message_lower = user_message.lower()

        # ✅ 改动：从配置加载器获取触发规则
        triggers = ConfigLoader.get_all_triggers()

        for emotion, config in triggers.items():
            keywords = config.get('keywords', [])
            for keyword in keywords:
                if keyword in message_lower:
                    # 触发了！从配置读取强度
                    intensity = config.get('intensity', 0.6)  # ← 从 YAML 读取
                    return emotion, intensity, f'关键词触发: {keyword}'

        # 没有触发任何情绪
        return None, 0.0, None


    @staticmethod
    def update_emotion(user_id: str, user_message: str):
        """
        根据用户消息更新 Evan 的情绪状态。

        流程：
        1. 检测触发（从用户消息找关键词）
        2. 如果触发了 → 更新情绪
        3. 如果没触发 → 让现有情绪衰减（慢慢恢复平静）

        Args:
            user_id: 用户 ID
            user_message: 用户刚说的话
        """
        state = EmotionState.get_or_create(user_id)
        now = datetime.utcnow()

        # 更新最后交互时间（用来算"想念"）
        state.last_interaction_at = now

        # 1. 检测是否有新的情绪触发
        detected_emotion, intensity, trigger = EmotionEngine.detect_emotion(user_message)

        if detected_emotion:
            # 触发了新情绪
            state.emotion = detected_emotion
            state.intensity = intensity
            state.last_trigger = trigger
        else:
            # 没触发，让现有情绪衰减
            EmotionEngine._decay(state, now)

        state.updated_at = now
        db.session.commit()

    @staticmethod
    def _decay(state: EmotionState, now: datetime):
        """
        情绪衰减：没有新触发时，情绪慢慢回到平静。

        衰减规律：
        - 强情绪（jealous/protective）衰减慢（更持久）
        - 弱情绪（happy）衰减快
        - 强度降到 0.1 以下 → 自动切回 CALM
        """
        if state.emotion == Emotion.CALM:
            return  # 已经平静了，不用衰减

        # 计算距离上次更新过了多久（秒）
        time_passed = (now - state.updated_at).total_seconds() if state.updated_at else 0

        # ✅ 改动：从配置加载衰减速度
        emotion_config = ConfigLoader.get_emotion_config(state.emotion)
        if not emotion_config:
            # 配置中找不到这个情绪，用默认衰减速度
            decay_per_minute = 0.015
        else:
            decay_per_minute = emotion_config.get('decay_rate', 0.015)  # ← 从 YAML 读取

        # ❌ 删除：原来硬编码的 decay_rates 字典（120-132 行）

        minutes_passed = time_passed / 60.0

        # 衰减上限保护：单次最多衰减 0.5（防止长时间未交互后一次性归零）
        decay_amount = min(0.5, decay_per_minute * minutes_passed)

        # 应用衰减
        state.intensity = max(0.0, state.intensity - decay_amount)

        # 强度太低 → 恢复平静
        if state.intensity < 0.1:
            state.emotion = Emotion.CALM
            state.intensity = 0.0
            state.last_trigger = '情绪自然衰减'

    @staticmethod
    def get_emotion_modifier(user_id: str) -> str:
        """
        获取当前情绪的"prompt 修饰符"，注入到 system prompt。

        Returns:
            情绪修饰语（空字符串 = 平静，不用特别强调）
        """
        state = EmotionState.get_or_create(user_id)

        if state.emotion == Emotion.CALM or state.intensity < 0.1:
            return ''

        # ✅ 改动：从配置加载修饰语
        emotion_config = ConfigLoader.get_emotion_config(state.emotion)
        if not emotion_config:
            return ''  # 配置中找不到这个情绪

        modifier = emotion_config.get('modifier', '')  # ← 从 YAML 读取

        # ❌ 删除：原来硬编码的 modifiers 字典（163-172 行）

        # 强度很高时加强语气
        if state.intensity > 0.7:
            modifier = modifier.replace('有点', '很').replace('一点', '明显')

        return modifier


    