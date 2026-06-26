# 智慧医养大数据公共服务平台

> 案例二：智慧医养大数据公共服务平台
> 难易系数：★★★ | 19天大数据商业项目综合实训

## 项目简介

面向社区/居家养老场景的医养大数据公共服务平台，覆盖 **9 大大数据技术知识点**，打通"数据采集 → 存储 → 处理 → 分析 → 展示"全链路。

### 核心特性

- **老人健康档案管理**：60+ 老人，~1800 条健康记录，~600 条预警
- **多维数据可视化**：7 种 ECharts 图表（折线/饼图/柱状/热力/散点/雷达/仪表盘）
- **慢病风险预测**：RandomForest + GBDT + PyTorch MLP 三种模型融合
- **健康聚类分析**：KMeans 4 群体划分
- **大数据离线分析**：Spark RDD/DataFrame/MLlib + Hadoop MapReduce
- **多端日志采集**：Flume HTTP Source + Spooling Directory Source
- **多源数据存储**：MySQL（结构化）+ HDFS（文件）+ MongoDB（非结构化）
- **一键 Docker 部署**：docker-compose 编排 8 个服务

### 技术栈

| 知识点 | 技术 | 落地模块 |
|-------|------|---------|
| 1. MySQL 关系数据库 | SQLAlchemy ORM | 8 张核心表 |
| 2. Flask 可视化 | Flask + Jinja2 | Web 端 |
| 3. Python 数据采集 | requests + BeautifulSoup4 + Scrapy | `data_collection/` |
| 4. Pandas 数据处理 | pandas | `data_processing/` |
| 5. ECharts 可视化 | ECharts 5 | `templates/` |
| 6. Python 数据挖掘 | Scikit-learn + PyTorch | `ml_models/` |
| 7. Linux 环境 | Linux VM | `deploy/` |
| 8. HDFS 存储 | WebHDFS REST | `utils/hdfs_utils.py` |
| 9. Spark RDD/DataFrame | PySpark | `spark_jobs/` |

---

## 项目结构

```
medical-care-platform/
├── app.py                      # 入口
├── app_factory.py              # 应用工厂 + 日志 + 错误处理 + Swagger
├── config.py                   # 多环境配置 + .env 加载
├── init_db.py                  # 初始化数据库 + 模拟数据
├── models/
│   └── models.py               # 8张ORM表
├── routes/                     # 蓝图路由（按职责拆分）
│   ├── __init__.py             # 统一注册
│   ├── auth.py                 # 登录/登出
│   ├── dashboard.py            # 主仪表盘
│   ├── elderly.py              # 老人管理
│   ├── warnings.py             # 健康预警
│   ├── analysis.py             # 数据分析
│   ├── knowledge.py            # 健康知识库
│   └── api.py                  # JSON API（带缓存）
├── data_collection/            # 数据采集
│   └── health_crawler.py
├── data_processing/            # 数据处理
│   └── health_processor.py     # 含 Excel/PDF 导出
├── ml_models/                  # 机器学习
│   ├── health_predictor.py     # RF + GBDT + SHAP
│   └── pytorch_predictor.py    # PyTorch MLP
├── spark_jobs/                 # Spark 离线分析
│   └── health_analysis.py      # 4 个 Spark 作业
├── mapreduce/                  # MapReduce
│   └── annual_health_report.py # 年报 + 词频
├── utils/                      # 工具类
│   ├── hdfs_utils.py
│   ├── mongo_utils.py
│   ├── flume_logger.py
│   └── cache.py                # Redis 缓存封装
├── templates/                  # Jinja2 模板
├── static/                     # CSS/JS/图片
├── tests/                      # pytest 测试
│   ├── conftest.py
│   ├── test_models.py
│   ├── test_routes_api.py
│   ├── test_health_predictor.py
│   └── test_utils.py
├── docs/                       # 文档
│   └── API.md
├── spark_output/               # Spark 作业输出
├── ml_models/saved_models/     # 训练好的模型
├── scripts/                    # 启动脚本
├── deploy/                     # Linux VM 部署
├── flume/                      # Flume 配置
├── Dockerfile
├── docker-compose.yml
├── pytest.ini
├── .flake8
├── .env.example
└── requirements.txt
```

---

## 快速启动

### 方式一：本地开发（推荐先用这个验证）

```bash
# 1. 创建虚拟环境
python -m venv venv
source venv/bin/activate     # Linux/Mac
# venv\Scripts\activate      # Windows

# 2. 安装依赖
pip install -r requirements.txt

# 3. 复制环境变量模板
cp .env.example .env

# 4. 初始化数据库
python init_db.py

# 5. 启动应用
python app.py
# 访问 http://127.0.0.1:5000
# 账号 admin / admin123
```

### 方式二：Docker 一键部署

```bash
docker-compose up -d
# Web 访问 http://127.0.0.1:5000
# Swagger 文档 http://127.0.0.1:5000/apidocs/
```

### 方式三：Linux VM 全栈部署

参见 `deploy/vm_setup.sh`，将自动部署 Flask + HDFS + Spark + Flume 全套服务。

---

## 测试

```bash
# 运行所有测试
pytest

# 查看覆盖率
pytest --cov=. --cov-report=html
# 打开 htmlcov/index.html

# 代码质量检查
flake8 .
```

---

## API 文档

- **Swagger UI**：启动应用后访问 `http://127.0.0.1:5000/apidocs/`
- **Markdown 文档**：[docs/API.md](docs/API.md)

---

## 大数据组件运行

### Spark 离线分析

```bash
# 4 个作业
bash scripts/run_spark_jobs.sh
# 产物输出到 spark_output/
```

### MapReduce 词频统计

```bash
# 上传到 VM 后执行
bash scripts/run_mapreduce.sh
```

### Flume 日志采集

```bash
bash scripts/start_flume.sh
```

### HDFS 初始化

```bash
bash scripts/init_hdfs.sh
```

---

## 项目亮点

1. **9 大知识点全覆盖**：从 MySQL 到 Spark 完整链路
2. **多模型融合预测**：RandomForest + GBDT + PyTorch MLP 集成
3. **SHAP 可解释性**：用 SHAP 值解释"为什么这个老人被预测为高风险"
4. **PDF 报告导出**：个人健康报告一键 PDF 下载
5. **多源异构存储**：MySQL + HDFS + MongoDB 三位一体
6. **Redis 缓存加速**：仪表盘/图表 API 全部带缓存
7. **完整 CI/CD**：GitHub Actions 跑 pytest + flake8
8. **Swagger API 文档**：交互式接口调试
9. **统一错误处理 + 滚动日志**：生产级应用规范
10. **Docker 容器化编排**：8 个服务一键拉起

---

## 团队分工

| 成员 | 负责模块 | 贡献 |
|------|---------|------|
| _成员A_ | 数据采集 + Flume | _说明_ |
| _成员B_ | 数据处理 + MapReduce | _说明_ |
| _成员C_ | ML 模型 + Spark | _说明_ |
| _成员D_ | Flask + 前端可视化 | _说明_ |
| _成员E_ | 数据库 + 部署 | _说明_ |

> 注：实际填写团队分工，作为考核依据。

---

## 许可

湖北工业大学 · 大数据商业项目综合实训 · 案例二
