"""
测试记忆注入效果

运行方式：
    cd backend
    .venv/Scripts/python.exe scripts/test_memory_injection.py
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app, db
from app.models.user import User
from app.services.memory_service import MemoryService


def test_injection():
    """测试记忆注入"""
    app = create_app()
    with app.app_context():
        # 找到你的用户
        user = User.find_by_username('six_feet_under_pc')
        if not user:
            print("[ERROR] User not found")
            return

        print(f"[INFO] Testing memory injection for user: {user.username}\n")

        # 创建几条测试记忆
        print("[1] Creating test memories...")

        MemoryService.create(
            user_id=user.id,
            category='profile',
            key='nickname',
            value='小兔',
            importance=1.0,
        )

        MemoryService.create(
            user_id=user.id,
            category='trigger',
            key='late_night_loneliness',
            value='深夜 + 孤独 + 想找人聊天 = 高危时刻（容易情绪低落）',
            importance=1.0,
        )

        MemoryService.create(
            user_id=user.id,
            category='goal',
            key='career',
            value='想去大厂做算法工程师，年薪百万',
            importance=0.9,
        )

        MemoryService.create(
            user_id=user.id,
            category='preference',
            key='hobbies',
            value='喜欢拼豆、陆地冲浪、滑雪',
            importance=0.5,
        )

        MemoryService.create(
            user_id=user.id,
            category='value',
            key='independence',
            value='重视独立和自我成长',
            importance=0.8,
        )

        print("[OK] 5 test memories created\n")

        # 测试注入
        print("[2] Building injection (max 1500 chars)...\n")
        injection = MemoryService.build_injection(user.id, max_chars=1500)

        print("=" * 60)
        print("INJECTION OUTPUT:")
        print("=" * 60)
        print(injection)
        print("=" * 60)
        print(f"\nTotal chars: {len(injection)}")

        # 测试短预算
        print("\n[3] Testing with short budget (max 200 chars)...\n")
        short = MemoryService.build_injection(user.id, max_chars=200)
        print("=" * 60)
        print("SHORT BUDGET OUTPUT:")
        print("=" * 60)
        print(short)
        print("=" * 60)
        print(f"\nTotal chars: {len(short)}")
        print("[INFO] Notice: only high-importance items survived")


if __name__ == '__main__':
    test_injection()
