# 本地与虚拟机操作指南

> 智慧医养大数据公共服务平台 — 双环境完整操作手册
>
> 架构：**Windows (PyCharm 开发) → Flask Web + SQLite**
>       **Docker Desktop (可选) → MySQL / MongoDB / Redis**
>       **Linux VM (192.168.31.100) → Hadoop HDFS + Spark + Flume + MapReduce**

---

## 一、架构全景图

```
┌─────────────────────────────────────────────────────────────────┐
│  Windows 宿主机 (PyCharm)                                        │
│  ┌─────────────────┐  ┌──────────────────────────────────────┐  │
│  │  Flask Web       │  │  Docker Desktop (可选)               │  │
│  │  :5000           │  │  ┌────────┐ ┌────────┐ ┌────────┐  │  │
│  │  SQLite (开发)   │  │  │ MySQL  │ │ MongoDB│ │ Redis  │  │  │
│  │  Waitress WSGI   │  │  │ :3306  │ │ :27017 │ │ :6379  │  │  │
│  └────────┬─────────┘  │  └────────┘ └────────┘ └────────┘  │  │
│           │              └──────────────────────────────────────┘  │
│           │  HTTP / WebHDFS / Spark协议                             │
└───────────┼───────────────────────────────────────────────────────┘
            │
┌───────────┼───────────────────────────────────────────────────────┐
│  Linux VM (192.168.31.100)                                        │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────┐     │
│  │  Hadoop  │  │  Spark   │  │  Flume   │  │  MapReduce   │     │
│  │  HDFS    │  │  :7077   │  │  :44444  │  │  Streaming   │     │
│  │  :9000   │  │  :8080   │  │          │  │              │     │
│  │  :9870   │  │          │  │          │  │              │     │
│  └──────────┘  └──────────┘  └──────────┘  └──────────────┘     │
└──────────────────────────────────────────────────────────────────┘
```

---

## 二、本地开发（Windows / PyCharm）

### 2.1 日常启动

```powershell
# 1. 进入项目目录
cd D:\code\实习实践\实践代码\medical-care-platform

# 2. 启动 Flask
python app.py

# 浏览器打开
# http://127.0.0.1:5000
# 账号: admin / admin123
```

### 2.2 首次初始化（只在第一次运行前执行）

```powershell
# 1. 安装依赖
pip install -r requirements.txt

# 2. 初始化数据库 + 生成模拟数据
python init_db.py

# 3. 训练 ML 模型
python ml_models\health_predictor.py
python ml_models\pytorch_predictor.py

# 4. 启动
python app.py
```

### 2.3 数据库说明

| 环境 | 数据库 | 路径 | 何时用 |
|------|--------|------|--------|
| 开发 (默认) | SQLite | `instance\medical_care_dev.db` | 日常开发，无需额外安装 |
| 生产 | MySQL | Docker 提供 | 需要 Docker 运行 |

`.env` 文件中 `FLASK_ENV=development` 即自动使用 SQLite，无需操心。

### 2.4 Docker 数据库（可选，性能更好）

有 Docker Desktop 时可以用 MySQL/MongoDB/Redis 替代 SQLite：

```powershell
# 启动核心服务（Web + MySQL + MongoDB + Redis）
cd D:\code\实习实践\实践代码\medical-care-platform
docker-compose up -d web mysql mongo redis

# 查看状态
docker-compose ps

# 停止
docker-compose down
```

> 注意：Docker 的 web 容器默认用 Gunicorn 启动（生产模式），本地开发直接用 `python app.py` 即可。

---

## 三、Linux VM 操作

> VM 地址: `192.168.31.100`，所有大数据组件部署在 `/opt/medical-care-platform/`

### 3.1 前置条件

确保 VM 满足以下条件：
- Hadoop HDFS + YARN 已启动（`start-all.sh`）
- VM 可 ping 通（`ping 192.168.31.100`）
- SSH 可用（端口 22）

### 3.2 VM 端一键初始化（首次部署）

在 **VM 终端** 执行（以 root 用户）：

```bash
# 1. 进入项目目录（在 VM 上）
cd /opt/medical-care-platform

# 2. 运行初始化脚本
#    - 检查 Hadoop/Spark 状态
#    - 安装 Python 依赖
#    - 启动 Spark Master + Worker
#    - 创建 HDFS 目录
#    - 生成 Flume 配置
bash deploy/vm_setup.sh
```

### 3.3 Windows → VM 代码同步

每次本地修改了 Spark/MapReduce/Flume 代码后，同步到 VM：

**方式一：双击 bat 脚本**

在 Windows 资源管理器中双击 `deploy\sync_to_vm.bat`

**方式二：终端手动执行**

