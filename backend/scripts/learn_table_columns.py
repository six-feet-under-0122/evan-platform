"""
理解 __table__ 和字典生成式

运行：
    cd backend
    .venv/Scripts/python.exe scripts/learn_table_columns.py
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from app.models.emotion_state import EmotionState


def learn():
    app = create_app()
    with app.app_context():

        print("=" * 60)
        print("1. __tablename__ vs __table__")
        print("=" * 60)
        print(f"__tablename__ (你写的字符串): {EmotionState.__tablename__!r}")
        print(f"__table__ (SQLAlchemy 生成的对象): {EmotionState.__table__}")
        print()

        print("=" * 60)
        print("2. 遍历所有列")
        print("=" * 60)
        for c in EmotionState.__table__.columns:
            print(f"  列名: {c.name}, 类型: {c.type}")
        print()

        print("=" * 60)
        print("3. 字典生成式（快捷 to_dict）")
        print("=" * 60)
        # 创建一个假的 EmotionState 对象
        state = EmotionState(
            user_id='test-user-123',
            emotion='happy',
            intensity=0.7,
            last_trigger='测试触发'
        )

        # 用字典生成式
        auto_dict = {c.name: getattr(state, c.name) for c in EmotionState.__table__.columns}
        print("自动生成的字典:")
        for k, v in auto_dict.items():
            print(f"  {k}: {v}")
        print()

        print("=" * 60)
        print("4. 对比：手写 vs 生成式")
        print("=" * 60)

        # 手写版本（安全但啰嗦）
        manual_dict = {
            'emotion': state.emotion,
            'intensity': state.intensity,
            'last_trigger': state.last_trigger,
        }

        print("手写版本（只返回你想要的字段）:")
        print(f"  {manual_dict}")
        print()

        print("生成式版本（返回所有字段，包括 None 的）:")
        print(f"  {auto_dict}")
        print()

        print("=" * 60)
        print("结论：生成式快，但手写更安全可控")
        print("=" * 60)


if __name__ == '__main__':
    learn()
