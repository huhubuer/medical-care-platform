#!/bin/bash
# ═══════════════════════════════════════════════════════════════
# MapReduce 任务运行脚本
# 用途：年度健康报告生成 + 慢病关键词词频统计
# 运行：bash scripts/run_mapreduce.sh
# ═══════════════════════════════════════════════════════════════

set -e

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_ROOT"

HADOOP_HOME="${HADOOP_HOME:-/usr/local/servers/hadoop}"
HDFS_BASE="/user/medical_care"
HDFS_INPUT="$HDFS_BASE/wordcount/input"
HDFS_OUTPUT="$HDFS_BASE/wordcount/output_$(date +%Y%m%d_%H%M%S)"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log()  { echo -e "${GREEN}[$(date +%H:%M:%S)]${NC} $1"; }
warn() { echo -e "${YELLOW}[$(date +%H:%M:%S)]${NC} $1"; }

# 准备输入数据
log "准备 HDFS 输入目录"
hdfs dfs -mkdir -p "$HDFS_INPUT" 2>/dev/null || \
    curl -s -X PUT "http://localhost:9870/webhdfs/v1${HDFS_INPUT}?user.name=root&permission=755"

# 模拟上传医疗文本数据
SAMPLE_INPUT="data_collection/medical_articles_sample.txt"
if [ ! -f "$SAMPLE_INPUT" ]; then
    log "生成示例医疗文本..."
    cat > "$SAMPLE_INPUT" <<EOF
高血压是老年人常见慢性病 症状包括头痛 头晕
糖尿病患者需要注意饮食 定期监测血糖
心脏病 高血压 糖尿病都是老年慢性病
老年慢性病的预防 关键是定期体检
高血压的治疗需要长期服药 控制血压
糖尿病并发症包括视网膜病变 神经病变
心脏病发作时需要立即就医
预防高血压 糖尿病 心脏病 从健康生活方式开始
定期监测血压 血糖 心率
老年人的健康管理至关重要
EOF
fi

log "上传输入文件到 HDFS: $HDFS_INPUT/articles.txt"
hdfs dfs -put -f "$SAMPLE_INPUT" "$HDFS_INPUT/" 2>/dev/null || \
    curl -s -X PUT "http://localhost:9870/webhdfs/v1${HDFS_INPUT}/articles.txt?user.name=root&overwrite=true" \
    -H "Content-Type: application/octet-stream" \
    --data-binary @"$SAMPLE_INPUT"

# 检测 hadoop 命令
if ! command -v hadoop &> /dev/null; then
    warn "hadoop 未找到，使用本地 Python 模拟 MapReduce 引擎"
    log "运行 mapreduce/annual_health_report.py 本地模式"
    python mapreduce/annual_health_report.py --local --input "$SAMPLE_INPUT" \
        --output spark_output/wordcount_local_$(date +%Y%m%d_%H%M%S).csv
    log "MapReduce 本地模式完成"
    exit 0
fi

# 提交 MapReduce Streaming 任务
HADOOP_STREAMING_JAR=$(find "$HADOOP_HOME" -name "hadoop-streaming-*.jar" | head -1)
if [ -z "$HADOOP_STREAMING_JAR" ]; then
    warn "未找到 hadoop-streaming jar 包"
    exit 1
fi

log "提交词频统计 MapReduce 任务"
log "Mapper: mapreduce/annual_health_report.py (DiseaseKeywordMapper)"
log "Reducer: mapreduce/annual_health_report.py (DiseaseKeywordReducer)"

hadoop jar "$HADOOP_STREAMING_JAR" \
    -files "mapreduce/annual_health_report.py" \
    -input "$HDFS_INPUT/articles.txt" \
    -output "$HDFS_OUTPUT" \
    -mapper "python3 annual_health_report.py --map" \
    -reducer "python3 annual_health_report.py --reduce"

log "导出结果到本地: spark_output/wordcount_mr.csv"
hdfs dfs -cat "$HDFS_OUTPUT/part-*" > spark_output/wordcount_mr.csv 2>/dev/null || \
    curl -s "http://localhost:9870/webhdfs/v1${HDFS_OUTPUT}/part-00000?user.name=root"

log "MapReduce 任务完成"
log "结果文件: spark_output/wordcount_mr.csv"
head -20 spark_output/wordcount_mr.csv 2>/dev/null
