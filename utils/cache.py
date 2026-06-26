"""
缓存模块 - 封装 flask-caching
=================================
优先使用 Redis（如 docker-compose 中已编排），未配置 Redis 时回退到 SimpleCache。

使用方式：
    from utils.cache import cache

    @cache.cached(timeout=60)
    def some_view(): ...

    @cache.memoize(timeout=120)
    def compute_heavy(arg): ...
"""
import os

from flask_caching import Cache

cache = Cache()


def init_cache(app) -> None:
    """根据环境变量初始化缓存后端"""
    redis_host = os.getenv('REDIS_HOST')
    if redis_host:
        app.config['CACHE_TYPE'] = 'RedisCache'
        app.config['CACHE_REDIS_HOST'] = redis_host
        app.config['CACHE_REDIS_PORT'] = int(os.getenv('REDIS_PORT', '6379'))
        app.config['CACHE_REDIS_DB'] = int(os.getenv('REDIS_DB', '0'))
        app.config['CACHE_DEFAULT_TIMEOUT'] = 300
    else:
        # 回退到内存缓存（开发环境）
        app.config['CACHE_TYPE'] = 'SimpleCache'
        app.config['CACHE_DEFAULT_TIMEOUT'] = 300
    cache.init_app(app)


__all__ = ['cache', 'init_cache']
