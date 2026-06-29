#!/usr/bin/env python3
"""
Docker 文件自动创建脚本
运行后会在项目根目录下创建完整的 docker/ 目录和所有相关文件
使用方法：双击运行，或在项目根目录执行 python create_docker_files.py
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def write_file(relative_path: str, content: str):
    """写入文件，自动创建父目录"""
    full_path = os.path.join(BASE_DIR, relative_path)
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(content)
    print(f"  ✓ 已创建：{relative_path}")

def main():
    print("=" * 60)
    print("  Docker 容器化文件创建脚本")
    print("  目标目录：", BASE_DIR)
    print("=" * 60)

    # ------- docker/crawler/Dockerfile -------
    print("\n[1/9] 创建 docker/crawler/Dockerfile ...")
    write_file("docker/crawler/Dockerfile", """\
# === 健康数据采集模块 Dockerfile ===
FROM python:3.11-slim-bookworm

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \\
    gcc \\
    libxml2-dev \\
    libxslt1-dev \\
    curl \\
    && rm -rf /var/lib/apt/lists/*

COPY docker/crawler/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt \\
    -i https://pypi.tuna.tsinghua.edu.cn/simple

COPY . /app/

RUN mkdir -p /app/logs /app/data_cache

EXPOSE 8001

CMD ["sh", "docker/crawler/run.sh"]
""")

    # ------- docker/crawler/requirements.txt -------
    print("[2/9] 创建 docker/crawler/requirements.txt ...")
    write_file("docker/crawler/requirements.txt", """\
Flask==3.0.3
requests==2.32.3
beautifulsoup4==4.12.3
lxml==5.2.2
python-dotenv==1.0.1
PyMySQL==1.1.1
Flask-SQLAlchemy==3.1.1
schedule==1.2.0
gunicorn==22.0.0
""")

    # ------- docker/crawler/run.sh -------
    print("[3/9] 创建 docker/crawler/run.sh ...")
    write_file("docker/crawler/run.sh", """\
#!/bin/bash
set -e

echo ">>> 健康数据采集模块启动中..."

# 等待 MySQL 就绪
echo ">>> 等待 MySQL 就绪..."
while ! python3 -c "import pymysql; pymysql.connect(host='mysql', user='root', password='medical_care_2024', database='medical_care_db').close(); print('MySQL OK')" 2>/dev/null; do
  echo "   MySQL 未就绪，等待 3 秒..."
  sleep 3
done

# 初始化数据库表
python3 -c "
from app_factory import create_app
from models.models import db
app = create_app('production')
with app.app_context():
    db.create_all()
    print('数据库表已就绪')
"

# 启动爬取触发 API
echo ">>> 启动爬取管理 API（端口 8001）..."
gunicorn -w 2 -b 0.0.0.0:8001 docker_crawler_app:app &

# 启动定时爬取
echo ">>> 启动定时爬取任务..."
python3 docker_crawler_scheduler.py
""")

    # ------- docker/analyzer/Dockerfile -------
    print("[4/9] 创建 docker/analyzer/Dockerfile ...")
    write_file("docker/analyzer/Dockerfile", """\
# === 分析服务模块 Dockerfile ===
FROM python:3.11-slim-bookworm

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \\
    gcc \\
    g++ \\
    libpq-dev \\
    curl \\
    fonts-wqy-zenhei \\
    && rm -rf /var/lib/apt/lists/*

COPY docker/analyzer/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt \\
    -i https://pypi.tuna.tsinghua.edu.cn/simple

COPY . /app/

RUN mkdir -p /app/logs /app/instance

EXPOSE 5000

CMD ["sh", "docker/analyzer/run.sh"]
""")

    # ------- docker/analyzer/requirements.txt -------
    print("[5/9] 创建 docker/analyzer/requirements.txt ...")
    write_file("docker/analyzer/requirements.txt", """\
Flask==3.0.3
Flask-SQLAlchemy==3.1.1
Flask-Login==0.6.3
Flask-Caching==2.3.0
Flask-Cors==4.0.1
Werkzeug==3.0.3
Jinja2==3.1.4
python-dotenv==1.0.1
PyMySQL==1.1.1
pandas==2.2.2
numpy==1.26.4
scikit-learn==1.5.0
matplotlib==3.9.0
seaborn==0.13.2
joblib==1.4.2
shap==0.45.1
requests==2.32.3
beautifulsoup4==4.12.3
gunicorn==22.0.0
""")

    # ------- docker/analyzer/run.sh -------
    print("[6/9] 创建 docker/analyzer/run.sh ...")
    write_file("docker/analyzer/run.sh", """\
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

# 启动 Flask 应用
echo ">>> 启动分析服务（端口 5000）..."
gunicorn -w 4 -b 0.0.0.0:5000 "app:app" \\
  --access-logfile - \\
  --error-logfile - \\
  --log-level info
""")

    # ------- docker-compose.yml -------
    print("[7/9] 创建 docker-compose.yml ...")
    write_file("docker-compose.yml", """\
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
      - "8001:8001"
    volumes:
      - ./logs:/app/logs
      - ./data_cache:/app/data_cache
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
    environment:
      - FLASK_ENV=production
      - DATABASE_URL=mysql+pymysql://root:medical_care_2024@mysql:3306/medical_care_db?charset=utf8mb4
    ports:
      - "5000:5000"
    volumes:
      - ./logs:/app/logs
      - ./instance:/app/instance
    networks:
      - medical-network

  # === Redis 缓存 ===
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
""")

    # ------- docker_crawler_app.py -------
    print("[8/9] 创建 docker_crawler_app.py ...")
    write_file("docker_crawler_app.py", """\
\\\"\\\"\\\"
爬虫管理 API - 提供 HTTP 接口触发爬取
运行在 crawler 容器内，端口 8001
\\\"\\\"\\\"
from flask import Flask, jsonify, request
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

app = Flask(__name__)

@app.route('/health')
def health():
    \\\"\\\"\\\"健康检查\\\"\\\"\\\"
    return jsonify({'status': 'ok', 'service': 'crawler'})

@app.route('/api/crawl', methods=['POST'])
def trigger_crawl():
    \\\"\\\"\\\"触发爬取任务\\\"\\\"\\\"
    try:
        max_articles = request.json.get('max_articles', 6) if request.is_json else 6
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
    \\\"\\\"\\\"查看爬取状态\\\"\\\"\\\"
    try:
        from models.models import KnowledgeArticle
        from app_factory import create_app
        app_inner = create_app('production')
        with app_inner.app_context():
            total = KnowledgeArticle.query.count()
            return jsonify({'total_articles': total})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8001)
""")

    # ------- docker_crawler_scheduler.py -------
    print("[9/9] 创建 docker_crawler_scheduler.py ...")
    write_file("docker_crawler_scheduler.py", """\
\\\"\\\"\\\"
爬虫定时调度器 - 每小时自动爬取最新健康文章
\\\"\\\"\\\"
import time
import schedule
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def do_crawl():
    \\\"\\\"\\\"执行爬取任务\\\"\\\"\\\"
    print(f\\\"[{time.strftime('%Y-%m-%d %H:%M:%S')}] 开始定时爬取...\\\")
    try:
        from data_collection.health_crawler import run_knowledge_crawl
        articles = run_knowledge_crawl(save_to_db=True, use_real=True, max_articles=4)
        print(f\\\"  爬取完成，新增 {len(articles)} 篇文章\\\")
    except Exception as e:
        print(f\\\"  爬取失败：{e}\\\")

if __name__ == '__main__':
    do_crawl()
    schedule.every().hour.do(do_crawl())
    print(\\\"定时爬取调度器已启动（每小时执行一次）\\\")
    while True:
        schedule.run_pending()
        time.sleep(60)
""")

    print("\\n" + "=" * 60)
    print("  ✅ 所有文件创建完成！")
    print("=" * 60)
    print("\\n下一步操作：")
    print("  1. 检查 docker/ 目录是否已创建")
    print("  2. 确认 Docker Desktop 已启动")
    print("  3. 在项目根目录执行：docker compose build")
    print("  4. 构建完成后执行：docker compose up -d")
    print("\\n详细说明请查看：docs/docker_guide.md")
    input("\\n按回车键退出...")

if __name__ == '__main__':
    main()
