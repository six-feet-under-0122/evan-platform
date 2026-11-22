"""
语义记忆（SemanticMemory）—— 记忆金字塔第三层，RAG 用。

和核心记忆的分工：
- CoreMemory：结构化 key-value，永远注入 prompt，人可编辑，容量小
- SemanticMemory：自由文本 + 向量，按需检索，机器写入为主，容量大

同一事实可以两边都有（例如“对香菜过敏”既是 preference，也可能出现在某次对话总结里）。

向量检索（现代默认）：
- 列类型：vector(1536)，与 text-embedding-3-small / Config.EMBEDDING_DIM 一致
- 索引：HNSW + vector_cosine_ops（cosine；OpenAI 系 embedding 的常规选择）
- 扩展：库里需要 CREATE EXTENSION vector（迁移里做）

注意：测试若走 sqlite:///:memory:，vector 类型和 HNSW 都不可用。
RAG 相关测试以后要连 docker postgres，或把这一层测隔离出来。
"""

import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import Index, text

from app.extensions import db


# DDL 必须是字面量。改维度 = 改列 + 全量重算。必须与 Config.EMBEDDING_DIM 保持一致。
EMBEDDING_DIM = 1536


class SemanticMemoryType:
    """记忆来源/形态。ingest 时写入，检索时可过滤。"""

    CONVERSATION = 'conversation'      # 一段对话聚合后的记忆
    DAILY_SUMMARY = 'daily_summary'    # 日级摘要
    PREFERENCE_NOTE = 'preference_note'
    FACT = 'fact'
    OTHER = 'other'

    ALL = (CONVERSATION, DAILY_SUMMARY, PREFERENCE_NOTE, FACT, OTHER)


class SemanticMemory(db.Model):
    """语义记忆表：content + embedding + 可过滤元数据。"""

    __tablename__ = 'semantic_memories'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    user_id = db.Column(
        db.String(36),
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )

    # 已聚合/总结过的完整记忆，不是原始单条消息碎片
    content = db.Column(db.Text, nullable=False)

    # 1536 维向量。Python list[float] ↔ DB vector，由 pgvector 包转换
    embedding = db.Column(Vector(EMBEDDING_DIM), nullable=False)

    memory_type = db.Column(
        db.String(50),
        nullable=False,
        default=SemanticMemoryType.CONVERSATION,
        index=True,
    )
    emotion = db.Column(db.String(20), nullable=True)
    importance = db.Column(db.Float, nullable=False, default=0.5)

    # 记忆“关于”的时间（不是写入时间）。回答“上周发生了什么”靠它
    occurred_at = db.Column(db.DateTime, nullable=False, index=True)

    # 溯源：session 删了记忆仍可留；消息 id 只作线索，不做强外键
    session_id = db.Column(
        db.String(36),
        db.ForeignKey('sessions.id', ondelete='SET NULL'),
        nullable=True,
        index=True,
    )
    source_message_ids = db.Column(db.JSON, nullable=True)  # ["msg-id-1", ...]

    # 写入时用的 embedding 模型名。换模型时靠它找出旧向量、决定重算范围
    embedding_model = db.Column(db.String(100), nullable=False)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship('User', backref='semantic_memories')

    __table_args__ = (
        # 非向量查询：某用户某一段时间的记忆
        Index('ix_semantic_memories_user_occurred', 'user_id', 'occurred_at'),
        # 向量 ANN：HNSW + cosine。postgresql_ops / using 是 Postgres 专用；sqlite 会忽略
        Index(
            'ix_semantic_memories_embedding_hnsw',
            'embedding',
            postgresql_using='hnsw',
            postgresql_with={'m': 16, 'ef_construction': 64},
            postgresql_ops={'embedding': 'vector_cosine_ops'},
        ),
    )

    def to_dict(self, include_embedding: bool = False) -> dict:
        data = {
            'id': self.id,
            'user_id': self.user_id,
            'content': self.content,
            'memory_type': self.memory_type,
            'emotion': self.emotion,
            'importance': self.importance,
            'occurred_at': self.occurred_at.isoformat() if self.occurred_at else None,
            'session_id': self.session_id,
            'source_message_ids': self.source_message_ids,
            'embedding_model': self.embedding_model,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
        if include_embedding:
            # 向量很长，默认不回传；调试时再要



            data['embedding'] = list(self.embedding) if self.embedding is not None else None
        return data

    @classmethod
    def find_by_id(cls, memory_id: str) -> 'SemanticMemory | None':
        return cls.query.get(memory_id)

    @classmethod
    def find_by_user(cls, user_id: str):
        return (
            cls.query.filter_by(user_id=user_id)
            .order_by(cls.occurred_at.desc())
        )
    
    @classmethod
    def get_processed_message_ids(cls, user_id: str) -> set:
        """
        收集该用户所有语义记忆的 source_message_ids,返回扁平化的 id 集合。
        用于判断哪些消息已被 ingest 过。
        """
        rows = cls.query.filter_by(user_id=user_id).all()
        ids = set()
        for row in rows:
            if row.source_message_ids:
                ids.update(row.source_message_ids)
        return ids
    
    @classmethod
    def search_similar(
        cls,
        user_id: str,
        query_embedding: list[float],
        top_k: int = 5,
        max_distance: float | None = None,
    ):
        """
        余弦距离检索（<=> 越小越相似）。
        必须带 user_id：多租户下先限定用户，再做 ANN，避免捞到别人的记忆。
        max_distance：可选阈值，过滤“其实不太像”的结果（具体数值第④步再调）。
        """
        distance = cls.embedding.cosine_distance(query_embedding)
        q = cls.query.filter(cls.user_id == user_id).order_by(distance)

        if max_distance is not None:
            q = q.filter(distance < max_distance)

        return q.limit(top_k)

    def __repr__(self):
        preview = (self.content[:20] + '…') if self.content and len(self.content) > 20 else self.content
        return f'<SemanticMemory {self.memory_type}:{preview}>'
