"""
应用工厂 - create_app()
用于 init_db.py、app.py、测试等多入口共享同一套工厂函数
"""
from flask import Flask
from flask_login import LoginManager
from config import config
from models.models import db, User
import os


def create_app(config_name: str = 'default') -> Flask:
    app = Flask(__name__, template_folder='templates', static_folder='static')
    app.config.from_object(config[config_name])

    # 确保 instance 目录存在（SQLite 数据库文件放这里）
    os.makedirs(os.path.join(app.root_path, 'instance'), exist_ok=True)

    db.init_app(app)

    # Flask-Login 配置
    login_manager = LoginManager(app)
    login_manager.login_view = 'main.login'
    login_manager.login_message = '请先登录'
    login_manager.login_message_category = 'warning'

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # 注册蓝图
    from routes import main_bp, api_bp
    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp, url_prefix='/api')

    return app
