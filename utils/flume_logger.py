"""
知识点：Flume 日志采集对接模块
=================================
功能：
  1. Flask 应用注册日志处理器 → Flume HTTP Source (port 44444)
  2. FlumeLogHandler：将 Flask 请求日志实时推送至 Flume
  3. FlumeSink：写入本地日志文件（供 Flume Exec/Spooling Source 消费）
  4. 演示日志格式和采集流程说明

Flume 采集链路：
  ┌─────────────────────┐       ┌──────────────────────┐
  │ Flask Web 服务器    │──────▶│ Flume HTTP Source    │
  │ （操作/行为日志）   │ HTTP  │ port 44444           │
  └─────────────────────┘       └──────────┬───────────┘
                                            │ Memory Channel
                                ┌──────────▼───────────┐
                                │ HDFS Sink            │
                                │ /medical_logs/       │
                                └──────────────────────┘

  ┌─────────────────────┐       ┌──────────────────────┐
  │ IoT 设备日志文件    │──────▶│ Flume Spooling Dir   │
  │ /var/log/device/    │       │ Source               │
  └─────────────────────┘       └──────────────────────┘
"""
import logging
import json
import os
from datetime import datetime
from logging.handlers import RotatingFileHandler
from typing import Optional

# ── 日志目录配置 ──────────────────────────────────────────────
LOG_DIR             = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs')
FLUME_HTTP_URL      = 'http://localhost:44444'   # Flume HTTP Source 地址
FLUME_ENABLED       = os.environ.get('FLUME_ENABLED', 'false').lower() == 'true'


