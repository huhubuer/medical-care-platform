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
        redis_port = int(os.getenv('REDIS_PORT', '6379'))
        redis_db = int(os.getenv('REDIS_DB', '0'))
        redis_password = os.getenv('REDIS_PASSWORD') or None
        # 尝试连接 Redis，失败则回退到内存缓存
        try:
            import redis as _redis
            r = _redis.Redis(
                host=redis_host, port=redis_port, db=redis_db,
                password=redis_password, socket_connect_timeout=2
            )
            r.ping()
            # 连接成功，使用 Redis 缓存
            app.config['CACHE_TYPE'] = 'RedisCache'
            app.config['CACHE_REDIS_HOST'] = redis_host
            app.config['CACHE_REDIS_PORT'] = redis_port
            app.config['CACHE_REDIS_DB'] = redis_db
            app.config['CACHE_REDIS_PASSWORD'] = redis_password
            app.config['CACHE_DEFAULT_TIMEOUT'] = 300
            import logging
            logging.getLogger(__name__).info(
                'Redis 缓存已启用 (%s:%s)', redis_host, redis_port
            )
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(
                'Redis 连接失败，回退到内存缓存: %s', e
            )
            app.config['CACHE_TYPE'] = 'SimpleCache'
            app.config['CACHE_DEFAULT_TIMEOUT'] = 300
    else:
        # 未配置 REDIS_HOST，使用内存缓存
        app.config['CACHE_TYPE'] = 'SimpleCache'
        app.config['CACHE_DEFAULT_TIMEOUT'] = 300
    cache.init_app(app)


__all__ = ['cache', 'init_cache']