```powershell
cd D:\code\实习实践\实践代码\medical-care-platform

scp spark_jobs\health_analysis.py root@192.168.31.100:/opt/medical-care-platform/spark_jobs/
scp mapreduce\annual_health_report.py root@192.168.31.100:/opt/medical-care-platform/mapreduce/
scp flume\medical_care_flume.conf root@192.168.31.100:/opt/medical-care-platform/flume/
scp ml_models\pytorch_predictor.py root@192.168.31.100:/opt/medical-care-platform/ml_models/
```

### 3.4 启动大数据组件

SSH 到 VM：

```bash
ssh root@192.168.31.100
cd /opt/medical-care-platform
```

然后按需启动：

| 组件 | 命令 | 耗时 |
|------|------|------|
| **全套启动** | `bash scripts/all_in_one.sh` | ~5分钟 |
| 仅 HDFS 初始化 | `bash scripts/init_hdfs.sh` | 30秒 |
| 仅 Spark 分析 | `bash scripts/run_spark_jobs.sh` | ~2分钟 |
| 仅 Flume 采集 | `bash scripts/start_flume.sh` | 10秒 |
| 仅 MapReduce | `bash scripts/run_mapreduce.sh` | ~1分钟 |
| 仅 PyTorch 训练 | `bash scripts/train_pytorch.sh` | ~1分钟 |
| 仅爬虫 | `bash scripts/run_scrapy.sh` | ~30秒 |

### 3.5 VM 关键管理页面

| 服务 | 访问地址 |
|------|---------|
| HDFS NameNode Web UI | http://192.168.31.100:9870 |
| YARN ResourceManager | http://192.168.31.100:8088 |
| Spark Master UI | http://192.168.31.100:8080 |

---

## 四、日常开发工作流

### 场景 1：只开发 Flask 页面/路由（不涉及大数据）

```powershell
# PyCharm 终端
python app.py

# 浏览器 http://127.0.0.1:5000
# 改模板 → 手动重启 Flask（DEBUG=False 时不自动重载）
```

### 场景 2：需要跑 Spark 分析

```powershell
# 1. 本地改 spark_jobs/health_analysis.py
# 2. 同步到 VM
deploy\sync_to_vm.bat

# 3. SSH 到 VM 运行
ssh root@192.168.31.100 "cd /opt/medical-care-platform && bash scripts/run_spark_jobs.sh"

# 4. 结果在 spark_output/ 目录
```

### 场景 3：需要采集日志（Flume）

```powershell
# 启动 Flume（VM 上）
ssh root@192.168.31.100 "cd /opt/medical-care-platform && bash scripts/start_flume.sh"

# 本地 Flask 会通过 WebHDFS 读写 HDFS 上的日志
```

### 场景 4：完整端到端测试

```powershell
# 1. 本地启动 Flask
python app.py

# 2. VM 启动全套大数据组件
ssh root@192.168.31.100 "cd /opt/medical-care-platform && bash scripts/all_in_one.sh"

# 3. 访问 http://127.0.0.1:5000 查看仪表盘/分析页面
# 仪表盘、AI分析、调度等页面的数据来自本地 SQLite
# Spark/MapReduce/Flume 产出在 VM 的 spark_output/ 和 HDFS 中
```

---

## 五、常用排查命令

### 本地问题

```powershell
# 检查端口占用
netstat -ano | findstr 5000

# 重新初始化数据库（丢数据！）
del instance\medical_care_dev.db
python init_db.py

# 查看 Flask 日志
type logs\app.log
```

### VM 问题

```bash
# SSH 到 VM 后
# 检查 Hadoop 状态
jps

# 检查 HDFS
hdfs dfs -ls /user/medical_care

# 检查 Spark Master
curl http://localhost:8080

# 查看脚本日志
tail -100 /opt/medical-care-platform/logs/*.log
```

---

## 六、快速参考卡

### 最少命令集（日常只用这几个）

```powershell
# Windows 本地启动
python app.py

# VM 全套大数据
ssh root@192.168.31.100 "bash /opt/medical-care-platform/scripts/all_in_one.sh"

# 代码同步到 VM
deploy\sync_to_vm.bat

# Docker 数据库（需要时）
docker-compose up -d mysql mongo redis
```

### 环境变量一览（.env）

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `FLASK_ENV` | development | 开发模式=SQLite |
| `VM_HOST` | 192.168.31.100 | 虚拟机IP |
| `HDFS_HOST` | 192.168.31.100 | HDFS地址 |
| `SPARK_MASTER` | spark://hadoop01:7077 | Spark集群 |
| `FLUME_HOST` | 192.168.31.100 | Flume地址 |
| `MONGO_URI` | localhost:27017 | MongoDB |
| `REDIS_HOST` | localhost | Redis |
