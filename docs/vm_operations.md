# 虚拟机操作完整指南

> 适用于：**智慧医养大数据公共服务平台** 的 Linux 虚拟机环境搭建与大数据组件验证
> 目标 VM 地址：`192.168.31.100`（可在 `config.py` 中修改 `VM_HOST`）

---

## 目录

1. [虚拟机准备](#一虚拟机准备)
2. [安装 Java 环境](#二安装-java-环境)
3. [安装 Hadoop（HDFS + YARN）](#三安装-hadoophdfs--yarn)
4. [安装 Spark](#四安装-spark)
5. [安装 Flume](#五安装-flume)
6. [同步代码到虚拟机](#六同步代码到虚拟机)
7. [初始化 HDFS 目录](#七初始化-hdfs-目录)
8. [启动 Flume 日志采集](#八启动-flume-日志采集)
9. [运行 Spark 作业](#九运行-spark-作业)
10. [运行 MapReduce 作业](#十运行-mapreduce-作业)
11. [验证与排错](#十一验证与排错)

---

## 一、虚拟机准备

### 1.1 推荐虚拟机配置

| 项目 | 最低要求 | 推荐配置 |
|---|---|---|
| 内存 | 4GB | 8GB |
| 磁盘 | 40GB | 60GB |
| CPU | 2核 | 4核 |
| 网络 | NAT / 桥接 | 桥接（固定IP） |
| 操作系统 | - | **Ubuntu 22.04 LTS** 或 **CentOS 7** |

### 1.2 设置固定 IP（以 Ubuntu 为例）

```bash
# 编辑 netplan 配置（文件名可能不同）
sudo nano /etc/netplan/01-network-manager-all.yaml
```

写入以下内容（按你的网络环境修改）：

```yaml
network:
  version: 2
  ethernets:
    ens33:   # 网卡名，用 ip addr 查看
      dhcp4: no
      addresses: [192.168.31.100/24]
      gateway4: 192.168.31.1
      nameservers:
        addresses: [8.8.8.8, 114.114.114.114]
```

应用配置：

```bash
sudo netplan apply
ip addr show ens33   # 确认 IP 已生效
```

### 1.3 配置 SSH（Windows 通过 SSH 连接 VM）

```bash
# Ubuntu
sudo apt update
sudo apt install -y openssh-server
sudo systemctl enable ssh
sudo systemctl start ssh

# CentOS
sudo yum install -y openssh-server
sudo systemctl enable sshd
sudo systemctl start sshd

# 验证
ssh localhost   # 应能免密登录（若未配置，执行 ssh-keygen 后 ssh-copy-id）
```

### 1.4 配置 VM 与 Windows 主机 SSH 免密登录

**在 Windows 上生成 SSH 密钥**（若还没有）：

```powershell
# 在 Windows PowerShell 中执行
ssh-keygen -t ed25519 -C "medical-care-platform"
# 一路回车，默认保存在 C:\Users\你的用户名\.ssh\id_ed25519
```

**将公钥复制到 VM**：

```powershell
# Windows PowerShell
type C:\Users\你的用户名\.ssh\id_ed25519.pub | ssh root@192.168.31.100 "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys"
```

**验证免密登录**：

```powershell
ssh root@192.168.31.100
# 应无需输入密码直接登录
```

### 1.5 关闭防火墙（开发环境）

```bash
# Ubuntu
sudo ufw disable

# CentOS
sudo systemctl stop firewalld
sudo systemctl disable firewalld
```

---

## 二、安装 Java 环境

Hadoop 3.x 需要 **Java 8 或 Java 11**（推荐 Java 8）。

```bash
# Ubuntu
sudo apt update
sudo apt install -y openjdk-8-jdk

# CentOS
sudo yum install -y java-1.8.0-openjdk java-1.8.0-openjdk-devel

# 验证
java -version
# 应输出：openjdk version "1.8.0_xxx"

# 设置 JAVA_HOME（写入 ~/.bashrc）
echo 'export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64' >> ~/.bashrc  # Ubuntu
# CentOS 用：echo 'export JAVA_HOME=/usr/lib/jvm/java-1.8.0-openjdk' >> ~/.bashrc
echo 'export PATH=$JAVA_HOME/bin:$PATH' >> ~/.bashrc
source ~/.bashrc
echo $JAVA_HOME   # 确认输出正确路径
```

---

## 三、安装 Hadoop（HDFS + YARN）

> 知识点 8：Hadoop 分布式文件存储

### 3.1 下载并解压 Hadoop

```bash
# 创建安装目录
sudo mkdir -p /usr/local/hadoop
cd /tmp

# 下载 Hadoop 3.3.6（约 500MB，需等待）
wget https://archive.apache.org/dist/hadoop/common/hadoop-3.3.6/hadoop-3.3.6.tar.gz

# 解压到 /usr/local/hadoop
sudo tar -xzf hadoop-3.3.6.tar.gz -C /usr/local/hadoop --strip-components=1
rm hadoop-3.3.6.tar.gz

# 验证
ls /usr/local/hadoop/bin/
```

### 3.2 配置环境变量

编辑 `~/.bashrc`，追加以下内容：

```bash
# === Hadoop 环境变量 ===
export HADOOP_HOME=/usr/local/hadoop
export HADOOP_CONF_DIR=$HADOOP_HOME/etc/hadoop
export HADOOP_CLASSPATH=$HADOOP_HOME/share/hadoop/tools/lib/*
export PATH=$HADOOP_HOME/bin:$HADOOP_HOME/sbin:$PATH
export HADOOP_OPTS="-Djava.library.path=$HADOOP_HOME/lib/native"
```

应用：

```bash
source ~/.bashrc
hadoop version   # 应输出版本信息
```

### 3.3 修改 Hadoop 配置文件

所有配置文件位于 `$HADOOP_HOME/etc/hadoop/`。

#### ① `hadoop-env.sh`

```bash
nano $HADOOP_HOME/etc/hadoop/hadoop-env.sh
# 找到并修改：
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
```

#### ② `core-site.xml`

```bash
nano $HADOOP_HOME/etc/hadoop/core-site.xml
```

写入：

```xml
<configuration>
    <!-- NameNode 地址（Flask 通过此地址访问 HDFS） -->
    <property>
        <name>fs.defaultFS</name>
        <value>hdfs://hadoop01:9000</value>
    </property>
    <!-- Hadoop 临时目录 -->
    <property>
        <name>hadoop.tmp.dir</name>
        <value>/usr/local/hadoop/tmp</value>
    </property>
</configuration>
```

> ⚠️ 注意：`hadoop01` 需要在 `/etc/hosts` 中指向本机 IP：
> ```bash
> echo '192.168.31.100 hadoop01' | sudo tee -a /etc/hosts
> ```

#### ③ `hdfs-site.xml`

```bash
nano $HADOOP_HOME/etc/hadoop/hdfs-site.xml
```

写入：

```xml
<configuration>
    <!-- HDFS 副本数（单机伪分布式设为 1） -->
    <property>
        <name>dfs.replication</name>
        <value>1</value>
    </property>
    <!-- NameNode 数据目录 -->
    <property>
        <name>dfs.namenode.name.dir</name>
        <value>/usr/local/hadoop/data/namenode</value>
    </property>
    <!-- DataNode 数据目录 -->
    <property>
        <name>dfs.datanode.data.dir</name>
        <value>/usr/local/hadoop/data/datanode</value>
    </property>
    <!-- WebHDFS 启用（Windows 通过 HTTP 访问 HDFS） -->
    <property>
        <name>dfs.webhdfs.enabled</name>
        <value>true</value>
    </property>
</configuration>
```

#### ④ `mapred-site.xml`

```bash
nano $HADOOP_HOME/etc/hadoop/mapred-site.xml
```

写入：

```xml
<configuration>
    <!-- 指定 MapReduce 运行在 YARN 上 -->
    <property>
        <name>mapreduce.framework.name</name>
        <value>yarn</value>
    </property>
    <!-- Hadoop Streaming JAR 路径（供 Python MR 使用） -->
    <property>
        <name>yarn.app.mapreduce.am.env</name>
        <value>HADOOP_MAPRED_HOME=$HADOOP_HOME</value>
    </property>
</configuration>
```

#### ⑤ `yarn-site.xml`

```bash
nano $HADOOP_HOME/etc/hadoop/yarn-site.xml
```

写入：

```xml
<configuration>
    <property>
        <name>yarn.nodemanager.aux-services</name>
        <value>mapreduce_shuffle</value>
    </property>
    <property>
        <name>yarn.resourcemanager.hostname</name>
        <value>hadoop01</value>
    </property>
</configuration>
```

#### ⑥ `workers`（Hadoop 3.x 为 `workers`，2.x 为 `slaves`）

```bash
echo 'hadoop01' > $HADOOP_HOME/etc/hadoop/workers
```

### 3.4 格式化 NameNode（仅需执行一次）

```bash
hdfs namenode -format
# 看到 "Storage directory ... has been successfully formatted" 即成功
```

### 3.5 启动 HDFS 和 YARN

```bash
# 启动 HDFS（NameNode + DataNode）
start-dfs.sh

# 启动 YARN（ResourceManager + NodeManager）
start-yarn.sh

# 查看运行中的 Java 进程
jps
# 应看到：NameNode、DataNode、ResourceManager、NodeManager
```

### 3.6 验证 HDFS 正常运行

在 VM 上：

```bash
# 查看 HDFS 根目录
hdfs dfs -ls /

# 创建测试目录
hdfs dfs -mkdir -p /user/medical_care/health_data/input
hdfs dfs -ls /user/medical_care/
```

在 Windows 浏览器访问 HDFS Web UI：

- **Hadoop 3.x**：`http://192.168.31.100:9870`
- **Hadoop 2.x**：`http://192.168.31.100:50070`

能看到 HDFS 文件浏览页面即成功。

---

## 四、安装 Spark

> 知识点 9：Spark RDD & DataFrame 分布式计算

### 4.1 下载并解压 Spark

```bash
cd /tmp
# 下载 Spark 3.5.1（预编译版，含 Hadoop 3）
wget https://archive.apache.org/dist/spark/spark-3.5.1/spark-3.5.1-bin-hadoop3.tgz

sudo mkdir -p /usr/local/spark
sudo tar -xzf spark-3.5.1-bin-hadoop3.tgz -C /usr/local/spark --strip-components=1
rm spark-3.5.1-bin-hadoop3.tgz
```

### 4.2 配置环境变量

编辑 `~/.bashrc`，追加：

```bash
# === Spark 环境变量 ===
export SPARK_HOME=/usr/local/spark
export PATH=$SPARK_HOME/bin:$SPARK_HOME/sbin:$PATH
export SPARK_DIST_CLASSPATH=$($HADOOP_HOME/bin/hadoop classpath)
export PYSPARK_PYTHON=python3
export PYSPARK_DRIVER_PYTHON=python3
```

应用：

```bash
source ~/.bashrc
spark-shell --version   # 应输出版本信息
```

### 4.3 配置 Spark

```bash
cd $SPARK_HOME/conf
cp spark-env.sh.template spark-env.sh
nano spark-env.sh
```

追加：

```bash
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_CONF_DIR=$HADOOP_HOME/etc/hadoop
export SPARK_MASTER_HOST=hadoop01
export SPARK_MASTER_PORT=7077
export SPARK_WORKER_MEMORY=2g
export SPARK_WORKER_CORES=2
```

### 4.4 启动 Spark

```bash
# 启动 Spark 独立模式（Standalone）
$SPARK_HOME/sbin/start-master.sh
$SPARK_HOME/sbin/start-worker.sh spark://hadoop01:7077

# 验证
jps
# 应看到：Master、Worker

# 访问 Spark Web UI
# http://192.168.31.100:8080
```

### 4.5 验证 PySpark 可连接 HDFS

```bash
# 启动 PySpark Shell
pyspark --master spark://hadoop01:7077

# 在 PySpark 中执行：
# >>> text_file = spark.read.text("hdfs://hadoop01:9000/")
# >>> spark.stop()
```

---

## 五、安装 Flume

> 知识点补充：Flume 日志采集（题目未强制要求，但项目已包含配置）

### 5.1 下载并解压 Flume

```bash
cd /tmp
wget https://archive.apache.org/dist/flume/1.11.0/apache-flume-1.11.0-bin.tar.gz

sudo mkdir -p /usr/local/flume
sudo tar -xzf apache-flume-1.11.0-bin.tar.gz -C /usr/local/flume --strip-components=1
rm apache-flume-1.11.0-bin.tar.gz
```

### 5.2 配置环境变量

```bash
echo 'export FLUME_HOME=/usr/local/flume' >> ~/.bashrc
echo 'export PATH=$FLUME_HOME/bin:$PATH' >> ~/.bashrc
source ~/.bashrc
```

### 5.3 Flume 配置已包含在项目中

项目 `flume/medical_care_flume.conf` 已写好了配置，同步到 VM 后直接使用（见第六节）。

---

## 六、同步代码到虚拟机

### 6.1 在 VM 上创建部署目录

```bash
ssh root@192.168.31.100
sudo mkdir -p /opt/medical-care-platform
sudo chown -R $USER:$USER /opt/medical-care-platform
```

### 6.2 在 Windows 上执行同步脚本

```powershell
# 双击运行（或使用 CMD 执行）
cd C:\Users\邹雪蕊\Desktop\medical-care-platform\deploy
.\sync_to_vm.bat
```

`sync_to_vm.bat` 内容说明（如文件不存在可手动执行）：

```powershell
# 在 Windows PowerShell 中手动同步：
$VM_IP = "192.168.31.100"
$VM_USER = "root"

# 同步 Spark 作业
scp -r C:\Users\邹雪蕊\Desktop\medical-care-platform\spark_jobs $VM_USER@${VM_IP}:/opt/medical-care-platform/

# 同步 MapReduce 作业
scp -r C:\Users\邹雪蕊\Desktop\medical-care-platform\mapreduce $VM_USER@${VM_IP}:/opt/medical-care-platform/

# 同步 Flume 配置
scp -r C:\Users\邹雪蕊\Desktop\medical-care-platform\flume $VM_USER@${VM_IP}:/opt/medical-care-platform/

# 同步 ML 模型
scp -r C:\Users\邹雪蕊\Desktop\medical-care-platform\ml_models $VM_USER@${VM_IP}:/opt/medical-care-platform/

# 同步部署脚本
scp -r C:\Users\邹雪蕊\Desktop\medical-care-platform\scripts $VM_USER@${VM_IP}:/opt/medical-care-platform/

echo "同步完成！"
```

### 6.3 在 VM 上验证同步结果

```bash
ssh root@192.168.31.100
ls /opt/medical-care-platform/
# 应看到：spark_jobs/  mapreduce/  flume/  ml_models/  scripts/
```

---

## 七、初始化 HDFS 目录

### 7.1 执行初始化脚本

```bash
ssh root@192.168.31.100
bash /opt/medical-care-platform/scripts/init_hdfs.sh
```

`init_hdfs.sh` 会自动创建以下目录：

```
/user/medical_care/
├── health_data/
│   ├── input/          # 原始健康数据
│   └── output/         # 处理后数据
├── reports/            # 分析报告输出
│   └── annual_output/
├── wordcount/          # MapReduce WordCount 输出
├── model_cache/        # 模型缓存
└── flask_logs/        # Flask 日志归档
```

### 7.2 手动验证

```bash
hdfs dfs -ls /user/medical_care/
hdfs dfs -ls /user/medical_care/health_data/
```

---

## 八、启动 Flume 日志采集

### 8.1 创建 Flume 监控目录

```bash
ssh root@192.168.31.100
mkdir -p /var/log/medical_care/device   # IoT 设备日志
mkdir -p /var/log/medical_care/flume_spool  # Spool 目录
```

### 8.2 启动 Flume Agent

```bash
cd /opt/medical-care-platform/flume

$FLUME_HOME/bin/flume-ng agent \
  --conf $FLUME_HOME/conf \
  --conf-file medical_care_flume.conf \
  --name agent1 \
  -Dflume.root.logger=INFO,console

# 后台运行（推荐）：
nohup $FLUME_HOME/bin/flume-ng agent \
  --conf $FLUME_HOME/conf \
  --conf-file medical_care_flume.conf \
  --name agent1 \
  -Dflume.root.logger=INFO,LOGFILE \
  > /var/log/flume.log 2>&1 &
```

### 8.3 验证 Flume 正常运行

```bash
# 查看 Flume 进程
ps aux | grep flume

# 写入测试日志，触发 Flume 采集
echo "2024-01-01 10:00:00,INFO,测试日志消息" >> /var/log/medical_care/app.log

# 等待约 10 秒，查看 HDFS 是否有文件
hdfs dfs -ls /user/medical_care/flask_logs/
```

---

## 九、运行 Spark 作业

> 知识点 9：Spark RDD & DataFrame 分布式计算

### 9.1 准备测试数据到 HDFS

```bash
# 在 Windows 上生成测试 CSV，然后上传到 HDFS
# 或用项目自带脚本生成：
ssh root@192.168.31.100
python3 /opt/medical-care-platform/spark_jobs/generate_test_data.py
```

### 9.2 提交 Spark 作业到 YARN

```bash
ssh root@192.168.31.100

# 方式一：YARN 集群模式（推荐）
spark-submit \
  --master yarn \
  --deploy-mode cluster \
  --num-executors 2 \
  --executor-memory 1g \
  --executor-cores 1 \
  /opt/medical-care-platform/spark_jobs/health_analysis.py

# 方式二：Spark 独立模式
spark-submit \
  --master spark://hadoop01:7077 \
  /opt/medical-care-platform/spark_jobs/health_analysis.py
```

### 9.3 项目中包含的 4 个 Spark 作业

| 文件 | 功能 |
|---|---|
| `spark_jobs/health_analysis.py` | 健康数据分析（RDD + DataFrame） |
| `spark_jobs/patient_clustering.py` | 患者聚类（KMeans） |
| `spark_jobs/disease_prediction.py` | 疾病预测（MLlib 回归） |
| `spark_jobs/data_cleaning.py` | 数据清洗（Spark SQL） |

逐个运行：

```bash
for job in health_analysis patient_clustering disease_prediction data_cleaning; do
  echo "====== 运行 ${job}.py ======"
  spark-submit --master yarn --deploy-mode client /opt/medical-care-platform/spark_jobs/${job}.py
  echo ""
done
```

### 9.4 查看 Spark 作业运行结果

- **YARN UI**：`http://192.168.31.100:8088`
- **Spark UI**（独立模式）：`http://192.168.31.100:4040`（仅作业运行时可访问）
- **HDFS 输出目录**：`hdfs://hadoop01:9000/user/medical_care/reports/`

```bash
hdfs dfs -cat /user/medical_care/reports/health_analysis_result/part-00000 | head -20
```

---

## 十、运行 MapReduce 作业

> 知识点补充：MapReduce 分布式计算

### 10.1 准备输入数据

```bash
# 创建输入文件
echo "高血压 是我国老年人最常见的慢性病" > /tmp/input1.txt
echo "糖尿病患者需要注意饮食控制" > /tmp/input2.txt
hdfs dfs -put /tmp/input*.txt /user/medical_care/health_data/input/
```

### 10.2 通过 Hadoop Streaming 提交 Python MapReduce

```bash
ssh root@192.168.31.100

# 查找 Hadoop Streaming JAR
STREAMING_JAR=$(find $HADOOP_HOME -name "hadoop-streaming-*.jar" | head -1)
echo "Streaming JAR: $STREAMING_JAR"

# 提交 WordCount（使用项目已有的 mapreduce 脚本）
hadoop jar $STREAMING_JAR \
  -input /user/medical_care/health_data/input/ \
  -output /user/medical_care/wordcount/output/ \
  -mapper "python3 /opt/medical-care-platform/mapreduce/wordcount_mapper.py" \
  -reducer "python3 /opt/medical-care-platform/mapreduce/wordcount_reducer.py" \
  -numReduceTasks 1

# 查看结果
hdfs dfs -cat /user/medical_care/wordcount/output/part-00000 | head -20
```

### 10.3 运行年度健康报告 MapReduce

```bash
hadoop jar $STREAMING_JAR \
  -input /user/medical_care/health_data/input/ \
  -output /user/medical_care/reports/annual_output/ \
  -mapper "python3 /opt/medical-care-platform/mapreduce/annual_health_report.py --mapper annual" \
  -reducer "python3 /opt/medical-care-platform/mapreduce/annual_health_report.py --reducer annual" \
  -numReduceTasks 1
```

---

## 十一、验证与排错

### 11.1 完整验证清单

```bash
# ✅ 1. HDFS 正常运行
jps | grep -E "NameNode|DataNode"
hdfs dfsadmin -report

# ✅ 2. YARN 正常运行
jps | grep -E "ResourceManager|NodeManager"
yarn node -list

# ✅ 3. Spark 正常运行
jps | grep -E "Master|Worker"
curl -s http://192.168.31.100:8080 | head -5   # Spark Master UI

# ✅ 4. HDFS 目录结构正确
hdfs dfs -ls /user/medical_care/

# ✅ 5. Spark 作业可提交
spark-submit --master yarn --deploy-mode client \
  --num-executors 1 --executor-memory 512m \
  /opt/medical-care-platform/spark_jobs/health_analysis.py
```

### 11.2 常见问题排查

| 问题 | 原因 | 解决方法 |
|---|---|---|
| `Connection refused` 连接 HDFS | NameNode 未启动 | `start-dfs.sh` |
| `Name node in safe mode` | HDFS 安全模式 | `hdfs dfsadmin -safemode leave` |
| Spark 提交作业卡住 | YARN 资源不足 | 减少 `--num-executors` 或增加 VM 内存 |
| `JAVA_HOME not set` | 环境变量未配置 | 检查 `~/.bashrc` 中的 `JAVA_HOME` |
| Windows 无法访问 HDFS Web UI | 防火墙未关闭 | `sudo ufw disable` |

### 11.3 一键启动所有服务

项目 `scripts/all_in_one.sh` 可一键启动所有组件：

```bash
ssh root@192.168.31.100
bash /opt/medical-care-platform/scripts/all_in_one.sh
```

---

## 附录：快速参考表

| 服务 | Web UI 地址 | 主要命令 |
|---|---|---|
| HDFS NameNode | `http://192.168.31.100:9870` | `start-dfs.sh` / `stop-dfs.sh` |
| YARN ResourceManager | `http://192.168.31.100:8088` | `start-yarn.sh` / `stop-yarn.sh` |
| Spark Master | `http://192.168.31.100:8080` | `$SPARK_HOME/sbin/start-master.sh` |
| Spark Worker | `http://192.168.31.100:8081` | `$SPARK_HOME/sbin/start-worker.sh` |
| HDFS CLI | - | `hdfs dfs -ls /` |
| Spark 提交作业 | - | `spark-submit --master yarn ...` |
