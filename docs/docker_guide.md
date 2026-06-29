# Docker 容器化完整指南

> 适用于：**智慧医养大数据公共服务平台** 的 Docker 容器化部署
> 目标：将**健康数据采集模块**和**分析服务模块**分别封装为独立镜像，实现环境隔离

---

## 目录

1. [前置准备](#一前置准备)
2. [容器化架构设计](#二容器化架构设计)
3. [健康数据采集模块容器](#三健康数据采集模块容器)
4. [分析服务模块容器](#四分析服务模块容器)
5. [docker-compose 编排](#五docker-compose-编排)
6. [构建与运行](#六构建与运行)
7. [验证与调试](#七验证与调试)
8. [知识点对应说明](#八知识点对应说明)

---

## 一、前置准备

### 1.1 安装 Docker Desktop（Windows）

1. 访问 https://www.docker.com/products/docker-desktop/
2. 下载 **Docker Desktop for Windows**
3. 安装时勾选 **WSL 2**（推荐）或 **Hyper-V**
4. 安装完成后启动 Docker Desktop
5. 验证安装成功：

```powershell
# 在 Windows PowerShell 中执行
docker --version
# 输出：Docker version 26.x.x, build xxxxx

docker compose version
# 输出：Docker Compose version v2.x.x
```

### 1.2 配置 Docker 镜像加速（国内推荐）

```powershell
# 右键 Docker Desktop 托盘图标 → Settings → Docker Engine
# 修改配置，加入镜像加速器：

{
  "registry-mirrors": [
    "https://docker.mirrors.ustc.edu.cn",
    "https://hub-mirror.c.163.com",
    "https://mirror.baidubce.com"
  ]
}
```

点击 **Apply & Restart** 生效。

---

## 二、容器化架构设计

### 2.1 服务拆分

```
┌─────────────────────────────────────────────────────────┐
│                    Docker Compose 编排                    │
│                                                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────┐   │
│  │   crawler     │  │   analyzer   │  │  mysql   │   │
│  │   爬虫服务    │  │   分析服务    │  │  数据库   │   │
│  │  (端口 8001) │  │  (端口 5000) │  │ (端口  )│   │
│  └──────┬───────┘  └──────┬───────┘  └────┬─────┘   │
│         │                   │                  │         │
│         └───────────────────┼──────────────────┘         │
│                             │                              │
│                    ┌────────▼────────┐                     │
│                    │   shared volume │                     │
│                    │  (数据持久化)   │                     │
│                    └─────────────────┘                     │
└─────────────────────────────────────────────────────────┘
```

### 2.2 各容器说明

| 容器名 | 对应模块 | 功能 | 暴露端口 |
|---|---|---|---|
| `mysql` | 数据库 | 存储老人信息、健康数据、知识库文章 | `3306` |
| `crawler` | `data_collection/` | 定时爬取健康资讯，存入数据库 | `8001`（管理端口） |
| `analyzer` | `routes/` + `ml_models/` | Flask Web 服务，提供所有页面和 API | `5000` |
| `redis`（可选） | 缓存层 | Flask-Caching 缓存加速 | `6379` |

---

## 三、健康数据采集模块容器

### 3.1 创建目录结构

在项目根目录手动创建以下结构：

```
medical-care-platform/
├── docker/
│   ├── crawler/
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   └── run.sh
│   └── analyzer/
│       ├── Dockerfile
│       ├── requirements.txt
│       └── run.sh
└── docker-compose.yml   ← 放在项目根目录
```

### 3.2 编写爬虫服务 Dockerfile

**文件：`docker/crawler/Dockerfile`**

```dockerfile
# === 健康数据采集模块 Dockerfile ===
# 基础镜像：Python 3.11 轻量版
FROM python:3.11-slim-bookworm

# 设置工作目录
WORKDIR /app

# 设置环境变量（避免 Python 输出缓冲）
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# 安装系统依赖（用于 lxml 和 curl 健康检查）
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libxml2-dev \
    libxslt1-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件并安装 Python 包
COPY docker/crawler/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt \
    -i https://pypi.tuna.tsinghua.edu.cn/simple

# 复制项目代码
COPY . /app/

# 创建数据目录
RUN mkdir -p /app/logs /app/data_cache

# 暴露管理端口（可选，用于触发爬取）
EXPOSE 8001

# 启动命令：定时爬取 + 提供触发接口
# 使用 gunicorn 运行一个简单的触发 API
CMD ["sh", "docker/crawler/run.sh"]
```

**文件：`docker/crawler/requirements.txt`**

```txt
# 健康数据采集模块依赖
Flask==3.0.3
requests==2.32.3
beautifulsoup4==4.12.3
lxml==5.2.2
python-dotenv==1.0.1
PyMySQL==1.1.1
Flask-SQLAlchemy==3.1.1
schedule==1.2.0    # 定时任务
gunicorn==22.0.0   # WSGI 服务器
```

**文件：`docker/crawler/run.sh`**

```bash
#!/bin/bash
set -e

echo ">>> 健康数据采集模块启动中..."

# 等待 MySQL 就绪
echo ">>> 等待 MySQL 就绪..."
while ! python3 -c "import pymysql; pymysql.connect(host='mysql', user='root', password='medical_care_2024', database='medical_care_db').close(); print('MySQL OK')" 2>/dev/null; do
  echo "   MySQL 未就绪，等待 3 秒..."
  sleep 3
done

# 初始化数据库表（如需要）
python3 -c "
from app_factory import create_app
from models.models import db
app = create_app('production')
with app.app_context():
    db.create_all()
    print('数据库表已就绪')
"

# 启动爬取触发 API（gunicorn）
echo ">>> 启动爬取管理 API（端口 8001）..."
gunicorn -w 2 -b 0.0.0.0:8001 docker.crawler_app:app &

# 启动定时爬取（每小时执行一次）
echo ">>> 启动定时爬取任务..."
python3 docker/crawler_scheduler.py
```

**文件：`docker/crawler_app.py`**（放在项目根目录，提供 HTTP 触发接口）

```python
"""
爬虫管理 API - 提供 HTTP 接口触发爬取
运行在 crawler 容器内，端口 80
"""
from flask import Flask, jsonify, request
import subprocess
import sys
import os

app = Flask(__name__)

@app.route('/health')
def health():
    """健康检查"""
    return jsonify({'status': 'ok', 'service': 'crawler'})

@app.route('/api/crawl', methods=['POST'])
def trigger_crawl():
    """触发爬取任务"""
    try:
        max_articles = request.json.get('max_articles', 6) if request.is_json else 6
        # 调用真实爬虫
        from data_collection.health_crawler import run_knowledge_crawl
        articles = run_knowledge_crawl(save_to_db=True, use_real=True, max_articles=max_articles)
        return jsonify({
            'status': 'success',
            'crawled': len(articles),
            'articles': [{'title': a['title'], 'category': a['category']} for a in articles]
        })
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/crawl/status')
def crawl_status():
    """查看爬取状态"""
    from models.models import KnowledgeArticle
    from app_factory import create_app
    app_inner = create_app('production')
    with app_inner.app_context():
        total = KnowledgeArticle.query.count()
        return jsonify({'total_articles': total})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8001)
```

**文件：`docker/crawler_scheduler.py`**（放在项目根目录，定时任务）

```python
"""
爬虫定时调度器 - 每小时自动爬取最新健康文章
"""
import time
import schedule
import sys
import os

# 将项目根目录加入 sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def do_crawl():
    """执行爬取任务"""
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] 开始定时爬取...")
    try:
        from data_collection.health_crawler import run_knowledge_crawl
        articles = run_knowledge_crawl(save_to_db=True, use_real=True, max_articles=4)
        print(f"  爬取完成，新增 {len(articles)} 篇文章")
    except Exception as e:
        print(f"  爬取失败：{e}")

if __name__ == '__main__':
    # 启动后立即执行一次
    do_crawl()

    # 每小时执行一次
    schedule.every().hour.do(do_crawl)

    print("定时爬取调度器已启动（每小时执行一次）")
    while True:
        schedule.run_pending()
        time.sleep(60)
```

---

## 四、分析服务模块容器

### 4.1 编写分析服务 Dockerfile

**文件：`docker/analyzer/Dockerfile`**

```dockerfile
# === 分析服务模块 Dockerfile ===
FROM python:3.11-slim-bookworm

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# 安装系统依赖（matplotlib 需要）
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    libpq-dev \
    curl \
    fonts-wqy-zenhei \  # 中文字体（matplotlib 图表显示中文）
    && rm -rf /var/lib/apt/lists/*

# 安装 Python 依赖
COPY docker/analyzer/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt \
    -i https://pypi.tuna.tsinghua.edu.cn/simple

# 复制项目代码
COPY . /app/

# 创建必要目录
RUN mkdir -p /app/logs /app/instance

# 暴露 Web 端口
EXPOSE 5000

# 启动命令：gunicorn 运行 Flask 应用
CMD ["sh", "docker/analyzer/run.sh"]
```

**文件：`docker/analyzer/requirements.txt`**

```txt
# 分析服务模块依赖（Web + ML）
Flask==3.0.3
Flask-SQLAlchemy==3.1.1
Flask-Login==0.6.3
Flask-Caching==2.3.0
Flask-Cors==4.0.1
Werkzeug==3.0.3
Jinja2==3.1.4
python-dotenv==1.0.1
PyMySQL==1.1.1

# 数据处理与 ML
pandas==2.2.2
numpy==1.26.4
scikit-learn==1.5.0
matplotlib==3.9.0
seaborn==0.13.2
joblib==1.4.2
shap==0.45.1

# 数据采集（分析服务也可能需要触发爬取）
requests==2.32.3
beautifulsoup4==4.12.3

# 生产部署
gunicorn==22.0.0
```

**文件：`docker/analyzer/run.sh`**

```bash
#!/bin/bash
set -e

echo ">>> 分析服务模块启动中..."

# 等待 MySQL 就绪
echo ">>> 等待 MySQL 就绪..."
while ! python3 -c "import pymysql; pymysql.connect(host='mysql', user='root', password='medical_care_2024', database='medical_care_db').close(); print('MySQL OK')" 2>/dev/null; do
  echo "   MySQL 未就绪，等待 3 秒..."
  sleep 3
done

# 初始化数据库
echo ">>> 初始化数据库..."
python3 -c "
from app_factory import create_app
from models.models import db
app = create_app('production')
with app.app_context():
    db.create_all()
    print('数据库表已就绪')
"

# 启动 Flask 应用（gunicorn，4  workers）
echo ">>> 启动分析服务（端口 5000）..."
gunicorn -w 4 -b 0.0.0.0:5000 "app:app" \
  --access-logfile - \
  --error-logfile - \
  --log-level info
```

---

## 五、docker-compose 编排

**文件：`docker-compose.yml`**（放在项目**根目录**）

```yaml
version: '3.8'

services:
  # === MySQL 数据库 ===
  mysql:
    image: mysql:8.0
    container_name: medical-mysql
    restart: unless-stopped
    environment:
      MYSQL_ROOT_PASSWORD: medical_care_2024
      MYSQL_DATABASE: medical_care_db
      MYSQL_CHARACTER_SET_SERVER: utf8mb4
      MYSQL_COLLATION_SERVER: utf8mb4_unicode_ci
    ports:
      - "3306:3306"
    volumes:
      - mysql_data:/var/lib/mysql
      - ./deploy/mysql_init.sql:/docker-entrypoint-initdb.d/init.sql   # 如有初始化 SQL
    networks:
      - medical-network
    healthcheck:
      test: ["CMD", "mysqladmin", "ping", "-h", "localhost"]
      timeout: 20s
      retries: 10

  # === 健康数据采集模块 ===
  crawler:
    build:
      context: .
      dockerfile: docker/crawler/Dockerfile
    container_name: medical-crawler
    restart: unless-stopped
    depends_on:
      mysql:
        condition: service_healthy
    environment:
      - FLASK_ENV=production
      - DATABASE_URL=mysql+pymysql://root:medical_care_2024@mysql:3306/medical_care_db?charset=utf8mb4
      - CRAWL_INTERVAL=3600
    ports:
      - "8001:8001"   # 爬取管理 API
    volumes:
      - ./logs:/app/logs           # 日志持久化
      - ./data_cache:/app/data_cache  # 爬取缓存
    networks:
      - medical-network

  # === 分析服务模块 ===
  analyzer:
    build:
      context: .
      dockerfile: docker/analyzer/Dockerfile
    container_name: medical-analyzer
    restart: unless-stopped
    depends_on:
      mysql:
        condition: service_healthy
      crawler:
        condition: service_started
    environment:
      - FLASK_ENV=production
      - DATABASE_URL=mysql+pymysql://root:medical_care_2024@mysql:3306/medical_care_db?charset=utf8mb4
      - VM_HOST=mysql   # 容器内用服务名代替 IP
    ports:
      - "5000:5000"   # Flask Web 服务
    volumes:
      - ./logs:/app/logs
      - ./instance:/app/instance   # SQLite（如仍用 SQLite）
    networks:
      - medical-network

  # === Redis 缓存（可选，Flask-Caching 使用）===
  redis:
    image: redis:7-alpine
    container_name: medical-redis
    restart: unless-stopped
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data
    networks:
      - medical-network

networks:
  medical-network:
    driver: bridge

volumes:
  mysql_data:
  redis_data:
```

---

## 六、构建与运行

### 6.1 手动创建文件清单

在 Windows 文件资源管理器中，进入 `C:\Users\邹雪蕊\Desktop\medical-care-platform\`，手动创建以下目录和文件：

```
medical-care-platform\
├── docker\
│   ├── crawler\
│   │   ├── Dockerfile          ← 复制第三节内容
│   │   ├── requirements.txt     ← 复制第三节内容
│   │   └── run.sh              ← 复制第三节内容（需转Unix换行符）
│   └── analyzer\
│       ├── Dockerfile          ← 复制第四节内容
│       ├── requirements.txt     ← 复制第四节内容
│       └── run.sh              ← 复制第四节内容（需转Unix换行符）
├── docker-compose.yml          ← 复制第五节内容
├── docker_crawler_app.py      ← 复制第三节内容
└── docker_crawler_scheduler.py ← 复制第三节内容
```

> ⚠️ **注意**：`run.sh` 文件在 Windows 创建后需要转换为 Unix 换行符（LF），否则容器内无法执行。
> 解决方法：用 VS Code 打开 `.sh` 文件 → 右下角 `CRLF` → 点击改为 `LF` → 保存。

### 6.2 构建镜像

```powershell
cd C:\Users\邹雪蕊\Desktop\medical-care-platform

# 构建所有镜像（首次约需 5-10 分钟）
docker compose build

# 仅构建爬虫服务
docker compose build crawler

# 仅构建分析服务
docker compose build analyzer
```

### 6.3 启动所有服务

```powershell
# 前台启动（方便查看日志）
docker compose up

# 后台启动（推荐）
docker compose up -d

# 查看运行状态
docker compose ps
```

### 6.4 查看日志

```powershell
# 查看所有服务日志
docker compose logs -f

# 仅查看分析服务日志
docker compose logs -f analyzer

# 仅查看爬虫服务日志
docker compose logs -f crawler
```

### 6.5 停止服务

```powershell
# 停止并删除容器
docker compose down

# 停止并删除容器 + 删除数据卷（⚠️ 会丢失数据）
docker compose down -v
```

---

## 七、验证与调试

### 7.1 验证各服务正常运行

```powershell
# 查看容器状态
docker compose ps
# 所有服务 STATUS 应为 Up (healthy)

# 测试分析服务 Web 页面
curl http://localhost:5000/
# 或浏览器访问：http://localhost:5000

# 测试爬虫管理 API
curl http://localhost:8001/health
# 应返回：{"status":"ok","service":"crawler"}

# 手动触发爬取
curl -X POST http://localhost:8001/api/crawl -H "Content-Type: application/json" -d "{\"max_articles\":3}"
```

### 7.2 进入容器内部调试

```powershell
# 进入分析服务容器
docker compose exec analyzer bash

# 进入爬虫服务容器
docker compose exec crawler bash

# 进入 MySQL 容器
docker compose exec mysql mysql -u root -p
# 密码：medical_care_2024

# 在容器内查看数据库
USE medical_care_db;
SHOW TABLES;
SELECT COUNT(*) FROM knowledge_article;
```

### 7.3 常见问题排查

| 问题 | 原因 | 解决方法 |
|---|---|---|
| `ModuleNotFoundError` | 依赖未安装完整 | 检查 `requirements.txt`，重新 `docker compose build` |
| 中文乱码（matplotlib） | 容器内无中文字体 | Dockerfile 中安装 `fonts-wqy-zenhei` |
| MySQL 连接失败 | MySQL 尚未就绪 | 用 `healthcheck` 等待，或手动延迟启动 |
| 端口冲突 | 主机端口被占用 | 修改 `docker-compose.yml` 中的端口映射 |
| `run.sh` 无法执行 | Windows 换行符问题 | 转换为 Unix LF 格式 |

---

## 八、知识点对应说明

### Docker 容器化与课程知识点的关系

| 容器化操作 | 对应知识点 | 说明 |
|---|---|---|
| 爬虫服务独立容器 | 知识点 3：Python 数据采集 | 爬虫模块环境隔离，不依赖主机 Python |
| 分析服务独立容器 | 知识点 5：Flask 可视化 | Web 服务容器化部署 |
| MySQL 容器 | 知识点 1：MySQL 结构化存储 | 数据库与服务分离 |
| `docker-compose.yml` | 知识点 7：Linux 基础 | 多容器编排，YAML 配置管理 |
| 镜像构建过程 | 知识点 7：Linux 基础 | Dockerfile 即自动化运维脚本 |

### 提交作业时的说明要点

在实验报告/课程设计文档中，需说明：

1. **为什么需要容器化**：环境隔离、依赖管理、方便部署
2. **两个模块的职责**：爬虫服务（数据采集）+ 分析服务（Web + ML）
3. **容器通信方式**：通过 Docker 自定义网络（`medical-network`）用服务名互访
4. **数据持久化**：`volumes` 挂载，容器删除后数据不丢失

---

## 附录：快速命令参考

```powershell
# 完整重启
docker compose down && docker compose up -d

# 重新构建并启动（代码修改后）
docker compose up -d --build

# 查看某个容器的环境变量
docker compose exec analyzer env

# 在容器内执行 Python 命令
docker compose exec analyzer python3 -c "from app_factory import create_app; print('OK')"

# 查看容器资源占用
docker stats

# 清理无用镜像和容器
docker system prune -a
```
