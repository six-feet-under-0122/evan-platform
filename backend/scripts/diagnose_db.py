"""
数据库状态诊断脚本

检查数据库是否正常，表是否存在，用户是否存在
"""

import sys
import os
sys.path.insert(0, '.')

from app import create_app, db
from sqlalchemy import inspect

app = create_app()

print("=" * 60)
print("数据库诊断")
print("=" * 60)

with app.app_context():
    # 1. 检查数据库文件
    db_uri = app.config['SQLALCHEMY_DATABASE_URI']
    print(f"\n[1] 数据库位置:")
    print(f"    {db_uri}")

    if 'sqlite:///' in db_uri:
        db_path = db_uri.replace('sqlite:///', '')
        if os.path.exists(db_path):
            size = os.path.getsize(db_path)
            print(f"    ✅ 文件存在 ({size} bytes)")
        else:
            print(f"    ❌ 文件不存在")

    # 2. 检查表
    print(f"\n[2] 数据库表检查:")
    inspector = inspect(db.engine)
    tables = inspector.get_table_names()

    expected_tables = [
        'users', 'sessions', 'messages', 'files',
        'core_memories', 'emotion_states', 'personas',
        'alembic_version'
    ]

    for table in expected_tables:
        if table in tables:
            print(f"    ✅ {table}")
        else:
            print(f"    ❌ {table} - 缺失")

    print(f"\n    共找到 {len(tables)} 个表")

    # 3. 检查用户
    print(f"\n[3] 用户检查:")
    if 'users' in tables:
        from app.models.user import User
        users = User.query.all()
        if users:
            print(f"    找到 {len(users)} 个用户:")
            for user in users:
                print(f"      - {user.username} (ID: {user.id})")
        else:
            print(f"    ⚠️  users 表存在，但是空的")
    else:
        print(f"    ❌ users 表不存在，无法检查用户")

    # 4. 给出建议
    print(f"\n[4] 修复建议:")

    if len(tables) == 0:
        print("    ❌ 数据库完全是空的")
        print("    请运行: flask db upgrade")
        print("    或者: flask shell 然后执行 db.create_all()")
    elif 'users' not in tables:
        print("    ❌ 缺少核心表")
        print("    请运行: flask db upgrade")
    elif 'core_memories' not in tables or 'emotion_states' not in tables:
        print("    ⚠️  缺少 Phase 1 新增的表")
        print("    请运行: flask db upgrade")
    else:
        from app.models.user import User
        users = User.query.all()
        if not users:
            print("    ⚠️  没有用户")
            print("    请运行: python scripts/init_user.py")
        else:
            print("    ✅ 数据库状态正常！")
            print("    可以运行: python scripts/setup_phase1_demo.py")

print("\n" + "=" * 60)
