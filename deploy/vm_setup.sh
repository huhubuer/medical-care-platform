#!/bin/bash
# ================================================================
# 智慧医养大数据平台 — Linux VM 端部署脚本
# ================================================================
# 用途：在 VM (192.168.31.100) 上一键部署所有依赖和代码
# 执行方式：以 root 用户运行
#   chmod +x deploy/vm_setup.sh
#   bash deploy/vm_setup.sh
# ================================================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}============================================================${NC}"
echo -e "${GREEN}  智慧医养大数据平台 — VM 端初始化${NC}"
echo -e "${GREEN}  目标主机: $(hostname) / $(hostname -I | awk '{print $1}')${NC}"
echo -e "${GREEN}============================================================${NC}"

INSTALL_DIR="/opt/medical-care-platform"
HADOOP_HOME="${HADOOP_HOME:-/usr/local/hadoop}"
SPARK_HOME="${SPARK_HOME:-/usr/local/spark}"

# ── 1. 检查基础服务 ─────────────────────────────────────────────
echo -e "\n${YELLOW}[1/6] 检查基础服务...${NC}"

echo "  Hadoop NameNode: $(jps 2>/dev/null | grep -c NameNode || echo '未启动')"
echo "  Hadoop DataNode: $(jps 2>/dev/null | grep -c DataNode || echo '未启动')"
echo "  YARN ResourceManager: $(jps 2>/dev/null | grep -c ResourceManager || echo '未启动')"
echo "  YARN NodeManager: $(jps 2>/dev/null | grep -c NodeManager || echo '未启动')"

# 检查 Hadoop 是否正常
if hdfs dfs -ls / &>/dev/null; then
    echo -e "  ${GREEN}✅ HDFS 可访问${NC}"
else
    echo -e "  ${RED}❌ HDFS 不可访问！请先启动 Hadoop: start-all.sh${NC}"
    exit 1
fi

# ── 2. 安装 Python3 依赖 ────────────────────────────────────────
echo -e "\n${YELLOW}[2/6] 安装 Python3 依赖...${NC}"

if ! command -v python3 &>/dev/null; then
    echo "  安装 python3..."
    yum install -y python3 python3-pip 2>/dev/null || apt-get install -y python3 python3-pip
fi

echo "  Python: $(python3 --version)"

# 安装必要包
python3 -m pip install --upgrade pip -q
python3 -m pip install pyspark requests pandas numpy -q
echo -e "  ${GREEN}✅ Python 依赖安装完成${NC}"

# ── 3. 启动 Spark 集群 ──────────────────────────────────────────
echo -e "\n${YELLOW}[3/6] 启动 Spark 集群...${NC}"

SPARK_MASTER_RUNNING=$(jps 2>/dev/null | grep -c Master || echo 0)
SPARK_WORKER_RUNNING=$(jps 2>/dev/null | grep -c Worker || echo 0)

if [ "$SPARK_MASTER_RUNNING" -eq 0 ]; then
    echo "  启动 Spark Master..."
    ${SPARK_HOME}/sbin/start-master.sh
    echo -e "  ${GREEN}✅ Spark Master 已启动${NC}"
else
    echo "  Spark Master 已在运行"
fi

if [ "$SPARK_WORKER_RUNNING" -eq 0 ]; then
    echo "  启动 Spark Worker..."
    ${SPARK_HOME}/sbin/start-worker.sh spark://$(hostname):7077
    echo -e "  ${GREEN}✅ Spark Worker 已启动${NC}"
else
    echo "  Spark Worker 已在运行"
fi

echo "  Spark Master UI: http://$(hostname -I | awk '{print $1}'):8080"

# ── 4. 创建 HDFS 工作目录 ────────────────────────────────────────
echo -e "\n${YELLOW}[4/6] 创建 HDFS 工作目录...${NC}"

HDFS_DIRS=(
    "/user/medical_care"
    "/user/medical_care/health_data"
    "/user/medical_care/health_data/input"
    "/user/medical_care/health_data/output"
    "/user/medical_care/reports"
    "/user/medical_care/spark_output"
    "/user/medical_care/wordcount"
    "/user/medical_care/logs"
)

for dir in "${HDFS_DIRS[@]}"; do
    hdfs dfs -mkdir -p "$dir" 2>/dev/null
    echo "  📁 $dir"
done
hdfs dfs -chmod -R 755 /user/medical_care
echo -e "  ${GREEN}✅ HDFS 目录创建完成${NC}"

# ── 5. 部署项目代码到 VM ────────────────────────────────────────
echo -e "\n${YELLOW}[5/6] 部署项目代码...${NC}"

mkdir -p ${INSTALL_DIR}/{spark_jobs,mapreduce,flume,ml_models,logs}

