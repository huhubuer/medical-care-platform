"""
Pytest 全局配置 - 提供内存数据库的 Flask app fixture
====================================================
"""
import os
import sys

import pytest

# 将项目根目录加入 sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app_factory import create_app
from models.models import db, User, Elderly, HealthRecord, HealthWarning
from config import config


@pytest.fixture(scope='session')
def app():
    """会话级 Flask app - 使用内存数据库"""
    app = create_app('testing')
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    """测试客户端"""
    return app.test_client()


@pytest.fixture
def runner(app):
    """CLI runner"""
    return app.test_cli_runner()


@pytest.fixture
def init_user(app):
    """创建测试用户"""
    with app.app_context():
        user = User(username='testadmin', role='admin', is_active=True)
        user.set_password('test123')
        db.session.add(user)
        db.session.commit()
        yield user
        db.session.delete(user)
        db.session.commit()


@pytest.fixture
def auth_client(client, init_user):
    """已登录的测试客户端"""
    client.post('/login', data={
        'username': 'testadmin',
        'password': 'test123',
    }, follow_redirects=False)
    return client
