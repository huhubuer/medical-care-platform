#!/bin/bash
# ═══════════════════════════════════════════════════════════════
# Flume 启动脚本 - 智慧医养平台日志采集
# 运行：bash scripts/start_flume.sh
# ═══════════════════════════════════════════════════════════════

set -e

# 配置
FLUME_HOME="${FLUME_HOME:-/usr/local/flume}"
FLUME_CONF_FILE="$(pwd)/flume/medical_care_flume.conf"
FLUME_AGENT_NAME="medical_care_agent"
LOG_DIR="$(pwd)/logs"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log()  { echo -e "${GREEN}[$(date +%H:%M:%S)]${NC} $1"; }
warn() { echo -e "${YELLOW}[$(date +%H:%M:%S)]${NC} $1"; }

# 创建日志目录
mkdir -p "$LOG_DIR"

# 检查配置文件
if [ ! -f "$FLUME_CONF_FILE" ]; then
    warn "Flume 配置文件不存在: $FLUME_CONF_FILE"
    exit 1
fi

# 检测 flume-ng 命令
if ! command -v flume-ng &> /dev/null; then
    warn "flume-ng 未找到，使用 Python 模拟模式"
    log "演示：直接调用 utils/flume_logger.py 推送一条测试日志"
    python -c "
import sys
sys.path.insert(0, '.')
from utils.flume_logger import FlumeHTTPHandler
h = FlumeHTTPHandler(host='localhost', port=44444)
h.send({'event': 'demo_log', 'level': 'INFO', 'message': 'Flume 演示日志'})
print('✅ 已发送测试日志到 Flume')
"
    exit 0
fi

log "启动 Flume agent: $FLUME_AGENT_NAME"
log "配置文件: $FLUME_CONF_FILE"
log "日志输出: $LOG_DIR/flume.log"

nohup flume-ng agent \
    --conf "$FLUME_HOME/conf" \
    --conf-file "$FLUME_CONF_FILE" \
    --name "$FLUME_AGENT_NAME" \
    -Dflume.root.logger=INFO,console \
    > "$LOG_DIR/flume.log" 2>&1 &

FLUME_PID=$!
echo $FLUME_PID > "$LOG_DIR/flume.pid"

log "Flume 启动成功，PID: $FLUME_PID"
log "查看日志: tail -f $LOG_DIR/flume.log"
log "停止 Flume: kill \$(cat $LOG_DIR/flume.pid)"
