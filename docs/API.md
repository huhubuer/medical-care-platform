# API 接口文档

> 智慧医养大数据公共服务平台 - RESTful JSON API
> 基础URL: `http://127.0.0.1:5000/api`
> 所有接口均需登录（除 `/login`）— 通过 Flask-Login session 鉴权

## Swagger UI

启动应用后访问 `http://127.0.0.1:5000/apidocs/` 即可查看交互式 API 文档。

## 通用响应格式

成功响应：

```json
{
  "key": "value",
  ...
}
```

错误响应（统一格式）：

```json
{
  "error": "错误说明",
  "detail": "详细描述（可选）"
}
```

## 接口列表

### 1. 仪表盘统计

#### `GET /api/dashboard/stats`
返回仪表盘卡片数据（缓存60秒）

**响应示例：**
```json
{
  "total_elderly": 60,
  "warning_count": 12,
  "today_records": 35,
  "institution_count": 10
}
```

---

### 2. ECharts 图表数据

#### `GET /api/chart/disease-distribution`
慢病分布饼图（缓存5分钟）

**响应：** `[{ "name": "高血压", "value": 32 }, ...]`

#### `GET /api/chart/age-distribution`
年龄分布柱状图（缓存5分钟）

**响应：**
```json
{
  "labels": ["60-64", "65-69", "70-74", "75-79", "80-84", "85-89", "90+"],
  "data":   [5, 8, 12, 15, 10, 7, 3]
}
```

#### `GET /api/chart/health-trend`
近30天血压/血糖平均趋势（缓存5分钟）

**响应：**
```json
{
  "dates":     ["05-26", "05-27", ...],
  "avg_sys":   [138.5, 140.2, ...],
  "avg_sugar": [6.8, 7.1, ...]
}
```

#### `GET /api/chart/warning-stats`
预警类型分布

**响应：** `[{ "type": "高血压预警", "count": 8 }, ...]`

#### `GET /api/chart/regional-distribution`
各地区老人覆盖数量

**响应：** `[{ "name": "武汉市", "value": 25 }, ...]`

---

### 3. AI 预测接口

#### `POST /api/predict/disease-risk`
慢病风险预测（RandomForest + GBDT）

**请求体：**
```json
{
  "age": 72,
  "bmi": 26.5,
  "systolic_bp": 158,
  "diastolic_bp": 95,
  "blood_sugar": 8.2,
  "heart_rate": 82
}
```

**响应：**
```json
{
  "high_bp_risk": 0.78,
  "diabetes_risk": 0.65,
  "level": "中风险",
  "suggestion": "建议监测血压，低盐饮食"
}
```

**错误码：**
- 400：请求体为空或字段缺失

#### `GET /api/predict/clustering`
健康聚类分析（KMeans 4类）

**响应：**
```json
[
  {"x": 138, "y": 7.2, "cluster": 0, "label": "正常"},
  ...
]
```

---

### 4. 大数据组件状态

#### `GET /api/hdfs/status`
HDFS 集群状态（缓存30秒）

**响应：**
```json
{
  "connected": true,
  "host": "192.168.31.100",
  "used": "120 GB",
  "total": "500 GB",
  "files": 1240
}
```

#### `GET /api/spark/jobs`
Spark 离线分析任务结果（缓存60秒）

**响应：**
```json
{
  "jobs": [
    {"name": "health_trend_analysis", "file": "health_trend.csv", "size_kb": 12.4, "modified": "2025-03-15 14:30:00"},
    ...
  ],
  "count": 4
}
```

#### `GET /api/mongo/stats`
MongoDB 文档统计（缓存60秒）

**响应：**
```json
{
  "connected": true,
  "collections": {
    "health_reports": 350,
    "medical_notes": 120,
    "device_logs": 8900,
    "image_metadata": 45,
    "crawl_articles": 230
  }
}
```

---

### 5. 预警处置

#### `POST /warnings/<id>/resolve`
标记预警为已处置

**响应：** `{"success": true}`

---

## 错误码

| 状态码 | 含义           |
|--------|----------------|
| 200    | 成功           |
| 302    | 未登录，重定向到 /login |
| 400    | 请求参数错误   |
| 404    | 资源不存在     |
| 500    | 服务器内部错误 |

## 缓存策略

| 接口 | TTL | 缓存键 |
|------|-----|--------|
| `/api/dashboard/stats` | 60s | `api_dashboard_stats` |
| `/api/chart/*` | 300s | `api_*` |
| `/api/predict/clustering` | 1800s | `api_clustering` |
| `/api/hdfs/status` | 30s | `api_hdfs_status` |
| `/api/spark/jobs` | 60s | `api_spark_jobs` |
| `/api/mongo/stats` | 60s | `api_mongo_stats` |

如需手动清除缓存，重启应用即可。
