"""
路由注册中心 - 统一注册所有蓝图
=================================
业务路由按职责拆分到子模块：
  - auth        : 登录/登出
  - dashboard   : 主仪表盘
  - elderly     : 老人管理
  - warnings    : 健康预警
  - analysis    : 数据分析页
  - knowledge   : 健康知识库
  - scheduling  : 决策调度系统（5个子模块）
  - api         : JSON 数据接口（前端 ECharts 动态请求）
"""
from flask import Flask

from .auth import auth_bp
from .dashboard import dashboard_bp
from .elderly import elderly_bp
from .warnings import warnings_bp
from .analysis import analysis_bp
from .knowledge import knowledge_bp
from .scheduling import scheduling_bp
from .api import api_bp
from .miniprogram_api import mp_bp


def register_blueprints(app: Flask) -> None:
    """统一注册所有蓝图到 Flask 应用"""
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(elderly_bp)
    app.register_blueprint(warnings_bp)
    app.register_blueprint(analysis_bp)
    app.register_blueprint(knowledge_bp)
    app.register_blueprint(scheduling_bp)

    # JSON API 蓝图统一加 /api 前缀
    app.register_blueprint(api_bp, url_prefix='/api')
    app.register_blueprint(mp_bp, url_prefix='/api')


__all__ = [
    'register_blueprints',
    'auth_bp', 'dashboard_bp', 'elderly_bp',
    'warnings_bp', 'analysis_bp', 'knowledge_bp', 'scheduling_bp', 'api_bp',
]