def setup_logger(app=None) -> logging.Logger:
    """
    初始化平台日志系统
    - INFO+  → logs/app.log（RotatingFileHandler，供 Flume Exec Source 消费）
    - ERROR+ → logs/error.log
    - 如果 FLUME_ENABLED=true → 同时推送至 Flume HTTP Source
    """
    os.makedirs(LOG_DIR, exist_ok=True)
    logger = logging.getLogger('medical_care')
    logger.setLevel(logging.DEBUG)

    formatter = logging.Formatter(
        '[%(asctime)s] %(levelname)-8s [%(module)s:%(lineno)d] %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # ── 操作日志文件（Flume Exec Source 消费）──
    app_handler = RotatingFileHandler(
        os.path.join(LOG_DIR, 'app.log'),
        maxBytes=50 * 1024 * 1024,   # 50 MB 轮转
        backupCount=7,
        encoding='utf-8'
    )
    app_handler.setLevel(logging.INFO)
    app_handler.setFormatter(formatter)
    logger.addHandler(app_handler)

    # ── 错误日志文件 ──
    error_handler = RotatingFileHandler(
        os.path.join(LOG_DIR, 'error.log'),
        maxBytes=20 * 1024 * 1024,
        backupCount=14,
        encoding='utf-8'
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(formatter)
    logger.addHandler(error_handler)

    # ── Flume HTTP 推送处理器（可选）──
    if FLUME_ENABLED:
        flume_handler = FlumeHTTPHandler(FLUME_HTTP_URL)
        flume_handler.setLevel(logging.INFO)
        logger.addHandler(flume_handler)
        logger.info('Flume HTTP 日志推送已启用: %s', FLUME_HTTP_URL)

    # ── 控制台输出（开发模式）──
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.DEBUG)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # ── 挂载到 Flask 应用 ──
    if app is not None:
        app.logger.handlers = logger.handlers
        app.logger.setLevel(logging.INFO)

    return logger


class FlumeHTTPHandler(logging.Handler):
    """
    Python logging.Handler 实现 —— 将日志推送至 Flume HTTP Source
    日志格式符合 Flume JSONHandler 规范：
      [{"headers":{"log_type":"operation","timestamp":"..."},"body":"..."}]
    """

    def __init__(self, flume_url: str, timeout: int = 2):
        super().__init__()
        self.flume_url = flume_url
        self.timeout = timeout

    def emit(self, record: logging.LogRecord):
        """将日志记录推送至 Flume HTTP Source"""
        try:
            import requests as req
            payload = [{
                'headers': {
                    'log_type': 'operation',
                    'timestamp': str(int(record.created * 1000)),
                    'level': record.levelname,
                    'module': record.module,
                },
                'body': self.format(record)
            }]
            req.post(
                self.flume_url,
                json=payload,
                timeout=self.timeout,
                headers={'Content-Type': 'application/json'}
            )
        except Exception:
            # 日志推送失败不影响主业务
            self.handleError(record)


class DeviceLogWriter:
    """
    IoT 设备日志写入器
    将设备上报数据写入本地文件目录，由 Flume Spooling Directory Source 消费
    文件格式：每行一条 JSON，文件按小时切分
    """

    def __init__(self, device_log_dir: str = None):
        self._log_dir = device_log_dir or os.path.join(LOG_DIR, 'device')
        os.makedirs(self._log_dir, exist_ok=True)
        self._current_file = None
        self._current_hour = None

    def _get_file(self):
        """按小时切分日志文件"""
        now = datetime.now()
        hour_tag = now.strftime('%Y%m%d_%H')
        if hour_tag != self._current_hour:
            if self._current_file:
                self._current_file.close()
            filename = f'device_log_{hour_tag}.log'
            self._current_file = open(
                os.path.join(self._log_dir, filename),
                'a', encoding='utf-8'
            )
            self._current_hour = hour_tag
        return self._current_file

    def write(self, device_id: str, device_type: str,
              elderly_id: int, data: dict):
        """写入一条设备日志"""
        record = {
            'timestamp': datetime.now().isoformat(),
            'device_id': device_id,
            'device_type': device_type,
            'elderly_id': elderly_id,
            'data': data
        }
        f = self._get_file()
        f.write(json.dumps(record, ensure_ascii=False) + '\n')
        f.flush()

    def close(self):
        if self._current_file:
            self._current_file.close()


class UserBehaviorTracker:
    """
    用户行为埋点工具
    将用户操作行为（点击、浏览、搜索）推送至 Flume HTTP Source，
    同时本地写备份文件
    """

    def __init__(self, flume_url: str = FLUME_HTTP_URL):
        self.flume_url = flume_url
        self._backup_file = os.path.join(LOG_DIR, 'user_behavior.jsonl')

    def track(self, user_id: Optional[int], action: str,
              page: str, extra: dict = None):
        """
        记录一次用户行为
        action: 'login'|'view'|'search'|'export'|'resolve_warning' 等
        """
        event = {
            'event_time': datetime.now().isoformat(),
            'user_id': user_id,
            'action': action,
            'page': page,
            'extra': extra or {}
        }

        # 本地备份
        with open(self._backup_file, 'a', encoding='utf-8') as f:
            f.write(json.dumps(event, ensure_ascii=False) + '\n')

        # 推送 Flume
        if FLUME_ENABLED:
            try:
                import requests as req
                payload = [{
                    'headers': {
                        'log_type': 'user_behavior',
                        'timestamp': str(int(datetime.now().timestamp() * 1000))
                    },
                    'body': json.dumps(event, ensure_ascii=False)
                }]
                req.post(self.flume_url, json=payload, timeout=1)
            except Exception:
                pass


# ── 全局单例 ──────────────────────────────────────────────────
_device_writer: Optional[DeviceLogWriter] = None
_behavior_tracker: Optional[UserBehaviorTracker] = None


def get_device_writer() -> DeviceLogWriter:
    global _device_writer
    if _device_writer is None:
        _device_writer = DeviceLogWriter()
    return _device_writer


def get_behavior_tracker() -> UserBehaviorTracker:
    global _behavior_tracker
    if _behavior_tracker is None:
        _behavior_tracker = UserBehaviorTracker()
    return _behavior_tracker


# ─────────────────────────────────────────────────────────────────
# 演示入口
# ─────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    print('=' * 55)
    print('📡 Flume 日志采集对接模块演示')
    print('=' * 55)

    # ── 初始化日志系统 ──
    logger = setup_logger()

    # ── 模拟平台操作日志 ──
    logger.info('用户 admin 登录系统')
    logger.info('查询老人档案：elderly_id=5，操作人：doctor_01')
    logger.warning('血压预警触发：elderly_id=12，收缩压=168mmHg')
    logger.error('数据库连接超时：retry=3')

    # ── 模拟设备日志写入 ──
    writer = get_device_writer()
    for i in range(3):
        writer.write(
            device_id=f'BP-00{i+1}',
            device_type='bp_monitor',
            elderly_id=i + 1,
            data={
                'systolic': 130 + i * 10,
                'diastolic': 85 + i * 3,
                'pulse': 72 + i,
                'battery': 90 - i * 5
            }
        )
    writer.close()

    # ── 模拟用户行为埋点 ──
    tracker = get_behavior_tracker()
    tracker.track(user_id=1, action='view', page='/dashboard')
    tracker.track(user_id=1, action='search', page='/elderly/',
                  extra={'keyword': '高血压', 'results': 15})
    tracker.track(user_id=1, action='resolve_warning', page='/warnings',
                  extra={'warning_id': 42, 'result': '已处置'})

    print(f'\n✅ 操作日志 → logs/app.log（Flume Exec Source 消费）')
    print(f'✅ 设备日志 → logs/device/*.log（Flume Spooling Source 消费）')
    print(f'✅ 用户行为 → logs/user_behavior.jsonl + Flume HTTP Source')
    print(f'\n  Flume Agent 启动命令:')
    print(f'    flume-ng agent --conf /opt/flume/conf \\')
    print(f'      --conf-file flume/medical_care_flume.conf \\')
    print(f'      --name medical_agent -Dflume.root.logger=INFO,console')
    print('\n🏁 Flume 日志采集模块演示完成！')
