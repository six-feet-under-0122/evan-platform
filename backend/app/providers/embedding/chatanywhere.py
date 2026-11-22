import requests
from flask import current_app
from app.providers.embedding.base import BaseEmbeddingProvider
from app.common.errors import AppError, ErrorCode


class ChatAnywhereEmbeddingProvider(BaseEmbeddingProvider):
    """
    用 ChatAnywhere 的 /v1/embeddings 接口算向量。
    复用聊天那套的 API key，只是换了端点和返回解析。
    """

    def embed(self, texts: list[str], model: str = None) -> list[list[float]]:
        # texts 为空直接返回空，省一次没必要的网络请求
        if not texts:
            return []

        api_key = current_app.config['CHATANYWHERE_API_KEY']
        api_url = current_app.config['EMBEDDING_API_URL']
        model = model or current_app.config['EMBEDDING_MODEL']

        try:
            resp = requests.post(
                api_url,
                headers={
                    'Authorization': f'Bearer {api_key}',
                    'Content-Type': 'application/json',
                },
                json={
                    'model': model,
                    'input': texts,          # ← 一次传一批，API 原生支持
                },
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json()['data']

            # ⚠️ 关键：API 不保证返回顺序和输入一致，必须按 index 排序后再取
            data.sort(key=lambda item: item['index'])
            return [item['embedding'] for item in data]

        except requests.Timeout:
            raise AppError(ErrorCode.EMBEDDING_TIMEOUT, 'Embedding request timed out', 504)
        except requests.RequestException as e:
            raise AppError(ErrorCode.EMBEDDING_REQUEST_FAILED, f'Embedding request failed: {e}', 502)