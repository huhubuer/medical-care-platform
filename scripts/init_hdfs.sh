#!/bin/bash
# ═══════════════════════════════════════════════════════════════
# HDFS 目录初始化脚本
# 用途：在 HDFS 上创建智慧医养平台所需的目录结构
# 运行：bash scripts/init_hdfs.sh
# ═══════════════════════════════════════════════════════════════

set -e

# 配置
HDFS_BASE="/user/medical_care"
HDFS_HOST="${HDFS_HOST:-hadoop01}"
HDFS_USER="${HDFS_USER:-root}"

# 颜色输出
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log()  { echo -e "${GREEN}[$(date +%H:%M:%S)]${NC} $1"; }
warn() { echo -e "${YELLOW}[$(date +%H:%M:%S)]${NC} $1"; }

# 待创建的目录列表
DIRS=(
    "$HDFS_BASE"
    "$HDFS_BASE/health_data"
    "$HDFS_BASE/health_data/raw"
    "$HDFS_BASE/health_data/cleaned"
    "$HDFS_BASE/health_data/features"
    "$HDFS_BASE/reports"
    "$HDFS_BASE/reports/daily"
    "$HDFS_BASE/reports/annual"
    "$HDFS_BASE/wordcount"
    "$HDFS_BASE/wordcount/input"
    "$HDFS_BASE/models"
    "$HDFS_BASE/logs"
)

log "开始初始化 HDFS 目录结构 (base: $HDFS_BASE)"

# 检测 hadoop 命令
if ! command -v hadoop &> /dev/null; then
    warn "hadoop 命令未找到，请先配置 HADOOP_HOME"
    warn "回退到 WebHDFS REST API 模式"

    HDFS_WEB_URL="http://${HDFS_HOST}:9870/webhdfs/v1"
    USER_PARAM="?user.name=$HDFS_USER"

    for dir in "${DIRS[@]}"; do
        log "创建目录: $dir"
        encoded=$(python3 -c "import urllib.parse; print(urllib.parse.quote('$dir', safe=''))")
        curl -s -X PUT "${HDFS_WEB_URL}${encoded}${USER_PARAM}&permission=755" \
             -H "Content-Type: application/json" || warn "创建失败: $dir"
    done
else
    for dir in "${DIRS[@]}"; do
        log "创建目录: $dir"
        hdfs dfs -mkdir -p "$dir" 2>/dev/null || true
    done
    log "设置目录权限"
    hdfs dfs -chmod -R 755 "$HDFS_BASE"
fi

log "HDFS 目录初始化完成"

# 上传示例数据
SAMPLE_FILE="spark_output/health_trend_analysis.csv"
if [ -f "$SAMPLE_FILE" ]; then
    log "上传示例数据: $SAMPLE_FILE"
    encoded=$(python3 -c "import urllib.parse; print(urllib.parse.quote('${HDFS_BASE}/health_data/raw/health_trend.csv', safe=''))")
    curl -s -X PUT "http://${HDFS_HOST}:9870/webhdfs/v1${encoded}?user.name=$HDFS_USER&overwrite=true" \
         -H "Content-Type: application/octet-stream" \
         --data-binary @"$SAMPLE_FILE" && log "上传成功" || warn "上传失败"
fi

log "全部完成！可以使用 'hdfs dfs -ls $HDFS_BASE' 查看"
