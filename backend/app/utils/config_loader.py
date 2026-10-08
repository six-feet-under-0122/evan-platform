"""
配置加载器

职责：
1. 启动时加载 YAML 配置文件
2. 缓存到内存，避免重复读取
3. 提供便捷的访问接口

为什么需要这个：
- 性能：避免每次请求都读文件
- 错误处理：启动时就发现配置错误，而不是运行时才崩溃
- 代码清晰：业务逻辑和配置加载分离
"""

import yaml
import os
from typing import Dict, Any, List


class ConfigLoader:
    """配置加载器（单例模式，所有实例共享缓存）"""

    _emotion_rules: Dict[str, Any] = None
    _models: Dict[str, Any] = None

    @classmethod
    def _get_config_path(cls, filename: str) -> str:
        """获取配置文件的绝对路径"""
        # 从 app/utils/config_loader.py → backend/config/
        current_dir = os.path.dirname(__file__)  # app/utils/
        backend_dir = os.path.dirname(os.path.dirname(current_dir))  # backend/
        return os.path.join(backend_dir, 'config', filename)

    # ============ 情绪规则 ============

    @classmethod
    def load_emotion_rules(cls) -> Dict[str, Any]:
        """
        加载情绪规则配置

        返回格式：
        {
            'emotions': {'jealous': {...}, 'worried': {...}, ...},
            'passive_emotions': {'loving': {...}, 'longing': {...}, ...}
        }
        """
        if cls._emotion_rules is None:
            config_path = cls._get_config_path('emotion_rules.yaml')
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    cls._emotion_rules = yaml.safe_load(f)
            except FileNotFoundError:
                raise FileNotFoundError(
                    f'情绪规则配置文件不存在: {config_path}\n'
                    f'请确保 config/emotion_rules.yaml 存在'
                )
            except yaml.YAMLError as e:
                raise ValueError(f'情绪规则配置文件格式错误: {e}')

        return cls._emotion_rules

    @classmethod
    def get_emotion_config(cls, emotion: str) -> Dict[str, Any]:
        """
        获取某个情绪的配置

        Args:
            emotion: 情绪名称（如 'jealous', 'worried'）

        Returns:
            配置字典，包含 name, intensity, decay_rate, keywords, modifier
            如果不存在返回 None
        """
        rules = cls.load_emotion_rules()

        # 先查主动情绪（有 keywords 触发的）
        if emotion in rules.get('emotions', {}):
            return rules['emotions'][emotion]

        # 再查被动情绪（系统逻辑触发的）
        if emotion in rules.get('passive_emotions', {}):
            return rules['passive_emotions'][emotion]

        return None

    @classmethod
    def get_all_triggers(cls) -> Dict[str, Dict]:
        """
        获取所有主动触发情绪的配置（有 keywords 的）

        Returns:
            {'jealous': {...}, 'worried': {...}, ...}
        """
        rules = cls.load_emotion_rules()
        return rules.get('emotions', {})

    # ============ 模型列表 ============

    @classmethod
    def load_models(cls) -> Dict[str, Any]:
        """
        加载模型列表配置

        返回格式：
        {
            'models': [{id, name, provider, ...}, ...],
            'default_model': 'gpt-4o-mini'
        }
        """
        if cls._models is None:
            config_path = cls._get_config_path('models.yaml')
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    cls._models = yaml.safe_load(f)
            except FileNotFoundError:
                raise FileNotFoundError(
                    f'模型配置文件不存在: {config_path}\n'
                    f'请确保 config/models.yaml 存在'
                )
            except yaml.YAMLError as e:
                raise ValueError(f'模型配置文件格式错误: {e}')

        return cls._models

    @classmethod
    def get_available_models(cls) -> List[Dict[str, Any]]:
        """获取所有启用的模型列表"""
        config = cls.load_models()
        return [m for m in config.get('models', []) if m.get('enabled', False)]

    @classmethod
    def get_default_model(cls) -> str:
        """获取默认模型 ID"""
        config = cls.load_models()
        return config.get('default_model', 'gpt-4o-mini')

    @classmethod
    def get_model_info(cls, model_id: str) -> Dict[str, Any]:
        """获取指定模型的详细信息"""
        config = cls.load_models()
        for model in config.get('models', []):
            if model['id'] == model_id:
                return model
        return None
