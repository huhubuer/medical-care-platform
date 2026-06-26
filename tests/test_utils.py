"""
工具层测试 - HDFS/MongoDB 工具类的基础冒烟测试
"""
import pytest


class TestHDFSUtils:
    def test_hdfs_status_returns_dict(self):
        from utils.hdfs_utils import get_hdfs_status
        result = get_hdfs_status()
        assert isinstance(result, dict)
        # 通常包含 connected/host 字段
        assert 'connected' in result or 'host' in result or 'status' in result


class TestFlumeLogger:
    def test_flume_handler_class_exists(self):
        from utils.flume_logger import FlumeHTTPHandler
        assert FlumeHTTPHandler is not None


class TestMongoUtils:
    def test_mongo_manager_class_exists(self):
        from utils.mongo_utils import MongoManager, get_mongo_stats
        assert MongoManager is not None
        # 即使没连接，get_mongo_stats 也不应抛异常
        stats = get_mongo_stats()
        assert isinstance(stats, dict)
        assert 'connected' in stats
