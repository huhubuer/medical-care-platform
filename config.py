"""
智慧医养大数据公共服务平台 - 配置文件
======================================
支持 SQLite（默认/开发） 和 MySQL（生产）两种模式
"""
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    """基础配置"""
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'smart-medical-care-2024-xkey'
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # ── 分页 ──
    PER_PAGE = 15

    # ── HDFS配置（知识点8：Hadoop分布式文件存储）──
    HDFS_HOST = os.environ.get('HDFS_HOST', 'localhost')
    HDFS_PORT = int(os.environ.get('HDFS_PORT', 9000))
    HDFS_BASE_PATH = '/user/medical_care'
    HDFS_DATA_PATH = f'{HDFS_BASE_PATH}/health_data'
    HDFS_REPORT_PATH = f'{HDFS_BASE_PATH}/reports'

    # ── Spark配置（知识点9：Spark RDD & DataFrame）──
    SPARK_MASTER = os.environ.get('SPARK_MASTER', 'local[*]')
    SPARK_APP_NAME = 'SmartMedicalCareAnalysis'
    SPARK_LOG_LEVEL = 'WARN'

    # ── 爬虫配置（知识点3：Python数据采集）──
    CRAWL_INTERVAL = 3600           # 爬取间隔(秒)
    REQUEST_TIMEOUT = 10
    MAX_RETRY = 3
    USER_AGENT = (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/125.0.0.0 Safari/537.36'
    )

    # ── 健康预警阈值 ──
    HEALTH_THRESHOLDS = {
        'systolic_bp':   {'warning': 140, 'critical': 160},   # 收缩压 mmHg
        'diastolic_bp':  {'warning': 90,  'critical': 100},   # 舒张压 mmHg
        'heart_rate':    {'low_warning': 50, 'high_warning': 100, 'critical': 120},
        'blood_sugar':   {'warning': 7.0, 'critical': 11.1},  # 血糖 mmol/L
        'body_temp':     {'warning': 37.5, 'critical': 38.5}, # 体温 °C
        'spo2':          {'warning': 95,  'critical': 90},    # 血氧 %
    }


class DevelopmentConfig(Config):
    """开发环境：使用 SQLite，无需额外安装"""
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = (
        os.environ.get('DEV_DATABASE_URL') or
        f'sqlite:///{os.path.join(BASE_DIR, "instance", "medical_care_dev.db")}'
    )


class ProductionConfig(Config):
    """生产环境：使用 MySQL"""
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = (
        os.environ.get('DATABASE_URL') or
        'mysql+pymysql://root:password@localhost:3306/medical_care_db?charset=utf8mb4'
    )
    # MySQL初始化SQL：
    # CREATE DATABASE medical_care_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'


config = {
    'development': DevelopmentConfig,
    'production':  ProductionConfig,
    'testing':     TestingConfig,
    'default':     DevelopmentConfig,
}
