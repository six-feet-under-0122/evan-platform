
from abc import ABC, abstractmethod


class BaseEmbeddingProvider(ABC):
    """
    Embedding provider 抽象基类。

    和 BaseLLMProvider 一个思路：定义"算向量"这个能力的接口，
    具体用谁家的 API（ChatAnywhere / 本地 bge / OpenAI）由子类实现。
    以后换 provider 只要换子类，上层 ingest/检索代码一行不用动。
    """

    @abstractmethod
    def embed(self, texts: list[str], model: str) -> list[list[float]]:
        """
        把一批文本转成向量。

        Args:
            texts: 文本列表，比如 ["我对香菜过敏", "今天很开心"]
            model: embedding 模型名

        Returns:
            向量列表，顺序和输入 texts 一一对应。
            每个向量是一个 float 列表（长度 = EMBEDDING_DIM）。
            例：[[0.01, -0.3, ...], [0.2, 0.1, ...]]
        """
        pass