# 提示：实际文件需从 Windows 通过 scp 拷贝
echo ""
echo -e "  ${RED}⚠️  请从 Windows 终端执行以下命令，将代码拷贝到 VM:${NC}"
echo ""
echo "  scp -r spark_jobs/* root@192.168.31.100:${INSTALL_DIR}/spark_jobs/"
echo "  scp -r mapreduce/* root@192.168.31.100:${INSTALL_DIR}/mapreduce/"
echo "  scp -r flume/* root@192.168.31.100:${INSTALL_DIR}/flume/"
echo "  scp -r ml_models/* root@192.168.31.100:${INSTALL_DIR}/ml_models/"
echo ""

# ── 6. 生成 Flume 配置文件 ──────────────────────────────────────
echo -e "\n${YELLOW}[6/6] 配置 Flume 日志采集...${NC}"

cat > ${INSTALL_DIR}/flume/medical_care_flume.conf << 'FLUME_EOF'
# Flume 日志采集 — 智慧医养大数据平台
# 部署位置：/opt/medical-care-platform/flume/
# 启动：flume-ng agent -n medical_care_agent -c conf -f medical_care_flume.conf

medical_care_agent.sources = s1 s2
medical_care_agent.sinks = k1 k2
medical_care_agent.channels = c1 c2

# SOURCE 1: Web 操作日志（监听 44444 端口，Python 端推送）
medical_care_agent.sources.s1.type = avro
medical_care_agent.sources.s1.bind = 0.0.0.0
medical_care_agent.sources.s1.port = 44444

# SOURCE 2: 设备日志文件（tail -F 实时采集）
medical_care_agent.sources.s2.type = spooldir
medical_care_agent.sources.s2.spoolDir = /opt/medical-care-platform/logs
medical_care_agent.sources.s2.fileSuffix = .COMPLETED
medical_care_agent.sources.s2.deletePolicy = immediate

# CHANNEL 1: 操作日志 → Memory
medical_care_agent.channels.c1.type = memory
medical_care_agent.channels.c1.capacity = 10000
medical_care_agent.channels.c1.transactionCapacity = 1000

# CHANNEL 2: 设备日志 → File（持久化）
medical_care_agent.channels.c2.type = file
medical_care_agent.channels.c2.checkpointDir = /opt/medical-care-platform/flume/checkpoint
medical_care_agent.channels.c2.dataDirs = /opt/medical-care-platform/flume/data

# SINK 1: 输出到 HDFS
medical_care_agent.sinks.k1.type = hdfs
medical_care_agent.sinks.k1.hdfs.path = hdfs://hadoop01:9000/user/medical_care/logs/%Y/%m/%d/
medical_care_agent.sinks.k1.hdfs.filePrefix = operations-
medical_care_agent.sinks.k1.hdfs.fileSuffix = .log
medical_care_agent.sinks.k1.hdfs.rollInterval = 3600
medical_care_agent.sinks.k1.hdfs.rollSize = 134217728
medical_care_agent.sinks.k1.hdfs.rollCount = 0
medical_care_agent.sinks.k1.hdfs.fileType = DataStream

# SINK 2: 输出到 HDFS
medical_care_agent.sinks.k2.type = hdfs
medical_care_agent.sinks.k2.hdfs.path = hdfs://hadoop01:9000/user/medical_care/logs/devices/%Y/%m/%d/
medical_care_agent.sinks.k2.hdfs.filePrefix = devices-
medical_care_agent.sinks.k2.hdfs.fileSuffix = .log
medical_care_agent.sinks.k2.hdfs.rollInterval = 3600
medical_care_agent.sinks.k2.hdfs.rollSize = 134217728
medical_care_agent.sinks.k2.hdfs.rollCount = 0
medical_care_agent.sinks.k2.hdfs.fileType = DataStream

# 绑定
medical_care_agent.sources.s1.channels = c1
medical_care_agent.sinks.k1.channel = c1
medical_care_agent.sources.s2.channels = c2
medical_care_agent.sinks.k2.channel = c2
FLUME_EOF

mkdir -p ${INSTALL_DIR}/flume/{checkpoint,data}
echo -e "  ${GREEN}✅ Flume 配置已生成${NC}"

# ── 总结 ────────────────────────────────────────────────────────
echo ""
echo -e "${GREEN}============================================================${NC}"
echo -e "${GREEN}  ✅ VM 初始化完成！${NC}"
echo -e "${GREEN}============================================================${NC}"
echo ""
echo "  关键地址:"
echo "    HDFS NameNode:  hdfs://hadoop01:9000"
echo "    HDFS Web UI:    http://192.168.31.100:9870"
echo "    YARN Web UI:    http://192.168.31.100:8088"
echo "    Spark Master:   http://192.168.31.100:8080"
echo "    Spark Cluster:  spark://hadoop01:7077"
echo ""
echo "  启动 Flume:"
echo "    flume-ng agent -n medical_care_agent -c conf \\"
echo "      -f ${INSTALL_DIR}/flume/medical_care_flume.conf &"
echo ""
echo "  运行 Spark 作业:"
echo "    spark-submit --master spark://hadoop01:7077 \\"
echo "      ${INSTALL_DIR}/spark_jobs/health_analysis.py"
echo ""
echo "  运行 MapReduce:"
echo "    python3 ${INSTALL_DIR}/mapreduce/annual_health_report.py"
