# =============================================================
# 智慧医养大数据公共服务平台 - Dockerfile
# 构建 Web 服务镜像（Flask + 机器学习模块）
# =============================================================
# 构建命令:
#   docker build -t medical-care-platform:latest .
#
# 运行命令（单容器）:
#   docker run -d -p 5000:5000 \
#     -e FLASK_ENV=production \
#     -v $(pwd)/instance:/app/instance \
#     medical-care-platform:latest
# =============================================================

# ── 基础镜像：Python 3.10 精简版 ──────────────────────────────
FROM python:3.10-slim

# ── 维护者信息 ────────────────────────────────────────────────
LABEL maintainer="medical-care-platform"
LABEL description="智慧医养大数据公共服务平台 - Flask Web 服务"
LABEL version="1.0.0"

# ── 设置工作目录 ──────────────────────────────────────────────
WORKDIR /app

# ── 设置环境变量 ──────────────────────────────────────────────
ENV FLASK_APP=app.py
ENV FLASK_ENV=production
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV TZ=Asia/Shanghai
ENV PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple

# ── 安装系统依赖 ──────────────────────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    curl \
    tzdata \
    libglib2.0-0 \
    && ln -snf /usr/share/zoneinfo/$TZ /etc/localtime \
    && echo $TZ > /etc/timezone \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# ── 安装 Python 依赖（先复制 requirements.txt 利用 Docker 缓存）──
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir gunicorn==22.0.0

# ── 复制项目代码 ──────────────────────────────────────────────
COPY . .

# ── 创建必要目录 ──────────────────────────────────────────────
RUN mkdir -p /app/instance \
             /app/static/uploads \
             /app/logs \
             /app/ml_models/saved_models \
             /app/spark_output

# ── 初始化数据库和 ML 模型（构建时预生成）────────────────────
RUN python init_db.py && \
    python ml_models/health_predictor.py && \
    python ml_models/pytorch_predictor.py || true

# ── 暴露端口 ──────────────────────────────────────────────────
EXPOSE 5000

# ── 健康检查 ──────────────────────────────────────────────────
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:5000/health || exit 1

# ── 启动命令（Gunicorn 生产服务器）───────────────────────────
# workers = CPU核数 × 2 + 1（4核机器建议 9 个 worker）
CMD ["gunicorn", \
     "--bind", "0.0.0.0:5000", \
     "--workers", "4", \
     "--worker-class", "sync", \
     "--worker-connections", "1000", \
     "--timeout", "120", \
     "--keepalive", "5", \
     "--max-requests", "1000", \
     "--max-requests-jitter", "100", \
     "--access-logfile", "/app/logs/access.log", \
     "--error-logfile", "/app/logs/error.log", \
     "--log-level", "info", \
     "app:app"]
