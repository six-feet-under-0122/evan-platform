
"""
Embedding 连通性验证脚本

确认三件事：
1. ChatAnywhere key 能调通 /v1/embeddings
2. 返回的向量维度 = EMBEDDING_DIM（1536）
3. 意思相近的句子，向量确实离得更近
"""

import math
import os
import sys

# 把 backend/ 加进模块搜索路径。按脚本文件自己的位置推算，在哪个目录运行都行
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND_DIR)

from app import create_app
from app.providers.embedding.chatanywhere import ChatAnywhereEmbeddingProvider

def cosine(a, b):
    """余弦相似度：越接近 1 方向越一致（意思越近），接近 0 表示无关"""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    return dot / (norm_a * norm_b)


app = create_app()

with app.app_context():
    texts = ['我对香菜过敏', '我不能吃芫荽', '今天股票涨了']
    vectors = ChatAnywhereEmbeddingProvider().embed(texts)

    expected_dim = app.config['EMBEDDING_DIM']
    print(f'返回向量数: {len(vectors)}（期望 {len(texts)}）')
    print(f'向量维度:   {len(vectors[0])}（期望 {expected_dim}）')
    print(f'前5个数字:  {vectors[0][:5]}')
    print()
    print(f'香菜过敏 vs 不能吃芫荽: {cosine(vectors[0], vectors[1]):.4f}')
    print(f'香菜过敏 vs 股票涨了:   {cosine(vectors[0], vectors[2]):.4f}')