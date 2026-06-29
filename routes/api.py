"""
API blueprint - JSON 数据接口（供前端 ECharts 动态请求）
所有接口均使用 @cache.memoize 或 redis 缓存减少数据库压力
"""
import json
from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request
from flask_login import login_required
from sqlalchemy import func

from models.models import (Elderly, HealthRecord, HealthWarning,
                            MedicalInstitution, Region)
from utils.cache import cache

api_bp = Blueprint('api', __name__)


# ═══════════════════════════════════════════════════════
# 仪表盘统计
# ═══════════════════════════════════════════════════════
@api_bp.route('/dashboard/stats')
@login_required
@cache.cached(timeout=60, key_prefix='api_dashboard_stats')
def dashboard_stats():
    """仪表盘统计卡片数据（缓存60秒）"""
    return jsonify({
        'total_elderly': Elderly.query.count(),
        'warning_count': HealthWarning.query.filter_by(is_resolved=False).count(),
        'today_records': HealthRecord.query.filter(
            func.date(HealthRecord.record_date) == datetime.today().strftime('%Y-%m-%d')).count(),
        'institution_count': MedicalInstitution.query.count(),
    })


# ═══════════════════════════════════════════════════════
# 图表数据接口
# ═══════════════════════════════════════════════════════
@api_bp.route('/chart/disease-distribution')
@login_required
@cache.cached(timeout=300, key_prefix='api_disease_dist')
def disease_distribution():
    """慢病分布饼图数据"""
    rows = Elderly.query.with_entities(Elderly.chronic_diseases).all()
    disease_counter = {}
    for (diseases_json,) in rows:
        if diseases_json:
            try:
                for d in json.loads(diseases_json):
                    disease_counter[d] = disease_counter.get(d, 0) + 1
            except (json.JSONDecodeError, TypeError):
                pass
    # 按数量降序排列
    sorted_items = sorted(disease_counter.items(), key=lambda x: x[1], reverse=True)
    return jsonify([{'name': k, 'value': v} for k, v in sorted_items])


@api_bp.route('/chart/age-distribution')
@login_required
@cache.cached(timeout=300, key_prefix='api_age_dist')
def age_distribution():
    """年龄分布柱状图"""
    rows = Elderly.query.with_entities(Elderly.age).all()
    bins = [60, 65, 70, 75, 80, 85, 90, 100]
    labels = ['60-64', '65-69', '70-74', '75-79', '80-84', '85-89', '90+']
    counts = [0] * len(labels)
    for (age,) in rows:
        if age is not None:
            for i in range(len(bins) - 1):
                if bins[i] <= age < bins[i + 1]:
                    counts[i] += 1
                    break
            else:
                # age >= 100
                counts[-1] += 1
    return jsonify({'labels': labels, 'data': counts})


@api_bp.route('/chart/health-trend')
@login_required
@cache.cached(timeout=300, key_prefix='api_health_trend')
def health_trend():
    """近30天血压/血糖平均趋势"""
    thirty_days_ago = datetime.now() - timedelta(days=30)
    records = HealthRecord.query.filter(
        HealthRecord.record_date >= thirty_days_ago
    ).with_entities(
        func.date(HealthRecord.record_date).label('day'),
        func.avg(HealthRecord.systolic_bp).label('avg_sys'),
        func.avg(HealthRecord.blood_sugar).label('avg_sugar'),
    ).group_by(func.date(HealthRecord.record_date)).order_by('day').all()

    dates = []
    avg_sys = []
    avg_sugar = []
    for day_val, sys_val, sugar_val in records:
        # SQLite 返回的是字符串日期，截取 MM-DD
        ds = str(day_val)
        dates.append(ds[5:] if len(ds) >= 10 else ds)
        avg_sys.append(round(float(sys_val), 1) if sys_val else 0)
        avg_sugar.append(round(float(sugar_val), 1) if sugar_val else 0)

    return jsonify({
        'dates':     dates,
        'avg_sys':   avg_sys,
        'avg_sugar': avg_sugar,
    })


@api_bp.route('/chart/warning-stats')
@login_required
@cache.cached(timeout=300, key_prefix='api_warning_stats')
def warning_stats():
    """预警类型分布"""
    rows = (HealthWarning.query
            .with_entities(HealthWarning.warning_type,
                           func.count(HealthWarning.id).label('cnt'))
            .group_by(HealthWarning.warning_type).all())
    label_map = {
        'high_bp': '高血压预警', 'high_sugar': '高血糖预警',
        'low_spo2': '低血氧预警', 'arrhythmia': '心律异常'
    }
    result = [{'type': label_map.get(r.warning_type, r.warning_type),
               'count': r.cnt} for r in rows]
    return jsonify(result)


@api_bp.route('/chart/regional-distribution')
@login_required
@cache.cached(timeout=600, key_prefix='api_regional_dist')
def regional_distribution():
    """各地区老人覆盖数量"""
    rows = (db.session.query(Region.city, func.count(Elderly.id).label('cnt'))
            .join(Elderly, Elderly.region_id == Region.id)
            .group_by(Region.city).all())
    return jsonify([{'name': r.city, 'value': r.cnt} for r in rows])


# ═══════════════════════════════════════════════════════
# 预测与挖掘接口
# ═══════════════════════════════════════════════════════
@api_bp.route('/predict/disease-risk', methods=['POST'])
@login_required
def predict_risk():
    """慢病风险预测（知识点6：Python数据挖掘）"""
    from ml_models.health_predictor import predict_risk as _predict
    data = request.get_json() or {}
    if not data:
        return jsonify({'error': '请求体不能为空'}), 400
    return jsonify(_predict(data))


@api_bp.route('/predict/clustering')
@login_required
@cache.cached(timeout=1800, key_prefix='api_clustering')
def clustering():
    """健康聚类分析（知识点6）"""
    from ml_models.health_predictor import get_clustering_data
    return jsonify(get_clustering_data())


# ═══════════════════════════════════════════════════════
# 大数据组件状态
# ═══════════════════════════════════════════════════════
@api_bp.route('/hdfs/status')
@login_required
@cache.cached(timeout=30, key_prefix='api_hdfs_status')
def hdfs_status():
    """HDFS存储状态（知识点8）"""
    from utils.hdfs_utils import get_hdfs_status
    return jsonify(get_hdfs_status())


@api_bp.route('/spark/jobs')
@login_required
@cache.cached(timeout=60, key_prefix='api_spark_jobs')
def spark_jobs_status():
    """Spark 离线分析任务结果（读取 spark_output/ 目录）"""
    import os
    from pathlib import Path
    output_dir = Path(__file__).parent.parent / 'spark_output'
    if not output_dir.exists():
        return jsonify({'jobs': [], 'message': 'spark_output目录不存在'})
    jobs = []
    for f in sorted(output_dir.glob('*.csv')):
        try:
            df = pd.read_csv(f) if False else None  # 延迟导入
        except Exception:
            df = None
        stat = f.stat()
        jobs.append({
            'name': f.stem,
            'file': f.name,
            'size_kb': round(stat.st_size / 1024, 2),
            'modified': datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M:%S'),
        })
    return jsonify({'jobs': jobs, 'count': len(jobs)})


@api_bp.route('/mongo/stats')
@login_required
@cache.cached(timeout=60, key_prefix='api_mongo_stats')
def mongo_stats():
    """MongoDB 文档统计（知识点：MongoDB）"""
    from utils.mongo_utils import get_mongo_stats
    return jsonify(get_mongo_stats())
