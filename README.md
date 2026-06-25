# 智慧医养大数据公共服务平台

> 难易系数 ★★★ | 覆盖9大核心知识点

## 项目简介

本项目基于物联网技术的智慧医养大数据公共服务平台，采用大数据、人工智能、云计算等新一代信息技术，为适龄老人提供专业、高效、便捷的健康养老服务。

---

## 技术栈与知识点覆盖

| # | 知识点 | 实现文件 | 技术要点 |
|---|-------|---------|---------|
| 1 | **MySQL结构化数据存储** | `models/models.py` + `init_db.py` | SQLAlchemy ORM，8张核心表，FK约束，索引优化 |
| 2 | **Flask可视化（Jinja2）** | `app.py` + `templates/` | 蓝图路由，上下文处理器，模板继承，分页 |
| 3 | **Python数据采集（Requests/Scrapy）** | `data_collection/health_crawler.py` | Session会话，BeautifulSoup解析，重试机制，IoT RESTful对接 |
| 4 | **Pandas数据处理** | `data_processing/health_processor.py` | 清洗异常值，groupby聚合，resample时序，pivot分析，Excel导出 |
| 5 | **ECharts数据可视化** | `templates/dashboard.html`等 | 折线图/饼图/柱状图/散点图/雷达图/仪表盘，动态API数据绑定 |
| 6 | **Python数据挖掘** | `ml_models/health_predictor.py` | Random Forest + GBDT慢病预测，KMeans聚类，Pipeline，joblib持久化 |
| 7 | **Linux基础环境** | `spark_jobs/`, `README.md` | 环境变量配置，spark-submit，HDFS命令 |
| 8 | **HDFS分布式文件存储** | `utils/hdfs_utils.py` | WebHDFS REST API，文件上传/列目录，路径规范 |
| 9 | **Spark RDD & DataFrame** | `spark_jobs/health_analysis.py` | SparkSession，RDD map/filter/groupByKey/reduce，DataFrame agg，MLlib KMeans |

---

## 目录结构

```
medical-care-platform/
├── app.py                      # Flask 启动入口
├── app_factory.py              # 应用工厂（create_app）
├── config.py                   # 配置文件（SQLite/MySQL双模式）
├── init_db.py                  # 数据库初始化 & 样本数据填充
├── requirements.txt            # Python依赖
├── models/
│   ├── __init__.py
│   └── models.py               # 知识点1：SQLAlchemy ORM模型（8张表）
├── data_collection/
│   ├── __init__.py
│   └── health_crawler.py       # 知识点3：Requests/BS4爬虫 + Scrapy模板
├── data_processing/
│   ├── __init__.py
│   └── health_processor.py     # 知识点4：Pandas清洗/分析/导出
├── ml_models/
│   ├── __init__.py
│   └── health_predictor.py     # 知识点6：RF+GBDT预测 + KMeans聚类
├── spark_jobs/
│   └── health_analysis.py      # 知识点9：Spark RDD + DataFrame + MLlib
├── utils/
│   ├── __init__.py
│   └── hdfs_utils.py           # 知识点8：HDFS工具类（WebHDFS）
├── routes/
│   └── __init__.py             # 知识点2：Flask路由 + JSON API
├── templates/                  # 知识点2：Jinja2模板
│   ├── base.html               #   基础布局（侧边栏+顶栏）
│   ├── index.html              #   登录页
│   ├── dashboard.html          #   仪表盘（5种ECharts图表）
│   ├── elderly/
│   │   ├── list.html           #   老人档案列表
│   │   └── detail.html         #   老人档案详情（多折线+雷达图）
│   ├── health/
│   │   └── warnings.html       #   健康预警管理
│   ├── analysis/
│   │   └── index.html          #   AI分析中心（预测+聚类）
│   └── knowledge/
│       └── index.html          #   健康知识库
└── static/
    └── css/
        └── style.css
```

---

## 快速启动

### 第一步：安装依赖

```bash
pip install -r requirements.txt
```

### 第二步：初始化数据库（知识点1）

```bash
python init_db.py
```
输出：
```
✅ 数据库初始化完成！
  老人档案：60 条
  健康记录：约 1800 条
  健康预警：约 600 条
  知识文章：24 篇
  医疗机构：10 家
```

### 第三步：训练机器学习模型（知识点6）

```bash
python ml_models/health_predictor.py
```

### 第四步：启动 Flask 服务（知识点2）

```bash
python app.py
```
浏览器访问：`http://127.0.0.1:5000`

**演示账号：**
- 管理员：`admin` / `admin123`
- 医生：`doctor01` / `doctor123`

---

## 各模块独立运行

### 数据采集（知识点3）
```bash
python data_collection/health_crawler.py
```

### Pandas数据分析（知识点4）
```bash
python data_processing/health_processor.py
```

### Spark分布式计算（知识点9，需Java环境）
```bash
# 安装PySpark
pip install pyspark

# 本地模式运行
spark-submit --master local[*] spark_jobs/health_analysis.py

# 交互式选择作业（RDD/DataFrame/MLlib）
python spark_jobs/health_analysis.py
```

---

## 切换为 MySQL（知识点1生产环境）

```bash
# 1. 创建数据库
mysql -u root -p
CREATE DATABASE medical_care_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

# 2. 修改 config.py → ProductionConfig
SQLALCHEMY_DATABASE_URI = 'mysql+pymysql://root:密码@localhost:3306/medical_care_db?charset=utf8mb4'

# 3. 设置环境变量
export FLASK_ENV=production

# 4. 重新初始化
python init_db.py
```

---

## 功能截图说明

| 页面 | ECharts图表 |
|------|-------------|
| 仪表盘 | 折线图（健康趋势）+ 饼图（慢病分布）+ 渐变柱状图（年龄）+ 水平柱状图（预警类型）+ 迷你折线 |
| 老人档案详情 | 多系列折线图（生命体征）+ 雷达图（综合评分）|
| AI分析中心 | 仪表盘图（风险评分）+ 散点图（聚类结果）|

---

## 知识点对照说明

### 知识点7：Linux基础环境

```bash
# 系统环境配置
export JAVA_HOME=/usr/lib/jvm/java-11-openjdk-amd64
export HADOOP_HOME=/opt/hadoop
export SPARK_HOME=/opt/spark
export PATH=$PATH:$HADOOP_HOME/bin:$SPARK_HOME/bin

# HDFS基本操作
hdfs dfs -mkdir -p /user/medical_care/health_data
hdfs dfs -put data.csv /user/medical_care/health_data/
hdfs dfs -ls /user/medical_care/
hdfs dfs -cat /user/medical_care/health_data/data.csv | head -10

# 查看Hadoop状态
hdfs dfsadmin -report
```

---

## 开发规范

- 过程规范：CMMI3 + RUP（需求→分析→设计→实现→测试→部署）
- 版本管理：Git
- 分支规范：`main`（生产）、`develop`（开发）、`feature/*`（特性）

```bash
git init
git add .
git commit -m "feat: 初始化智慧医养平台项目结构"
git remote add origin <your-repo-url>
git push -u origin main
```
