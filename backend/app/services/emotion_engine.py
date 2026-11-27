"""
情绪引擎（EmotionEngine）

Evan 的情绪不是每条消息重算，而是像真人一样有"惯性"：
- 触发：某些关键词/模式触发情绪变化
- 衰减：情绪会随时间慢慢回到平静
- 注入：当前情绪影响 Evan 说话的语气

设计哲学：情绪让 Evan 有"连贯的状态"，而不是每次对话都从零开始。
"""

from datetime import datetime, timedelta
from flask import current_app
import json
from app.extensions import db
from app.models.emotion_state import EmotionState, Emotion
from app.utils.config_loader import ConfigLoader
from app.providers.llm.chatanywhere import ChatAnywhereProvider

_provider = ChatAnywhereProvider()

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
    def detect_emotion_llm(user_id: str, user_message: str) -> tuple:
        """
        用 LLM 检测用户情绪和 Evan 反应情绪。

        Args:
            user_id: 用户 ID
            user_message: 用户刚说的话

        Returns:
            (user_emotions, evan_reactions)
            user_emotions: [{"label": str, "intensity": float}, ...]
            evan_reactions: [{"emotion": str, "intensity": float, "reason": str}, ...]
            失败时返回 (None, None)
        """
        try:
            # 1. 拿最近 5 条消息作为上下文
            from app.models.message import Message
            recent = Message.query.filter_by(user_id=user_id).order_by(
                Message.created_at.desc()
            ).limit(5).all()
            recent = list(reversed(recent))

            # 2. 构建 Evan 情绪定义（从 YAML 读取，排除 longing）
            evan_emotions_desc = []
            for emo in Emotion.ALL:
                if emo == Emotion.LONGING:  # longing 是系统触发的，不让 LLM 判断
                    continue
                config = ConfigLoader.get_emotion_config(emo)
                if config:
                    name = config.get('name', emo)
                    modifier = config.get('modifier', '')
                    evan_emotions_desc.append(f"- {emo} ({name}): {modifier}")

            # 3. 构建 system prompt
            system_prompt = f"""你是情绪分析助手。分析用户的情绪状态，以及虚拟伴侣 Evan 应该产生的反应情绪。

用户情绪：标签开放，可以是任何情绪词（如"自豪""焦虑""期待""失落"），可以多个，每个附带强度 0-10。

Evan 的反应情绪：只能从以下 7 种中选（可以多个）：
{chr(10).join(evan_emotions_desc)}

输出 JSON 格式（严格遵守，不要有任何额外文字）：
{{
  "user_emotions": [{{"label": "情绪名", "intensity": 7}}],
  "evan_reactions": [{{"emotion": "happy", "intensity": 8, "reason": "她拿了铜牌"}}]
}}

如果新信息否定了之前的情绪（比如用户说她不难过、不生气、没事），evan_reactions 里对应情绪给低强度（1-2），不要省略它。
如果检测不到明显情绪，user_emotions 和 evan_reactions 都返回空数组。
Evan 的 emotion 字段必须是上述 7 种之一的英文 ID（如 happy、worried），不要写中文。"""

            # 4. 构建消息列表（上下文 + 当前消息）
            messages = [{"role": "system", "content": system_prompt}]

            if recent:
                messages.append({"role": "user", "content": "最近的对话上下文："})
                for msg in recent:
                    role_name = "用户" if msg.role == "user" else "Evan"
                    content = msg.content_text or ""
                    if content:
                        messages.append({"role": "user", "content": f"{role_name}: {content}"})

            messages.append({"role": "user", "content": f"用户刚说: {user_message}\n\n请分析情绪并输出 JSON。"})

            # 5. 调用 LLM
            emotion_model = current_app.config.get('EMOTION_MODEL', 'gpt-4o-mini')
            response_text = _provider.chat(messages, emotion_model)

            # 6. 解析 JSON
            # 移除可能的 markdown 代码块标记
            response_text = response_text.strip()
            if response_text.startswith('```'):
                # 去掉 ```json 或 ``` 开头
                response_text = response_text.split('\n', 1)[1] if '\n' in response_text else response_text
            if response_text.endswith('```'):
                response_text = response_text.rsplit('\n', 1)[0] if '\n' in response_text else response_text

            result = json.loads(response_text.strip())

            user_emotions = result.get('user_emotions', [])
            evan_reactions = result.get('evan_reactions', [])

            # 7. 校验和转换
            # 校验 Evan 情绪都在允许列表里，强度转成 0-1
            valid_evan = []
            for r in evan_reactions:
                if r.get('emotion') in Emotion.ALL and r.get('emotion') != Emotion.LONGING:
                    valid_evan.append({
                        'emotion': r['emotion'],
                        'intensity': min(1.0, max(0.0, r.get('intensity', 5) / 10.0)),  # 0-10 转 0-1
                        'reason': r.get('reason', 'LLM 检测')
                    })

            # 用户情绪强度也转成 0-1
            for e in user_emotions:
                e['intensity'] = min(1.0, max(0.0, e.get('intensity', 5) / 10.0))

            return user_emotions, valid_evan

        except Exception as e:
            current_app.logger.warning(f'LLM emotion detection failed: {e}')
            return None, None


    @staticmethod
    def _merge_emotions(old_emotions: list, new_emotions: list) -> list:
        """
        合并旧情绪和新检测的情绪。

        规则：
        - 同名情绪 → 取 max(老强度, 新强度)
        - 新名情绪 → 加进列表
        - 旧有情绪没新检测 → 保留

        Args:
            old_emotions: 旧列表 [{emotion, intensity, reason}, ...]
            new_emotions: 新检测 [{emotion, intensity, reason}, ...]

        Returns:
            合并后的列表
        """
        if not old_emotions:
            return new_emotions or []

        if not new_emotions:
            return old_emotions

        # 构建旧情绪字典：emotion_name -> entry
        old_map = {e['emotion']: e for e in old_emotions}

        # 构建新情绪字典：emotion_name -> entry
        new_map = {e['emotion']: e for e in new_emotions}

        # 遍历新情绪
        for emotion_name, new_entry in new_map.items():
            if emotion_name in old_map:
                old_intensity = old_map[emotion_name]['intensity']
                new_intensity = new_entry['intensity']
                # 新强度更高（情绪加强），或明显更低（主动否定，差值>=0.2）→ 取新值
                # 否则保留旧值（情绪惯性，小幅波动不影响）
                if new_intensity >= old_intensity or (old_intensity - new_intensity) >= 0.2:
                    old_map[emotion_name] = new_entry
            else:
                old_map[emotion_name] = new_entry

        return list(old_map.values())

    @staticmethod
    def update_emotion(user_id: str, user_message: str):
        """
        根据用户消息更新 Evan 的情绪状态。

        流程：
        1. 先衰减现有情绪（按距上次触发的时间）
        2. LLM 检测新情绪，合并叠加
        3. 如果 LLM 失败，降级到关键词检测
        4. 有新触发 → 更新 last_emotion_trigger_at

        关键：每条消息都先衰减，再叠加新情绪。
        """
        state = EmotionState.get_or_create(user_id)
        now = datetime.utcnow()

        state.last_interaction_at = now

        # 1. 先衰减（无论这条消息是否触发情绪）
        EmotionEngine._decay(state, now)

        # 2. 尝试 LLM 检测
        user_emotions, evan_reactions = EmotionEngine.detect_emotion_llm(user_id, user_message)

        if evan_reactions is not None and len(evan_reactions) > 0:
            # LLM 检测到 Evan 情绪 → 合并
            state.emotions = EmotionEngine._merge_emotions(state.emotions or [], evan_reactions)

            # 兼容旧字段
            strongest = max(state.emotions, key=lambda x: x['intensity'])
            state.emotion = strongest['emotion']
            state.intensity = strongest['intensity']
            state.last_trigger = f"LLM: {strongest['reason']}"

            # 有新情绪触发 → 重置触发时间（下次衰减从现在开始算）
            state.last_emotion_trigger_at = now

        else:
            # 3. LLM 没检测到，降级到关键词
            detected_emotion, intensity, trigger = EmotionEngine.detect_emotion(user_message)

            if detected_emotion:
                new_emotion_entry = [{
                    'emotion': detected_emotion,
                    'intensity': intensity,
                    'reason': trigger
                }]
                state.emotions = EmotionEngine._merge_emotions(state.emotions or [], new_emotion_entry)

                strongest = max(state.emotions, key=lambda x: x['intensity'])
                state.emotion = strongest['emotion']
                state.intensity = strongest['intensity']
                state.last_trigger = strongest['reason']
                user_emotions = None

                state.last_emotion_trigger_at = now
            else:
                # 什么都没触发，纯衰减（已在第 1 步处理过了）
                user_emotions = None

        db.session.commit()

        # 【调试日志】情绪检测结果
        # current_app.logger.info(f'【情绪检测】user_id={user_id}, Evan情绪={state.emotions}, 用户情绪={user_emotions}')

        return user_emotions

    @staticmethod
    def _decay(state: EmotionState, now: datetime):
        """
        情绪衰减：没有新触发时，情绪慢慢回到平静。

        支持多情绪独立衰减：
        - 每个情绪按自己的 decay_rate 衰减
        - 衰减到 0.1 以下的情绪会被移除
        - 列表空了自动加一个 calm
        """
        # 1. 兼容旧数据：如果 emotions 为空，从旧字段转换
        if not state.emotions:
            if state.emotion == Emotion.CALM:
                return  # 已经平静了，不用衰减
            # 从旧字段构建初始多情绪列表
            state.emotions = [{
                'emotion': state.emotion,
                'intensity': state.intensity,
                'reason': state.last_trigger or '情绪衰减'
            }]

        # 2. 计算距离上次更新过了多久（秒）
        time_passed = (now - state.last_emotion_trigger_at).total_seconds() if state.last_emotion_trigger_at else 0
        minutes_passed = time_passed / 60.0

        # 3. 遍历每个情绪，独立衰减（构造新 dict，不就地修改，确保 SQLAlchemy 检测到变化）
        surviving_emotions = []
        for emo_entry in state.emotions:
            emotion_name = emo_entry['emotion']
            intensity = emo_entry['intensity']

            # calm 不衰减
            if emotion_name == Emotion.CALM:
                surviving_emotions.append(dict(emo_entry))
                continue

            # 从配置加载衰减速度
            emotion_config = ConfigLoader.get_emotion_config(emotion_name)
            decay_per_minute = emotion_config.get('decay_rate', 0.015) if emotion_config else 0.015

            # 衰减上限保护：单次最多衰减 0.5
            decay_amount = min(0.5, decay_per_minute * minutes_passed)
            new_intensity = max(0.0, intensity - decay_amount)

            # 强度太低 → 移除
            if new_intensity >= 0.1:
                surviving_emotions.append({**emo_entry, 'intensity': new_intensity})

        # 4. 如果所有情绪都衰减完了，加一个 calm
        if not surviving_emotions:
            surviving_emotions = [{
                'emotion': Emotion.CALM,
                'intensity': 0.0,
                'reason': '情绪自然衰减'
            }]

        # 赋新列表（不是就地修改），SQLAlchemy 才能检测到 JSON 列变化
        state.emotions = surviving_emotions

        # 5. 兼容旧字段：取最强的情绪
        strongest = max(surviving_emotions, key=lambda x: x['intensity'])
        state.emotion = strongest['emotion']
        state.intensity = strongest['intensity']
        state.last_trigger = strongest['reason']

    @staticmethod
    def get_emotion_modifier(user_id: str) -> str:
        """
        获取当前情绪的"prompt 修饰符"，注入到 system prompt。

        支持多情绪：组合所有强度 > 0.3 的情绪修饰语。

        Returns:
            情绪修饰语（空字符串 = 平静，不用特别强调）
        """
        state = EmotionState.get_or_create(user_id)

        # 兼容旧数据：如果 emotions 为空，从旧字段读取
        emotions_list = state.emotions or []
        if not emotions_list and state.emotion and state.emotion != Emotion.CALM:
            emotions_list = [{
                'emotion': state.emotion,
                'intensity': state.intensity,
                'reason': state.last_trigger or ''
            }]

        # 过滤出强度 > 0.3 的情绪（太弱的不影响语气）
        significant_emotions = [e for e in emotions_list if e.get('intensity', 0) > 0.3 and e.get('emotion') != Emotion.CALM]

        if not significant_emotions:
            return ''

        # 组合所有情绪的修饰语
        modifiers = []
        for emo_entry in significant_emotions:
            emotion_name = emo_entry['emotion']
            intensity = emo_entry['intensity']

            # 从配置加载修饰语
            emotion_config = ConfigLoader.get_emotion_config(emotion_name)
            if not emotion_config:
                continue

            modifier = emotion_config.get('modifier', '')
            if not modifier:
                continue

            # 强度很高时加强语气
            if intensity > 0.7:
                modifier = modifier.replace('有点', '很').replace('一点', '明显')

            modifiers.append(modifier)

        # 拼接所有修饰语
        return ' '.join(modifiers)


    