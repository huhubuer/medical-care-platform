"""
应用工厂 - create_app()
用于 init_db.py、app.py、测试等多入口共享同一套工厂函数
"""
import logging
import os
from logging.handlers import RotatingFileHandler

from flask import Flask, jsonify
from flask_login import LoginManager
from werkzeug.exceptions import HTTPException

from config import config
from models.models import db, User


def _setup_logging(app: Flask) -> None:
    """配置应用日志：控制台 + RotatingFileHandler（10MB x 5 备份）"""
    log_dir = os.path.join(app.root_path, 'logs')
    os.makedirs(log_dir, exist_ok=True)

    log_level = logging.DEBUG if app.debug else logging.INFO
    formatter = logging.Formatter(
        '[%(asctime)s] %(levelname)s in %(module)s: %(message)s'
    )

    # 文件 handler
    file_handler = RotatingFileHandler(
        os.path.join(log_dir, 'app.log'),
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
        encoding='utf-8',
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(formatter)
    app.logger.addHandler(file_handler)

    # 控制台 handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    app.logger.addHandler(console_handler)

    app.logger.setLevel(log_level)
    app.logger.info('智慧医养平台启动 - %s', app.config.get('ENV', 'default'))


def _register_error_handlers(app: Flask) -> None:
    """统一 JSON 错误响应"""

    @app.errorhandler(400)
    def _bad_request(e):
        return jsonify({'error': '请求参数错误', 'detail': str(e)}), 400

    @app.errorhandler(404)
    def _not_found(e):
        if hasattr(e, 'description') and 'API' in str(e):
            return jsonify({'error': '接口不存在'}), 404
        return jsonify({'error': '资源不存在'}), 404

    @app.errorhandler(500)
    def _server_error(e):
        app.logger.exception('服务器内部错误')
        return jsonify({'error': '服务器内部错误'}), 500

    @app.errorhandler(HTTPException)
    def _http_exception(e):
        return jsonify({'error': e.name, 'detail': e.description}), e.code

    @app.errorhandler(Exception)
    def _unhandled(e):
        app.logger.exception('未捕获的异常')
        return jsonify({'error': '服务异常', 'detail': str(e)}), 500


def create_app(config_name: str = 'default') -> Flask:
    app = Flask(__name__,
                template_folder='templates',
                static_folder='static')
    app.config.from_object(config[config_name])
    app.config['SWAGGER'] = {
        'title': '智慧医养大数据公共服务平台 API',
        'uiversion': 3,
        'openapi': '3.0.2',
        'specs_route': '/apidocs/',
    }

    # 确保 instance 目录存在（SQLite 数据库文件放这里）
    os.makedirs(os.path.join(app.root_path, 'instance'), exist_ok=True)

    db.init_app(app)

    # 自动迁移：补全缺失的数据库列（避免队友拉代码后报错）
    def _auto_migrate():
        import pymysql
        uri = app.config.get('SQLALCHEMY_DATABASE_URI', '')
        if 'mysql' in uri:
            try:
                conn = pymysql.connect(host='localhost', port=3306, user='root', password='123456',
                                       database='medical_care', charset='utf8mb4')
                c = conn.cursor()
                c.execute("SHOW COLUMNS FROM elderly")
                cols = {r[0] for r in c.fetchall()}
                migrations = {
                    'token': "ALTER TABLE elderly ADD COLUMN token VARCHAR(64)",
                    'token_expire': "ALTER TABLE elderly ADD COLUMN token_expire DATETIME",
                }
                for col, sql in migrations.items():
                    if col not in cols:
                        try:
                            c.execute(sql)
                            app.logger.info('自动迁移: 添加 elderly.%s 列', col)
                        except Exception as e:
                            app.logger.warning('添加列 %s 失败: %s', col, e)
                conn.commit()
                conn.close()
            except Exception:
                pass  # 表还不存在，跳过（首次运行由 init_db 创建）
        else:
            import sqlite3
            db_path = uri.replace('sqlite:///', '')
            if os.path.exists(db_path):
                conn = sqlite3.connect(db_path)
                c = conn.cursor()
                cols = {d[1] for d in c.execute('PRAGMA table_info(elderly)').fetchall()}
                migrations = {
                    'token': "ALTER TABLE elderly ADD COLUMN token VARCHAR(64)",
                    'token_expire': "ALTER TABLE elderly ADD COLUMN token_expire DATETIME",
                }
                for col, sql in migrations.items():
                    if col not in cols:
                        try:
                            c.execute(sql)
                            app.logger.info('自动迁移: 添加 elderly.%s 列', col)
                        except Exception as e:
                            app.logger.warning('添加列 %s 失败: %s', col, e)
                conn.commit()
                conn.close()

    with app.app_context():
        _auto_migrate()

    # 初始化缓存
    from utils.cache import init_cache
    init_cache(app)

    # 初始化 Swagger
    from flasgger import Swagger
    Swagger(app)

    # 初始化 CORS
    try:
        from flask_cors import CORS
        CORS(app)
    except ImportError:
        pass

    # 初始化响应压缩（Gzip/Brotli）—— HTML/JSON/CSS/JS 自动压缩 60-80%
    try:
        from flask_compress import Compress
        Compress(app)
    except ImportError:
        pass

    # 静态资源浏览器缓存（生产环境）—— 减少重复下载 CSS/JS/图片
    if not app.debug:
        @app.after_request
        def _set_static_cache(resp):
            from flask import request
            if request.path.startswith('/static/'):
                resp.headers['Cache-Control'] = 'public, max-age=86400'  # 1天
            return resp

    # 动态页面禁用浏览器缓存 —— 防止切换用户后显示旧角色页面
    @app.after_request
    def _no_cache_dynamic(resp):
        from flask import request
        if not request.path.startswith('/static/'):
            resp.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
            resp.headers['Pragma'] = 'no-cache'
            resp.headers['Expires'] = '0'
        return resp

    # Flask-Login 配置
    login_manager = LoginManager(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = '请先登录'
    login_manager.login_message_category = 'warning'

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # 统一注册蓝图
    from routes import register_blueprints
    register_blueprints(app)

    # 日志与错误处理
    _setup_logging(app)
    _register_error_handlers(app)

    return app
