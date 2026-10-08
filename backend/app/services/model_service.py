from typing import List, Dict
from app.utils.config_loader import ConfigLoader

class ModelService:
    """
    模型管理服务
    Phase 2 会从数据库读取（由 evan-daemon 同步）
    Phase 1 先从配置文件读取
    """


    @classmethod
    def list_available(cls) -> List[Dict]:
        """获取可用模型列表"""
        return ConfigLoader.get_available_models()

    @classmethod
    def get_default(cls) -> str:
        """获取默认模型"""
        return ConfigLoader.get_default_model()

    @classmethod
    def get_model_info(cls, model_id: str) -> Dict:
        """获取模型详情"""
        return ConfigLoader.get_model_info(model_id)

    @classmethod
    def is_valid_model(cls, model_id: str) -> bool:
        """验证模型ID是否有效"""
        return cls.get_model_info(model_id) is not None