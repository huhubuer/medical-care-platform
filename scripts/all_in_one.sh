#!/bin/bash
# 智慧医养平台 - 启动脚本集合
# 在 Linux VM 上执行：bash scripts/all_in_one.sh
# 将依次执行：HDFS 初始化 → Flume 启动 → Spark 作业 → MapReduce → PyTorch 训练

set -e
PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_ROOT"

GREEN='\033[0;32m'
NC='\033[0m'
log()  { echo -e "${GREEN}[$(date +%H:%M:%S)]${NC} $1"; }

log "═══════════════════════════════════════════════════════"
log "  智慧医养大数据公共服务平台 - 全套组件启动"
log "═══════════════════════════════════════════════════════"

bash scripts/init_hdfs.sh
bash scripts/start_flume.sh
bash scripts/run_spark_jobs.sh
bash scripts/run_mapreduce.sh
bash scripts/train_pytorch.sh

log "═══════════════════════════════════════════════════════"
log "  ✅ 全部组件启动完成"
log "═══════════════════════════════════════════════════════"
