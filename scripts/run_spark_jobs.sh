#!/bin/bash
# ═══════════════════════════════════════════════════════════════
# Spark 离线分析作业运行脚本
# 运行：bash scripts/run_spark_jobs.sh
# 产物：spark_output/*.csv
# ═══════════════════════════════════════════════════════════════

set -e

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_ROOT"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log()  { echo -e "${GREEN}[$(date +%H:%M:%S)]${NC} $1"; }
warn() { echo -e "${YELLOW}[$(date +%H:%M:%S)]${NC} $1"; }

# 创建输出目录
mkdir -p spark_output

# 检测 spark-submit
if ! command -v spark-submit &> /dev/null; then
    warn "spark-submit 未找到，使用 Python 模拟模式（直接执行 Python 脚本）"
    log "将使用 mock Spark 模式运行 4 个作业"
    HAS_SPARK=0
else
    log "检测到 spark-submit，将以本地模式运行"
    HAS_SPARK=1
fi

# 作业1: 健康趋势分析
log "═══ 作业 1/4: 健康趋势分析 (DataFrame API) ═══"
if [ "$HAS_SPARK" -eq 1 ]; then
    spark-submit --master local[*] spark_jobs/health_analysis.py \
        --job trend 2>&1 | tee spark_output/job1_trend.log
else
    python spark_jobs/health_analysis.py --job trend 2>&1 | tee spark_output/job1_trend.log
fi

# 作业2: 批量健康报告 (RDD API)
log "═══ 作业 2/4: 批量健康报告 (RDD API) ═══"
if [ "$HAS_SPARK" -eq 1 ]; then
    spark-submit --master local[*] spark_jobs/health_analysis.py \
        --job batch_report 2>&1 | tee spark_output/job2_batch.log
else
    python spark_jobs/health_analysis.py --job batch_report 2>&1 | tee spark_output/job2_batch.log
fi

# 作业3: Spark MLlib 聚类
log "═══ 作业 3/4: Spark MLlib 聚类分析 ═══"
if [ "$HAS_SPARK" -eq 1 ]; then
    spark-submit --master local[*] spark_jobs/health_analysis.py \
        --job clustering 2>&1 | tee spark_output/job3_clustering.log
else
    python spark_jobs/health_analysis.py --job clustering 2>&1 | tee spark_output/job3_clustering.log
fi

# 作业4: Spark MLlib 回归
log "═══ 作业 4/4: Spark MLlib 回归预测 ═══"
if [ "$HAS_SPARK" -eq 1 ]; then
    spark-submit --master local[*] spark_jobs/health_analysis.py \
        --job regression 2>&1 | tee spark_output/job4_regression.log
else
    python spark_jobs/health_analysis.py --job regression 2>&1 | tee spark_output/job4_regression.log
fi

log "═══ 4 个 Spark 作业全部完成 ═══"
log "产物输出: $PROJECT_ROOT/spark_output/"
ls -lh spark_output/*.csv 2>/dev/null || warn "未生成 CSV 产物"
