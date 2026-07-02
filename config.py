"""
智慧医养大数据公共服务平台 - 配置文件
======================================
架构：
  Windows 宿主机 → Flask Web 应用（PyCharm 开发）
  Linux VM      → Hadoop(HDFS+YARN) + Spark + Flume
  Docker        → MySQL + MongoDB + Redis（Windows Docker Desktop）

VM 关键地址：
  IP:      192.168.31.100
  HDFS:    hdfs://hadoop01:9000 (core-site.xml 中的 fs.defaultFS)
  Spark:   spark://hadoop01:7077   (启动后可用)
  WebHDFS: http://192.168.31.100:50070/webhdfs/v1  (Hadoop 2.x)
           或 http://192.168.31.100:9870/webhdfs/v1 (Hadoop 3.x)
"""
import os

try:
    from dotenv import load_dotenv
    # 自动加载项目根目录下的 .env 文件（不影响 .env.example）
    load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))
except ImportError:
    # python-dotenv 未安装时不影响功能
    pass

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    """基础配置"""
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'smart-medical-care-2024-xkey'
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # JSON 响应优化
    JSON_AS_ASCII = False
    JSON_SORT_KEYS = False

    # SQLAlchemy 连接池（避免每次请求都新建连接）
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_size': 10,
        'pool_recycle': 3600,
        'pool_pre_ping': True,
    }

    # ── 分页 ──
    PER_PAGE = 15

    # ── Linux VM 连接配置 ─────────────────────────────────────────
    VM_HOST = os.environ.get('VM_HOST', '192.168.31.100')
    VM_USER = os.environ.get('VM_USER', 'root')
    VM_SSH_PORT = int(os.environ.get('VM_SSH_PORT', 22))

    # ── HDFS 配置（知识点8：Hadoop分布式文件存储）──────────────
    # Hadoop NameNode 地址（来自 VM 的 core-site.xml）
    HDFS_HOST = os.environ.get('HDFS_HOST', '192.168.31.100')
    HDFS_PORT = int(os.environ.get('HDFS_PORT', 9000))
    HDFS_NAMENODE = f'hdfs://hadoop01:{HDFS_PORT}'
    # WebHDFS REST API（Windows 端通过 HTTP 访问 HDFS）
    HDFS_WEB_PORT = int(os.environ.get('HDFS_WEB_PORT', 9870))  # Hadoop 3.x
    HDFS_WEB_URL = f'http://{HDFS_HOST}:{HDFS_WEB_PORT}/webhdfs/v1'
    HDFS_BASE_PATH = '/user/medical_care'
    HDFS_DATA_PATH = f'{HDFS_BASE_PATH}/health_data'
    HDFS_REPORT_PATH = f'{HDFS_BASE_PATH}/reports'
    HDFS_WORDCOUNT_PATH = f'{HDFS_BASE_PATH}/wordcount'

    # ── Spark 配置（知识点9：Spark RDD & DataFrame）─────────────
    # 连接到 VM 上的 Spark 集群
    SPARK_MASTER = os.environ.get('SPARK_MASTER', 'spark://hadoop01:7077')
    SPARK_APP_NAME = 'SmartMedicalCareAnalysis'
    SPARK_LOG_LEVEL = 'WARN'
    # Spark 作业在 VM 上运行的路径
    SPARK_DEPLOY_PATH = '/opt/medical-care-platform/spark_jobs'

    # ── Hadoop Streaming 配置 ────────────────────────────────────
    HADOOP_HOME = os.environ.get('HADOOP_HOME', '/usr/local/hadoop')
    HADOOP_STREAMING_JAR = os.path.join(
        HADOOP_HOME, 'share/hadoop/tools/lib/hadoop-streaming-3.3.6.jar')

    # ── MapReduce 部署配置 ───────────────────────────────────────
    MR_DEPLOY_PATH = '/opt/medical-care-platform/mapreduce'

    # ── Flume 配置（知识点10：Flume 日志采集）───────────────────
    FLUME_DEPLOY_PATH = '/opt/medical-care-platform/flume'
    FLUME_HOST = os.environ.get('FLUME_HOST', '192.168.31.100')
    FLUME_PORT = int(os.environ.get('FLUME_PORT', 44444))

    # ── 爬虫配置（知识点3：Python数据采集）──
    CRAWL_INTERVAL = 3600
    REQUEST_TIMEOUT = 10
    MAX_RETRY = 3
    USER_AGENT = (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/125.0.0.0 Safari/537.36'
    )

    # ── 健康预警阈值 ──
    HEALTH_THRESHOLDS = {
        'systolic_bp':   {'warning': 140, 'critical': 160},
        'diastolic_bp':  {'warning': 90,  'critical': 100},
        'heart_rate':    {'low_warning': 50, 'high_warning': 100, 'critical': 120},
        'blood_sugar':   {'warning': 7.0, 'critical': 11.1},
        'body_temp':     {'warning': 37.5, 'critical': 38.5},
        'spo2':          {'warning': 95,  'critical': 90},
    }


class DevelopmentConfig(Config):
    """开发环境：Windows 上用 SQLite，通过 WebHDFS 访问 VM 的 HDFS"""
    DEBUG = False  # 关闭 debug 模式（提升 30-50% 性能，模板修改需手动重启 Flask）
    SQLALCHEMY_DATABASE_URI = (
        os.environ.get('DEV_DATABASE_URL') or
        'mysql+pymysql://root:123456@192.168.20.93:3306/medical_care?charset=utf8mb4'
    )


class ProductionConfig(Config):
    """生产环境：MySQL + 全套 Linux 服务"""
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = (
        os.environ.get('DATABASE_URL') or
        'mysql+pymysql://root:password@localhost:3306/medical_care_db?charset=utf8mb4'
    )


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'


config = {
    'development': DevelopmentConfig,
    'production':  ProductionConfig,
    'testing':     TestingConfig,
    'default':     DevelopmentConfig,
}
