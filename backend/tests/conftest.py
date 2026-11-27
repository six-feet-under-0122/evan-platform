"""
所有测试共享的 fixtures

Fixtures 是 pytest 的核心功能，用于准备测试环境。
pytest 会自动识别这个文件，所有测试都可以使用这里定义的 fixtures。
"""
import pytest
from app import create_app, db
from app.models.user import User
from app.models.persona import Persona


def _assert_in_memory_sqlite():
    """防止测试连到真实库：下面的 db.drop_all() 会清空它"""
    from app.extensions import db as _db
    url = _db.engine.url
    if url.get_backend_name() != 'sqlite' or url.database not in (None, '', ':memory:'):
        pytest.exit(
            f'拒绝运行测试：当前连接的不是内存 sqlite，而是 {url.render_as_string(hide_password=True)}',
            returncode=2,
        )


@pytest.fixture(scope='function')
def app():
    """
    创建测试应用（每个测试函数都是全新的）

    scope='function': 每个测试函数都重新创建（默认，最安全）
    scope='module': 每个测试文件只创建一次（更快，但可能有副作用）
    scope='session': 整个测试会话只创建一次（最快，但最不安全）
    """
    from app.extensions import db as _db

    app = create_app('testing')
    app.config.update({
        'TESTING': True,
        'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:',  # 内存数据库（不写磁盘）
        'WTF_CSRF_ENABLED': False,  # 关闭 CSRF（测试时不需要）
        'SECRET_KEY': 'test-secret-key',
        'JWT_SECRET_KEY': 'test-jwt-secret',
    })

    with app.app_context():
        _assert_in_memory_sqlite()
        _db.create_all()  # 创建所有表
        yield app        # 把 app 传给测试函数
        _db.session.remove()
        _db.drop_all()    # 清理


@pytest.fixture
def db(app):
    """
    数据库会话 fixture

    用法：
        def test_something(db, test_user):
            # db 自动设置为应用上下文内的数据库实例
            pass
    """
    from app.extensions import db as _db
    return _db


@pytest.fixture
def client(app):
    """
    测试 HTTP 客户端

    用法：
        response = client.get('/api/memories/', headers=auth_header)
    """
    return app.test_client()


@pytest.fixture
def test_user(app):
    """
    创建测试用户

    每次测试都会创建一个全新的用户，测试结束后自动清理
    """
    from app.extensions import db as _db

    with app.app_context():
        user = User(
            username='test_user',
            email='test@example.com',
            display_name='测试用户'
        )
        user.set_password('password123')
        _db.session.add(user)
        _db.session.commit()

        # 创建默认人格
        persona = Persona(
            user_id=user.id,
            name='evan',
            content='你是 Evan，一个智能助理。',
            is_active=True
        )
        _db.session.add(persona)
        _db.session.commit()

        # 刷新对象，避免 DetachedInstanceError
        _db.session.refresh(user)
        _db.session.refresh(persona)

        # 提前获取需要的属性（避免懒加载问题）
        user_id = user.id
        username = user.username

        # 返回后会话关闭，但 id 已经加载到内存
        yield user


@pytest.fixture
def auth_header(client, test_user):
    """
    获取认证 token（用于测试需要登录的 API）

    用法：
        response = client.get('/api/memories/', headers=auth_header)
    """
    response = client.post('/api/auth/login', json={
        'username': 'test_user',
        'password': 'password123'
    })

    assert response.status_code == 200, f"登录失败: {response.json}"

    token = response.json['data']['access_token']
    return {'Authorization': f'Bearer {token}'}


@pytest.fixture
def auth_headers(auth_header):
    """别名，向后兼容"""
    return auth_header


@pytest.fixture
def another_user(app):
    """
    创建第二个测试用户（用于测试用户隔离）
    """
    from app.extensions import db as _db

    with app.app_context():
        user = User(
            username='another_user',
            email='another@example.com',
            display_name='另一个用户'
        )
        user.set_password('password456')
        _db.session.add(user)
        _db.session.commit()

        # 刷新对象
        _db.session.refresh(user)
        user_id = user.id

        yield user
