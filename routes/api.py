"""
API blueprint - JSON 数据接口（供前端 ECharts 动态请求）
所有接口均使用 @cache.memoize 或 redis 缓存减少数据库压力
"""
import json
from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request
from flask_login import login_required
from sqlalchemy import desc, func

from models.models import (db, Elderly, HealthRecord, HealthWarning,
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


@api_bp.route('/chart/disease-detail')
@login_required
def disease_detail():
    """
    单个慢病的钻取详情
    Query: ?disease=糖尿病
    返回: 该病的总人数、占比、平均年龄、男女比、社区 Top5、患者列表
    """
    disease = request.args.get('disease', '').strip()
    if not disease:
        return jsonify({'error': '缺少 disease 参数'}), 400

    # 1) 全部老人,只解一次 JSON;通过 region 关联拿社区
    rows = (Elderly.query
            .outerjoin(Region, Elderly.region_id == Region.id)
            .with_entities(
                Elderly.id, Elderly.name, Elderly.age, Elderly.gender,
                Region.community, Region.street, Region.district,
                Elderly.chronic_diseases
            ).all())
    total = len(rows)
    matched = [r for r in rows if r.chronic_diseases and disease in json.loads(r.chronic_diseases)]
    if not matched:
        return jsonify({
            'disease': disease, 'count': 0, 'percent': 0.0,
            'avg_age': 0, 'gender_dist': {'男': 0, '女': 0},
            'community_top': [], 'patients': [],
            'message': f'未找到「{disease}」相关数据'
        })

    # 2) 总数 + 占比
    count = len(matched)
    percent = round(count / total * 100, 1) if total else 0.0

    # 3) 平均年龄
    ages = [r.age for r in matched if r.age is not None]
    avg_age = round(sum(ages) / len(ages), 1) if ages else 0

    # 4) 男女分布
    gender_dist = {'男': 0, '女': 0}
    for r in matched:
        g = (r.gender or '').strip()
        if g in ('男', 'M', 'male', 'Male'):
            gender_dist['男'] += 1
        elif g in ('女', 'F', 'female', 'Female'):
            gender_dist['女'] += 1

    # 5) 社区 Top 5(优先用 region.community,其次拼装)
    comm_counter = {}
    for r in matched:
        if r.community:
            c = r.community.strip()
        elif r.street and r.district:
            c = f'{r.district}·{r.street}'
        else:
            c = '未填写'
        comm_counter[c] = comm_counter.get(c, 0) + 1
    community_top = [
        {'name': k, 'count': v}
        for k, v in sorted(comm_counter.items(), key=lambda x: x[1], reverse=True)[:5]
    ]

    # 6) 患者列表(前 20)
    def get_comm(r):
        if r.community: return r.community.strip()
        if r.street and r.district: return f'{r.district}·{r.street}'
        return '未填写'

    patients = [{
        'id': r.id, 'name': r.name or '-', 'age': r.age or '-',
        'gender': r.gender or '-', 'community': get_comm(r)
    } for r in matched[:20]]

    return jsonify({
        'disease': disease,
        'count': count,
        'percent': percent,
        'avg_age': avg_age,
        'gender_dist': gender_dist,
        'community_top': community_top,
        'patients': patients,
        'total_more': max(0, count - 20),
    })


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
def clustering():
    """健康聚类分析（知识点6）"""
    from ml_models.health_predictor import get_clustering_data
    return jsonify(get_clustering_data())



# ═══════════════════════════════════════════════════════
# 仪表盘统计卡片钻取详情
# ═══════════════════════════════════════════════════════
def _card_elderly_list():
    """老人卡片详情: 总数 / 年龄段 / 性别 / 健康状态 / 前10条"""
    total = Elderly.query.count()
    if total == 0:
        return {'total': 0, 'age_buckets': [], 'gender_dist': [], 'risk_dist': [], 'list': []}
    age_buckets = {'60-69': 0, '70-79': 0, '80-89': 0, '90+': 0}
    gender_dist = {'男': 0, '女': 0}
    status_dist = {'normal': 0, 'warning': 0, 'critical': 0}
    care_dist = {'self_care': 0, 'semi': 0, 'full': 0}
    rows = Elderly.query.with_entities(
        Elderly.id, Elderly.name, Elderly.age, Elderly.gender,
        Elderly.health_status, Elderly.care_level
    ).all()
    for r in rows:
        if r.age and 60 <= r.age < 70: age_buckets['60-69'] += 1
        elif r.age and 70 <= r.age < 80: age_buckets['70-79'] += 1
        elif r.age and 80 <= r.age < 90: age_buckets['80-89'] += 1
        elif r.age and r.age >= 90: age_buckets['90+'] += 1
        if r.gender in gender_dist: gender_dist[r.gender] += 1
        if r.health_status in status_dist: status_dist[r.health_status] += 1
        if r.care_level in care_dist: care_dist[r.care_level] += 1
    list_rows = (Elderly.query
                 .outerjoin(Region, Elderly.region_id == Region.id)
                 .with_entities(Elderly.id, Elderly.name, Elderly.age, Elderly.gender,
                                Elderly.health_status, Elderly.care_level, Region.community)
                 .order_by(Elderly.health_status, desc(Elderly.age))
                 .limit(10).all())
    care_map = {'self_care':'自理', 'semi':'半自理', 'full':'不能自理'}
    return {
        'total': total,
        'age_buckets': [{'name': k, 'value': v} for k, v in age_buckets.items() if v > 0],
        'gender_dist': [{'name': k, 'value': v} for k, v in gender_dist.items() if v > 0],
        'risk_dist': [{'name': {'normal':'正常','warning':'预警','critical':'危急'}.get(k,k),
                       'value': v, 'level': k} for k, v in status_dist.items() if v > 0],
        'care_dist': [{'name': care_map.get(k, k), 'value': v}
                      for k, v in care_dist.items() if v > 0],
        'list': [{'id': r.id, 'name': r.name, 'age': r.age, 'gender': r.gender,
                  'risk': r.health_status or 'normal',
                  'care': care_map.get(r.care_level, r.care_level or '-'),
                  'community': r.community or '-'} for r in list_rows],
    }


def _card_warning_list():
    """待处理预警卡片详情: 严重度 / 类型 / 处理状态 / 前10条"""
    from models.models import HealthWarning
    sev = {'critical': 0, 'high': 0, 'medium': 0, 'low': 0}
    type_counter = {}
    rows = (HealthWarning.query
            .filter_by(is_resolved=False)
            .with_entities(HealthWarning.warning_type, HealthWarning.severity)
            .all())
    for w in rows:
        if w.severity in sev: sev[w.severity] += 1
        if w.warning_type: type_counter[w.warning_type] = type_counter.get(w.warning_type, 0) + 1
    sev_map = {'critical':'紧急','high':'高','medium':'中','low':'低'}
    list_rows = (HealthWarning.query
                 .filter_by(is_resolved=False)
                 .outerjoin(Elderly, HealthWarning.elderly_id == Elderly.id)
                 .with_entities(HealthWarning.id, HealthWarning.warning_type,
                                HealthWarning.severity, HealthWarning.created_at,
                                HealthWarning.message, Elderly.name)
                 .order_by(desc(HealthWarning.created_at))
                 .limit(10).all())
    return {
        'total': len(rows),
        'severity_dist': [{'name': sev_map.get(k, k), 'value': v, 'level': k}
                          for k, v in sev.items() if v > 0],
        'type_dist': sorted([{'name': k, 'value': v} for k, v in type_counter.items()],
                            key=lambda x: -x['value'])[:6],
        'list': [{'id': r.id, 'elderly': r.name or '-', 'type': r.warning_type or '-',
                  'severity': r.severity or 'low',
                  'time': r.created_at.strftime('%m-%d %H:%M') if r.created_at else '-',
                  'message': (r.message or '')[:60]} for r in list_rows],
    }


def _card_today_records_list():
    """今日健康记录卡片详情: 来源分布 / 设备 Top5 / 前10条"""
    today = datetime.today().strftime('%Y-%m-%d')
    rows = (HealthRecord.query
            .filter(func.date(HealthRecord.record_date) == today)
            .with_entities(HealthRecord.id, HealthRecord.source,
                           HealthRecord.device_id, HealthRecord.record_date,
                           HealthRecord.elderly_id)
            .all())
    src = {'device': 0, 'manual': 0, 'hospital': 0, 'wechat': 0}
    dev = {}
    for r in rows:
        if r.source in src: src[r.source] += 1
        else: src['manual'] += 1
        if r.device_id: dev[r.device_id] = dev.get(r.device_id, 0) + 1
    src_map = {'device':'IoT设备','manual':'手工录入','hospital':'医院同步','wechat':'小程序'}
    list_rows = (HealthRecord.query
                 .filter(func.date(HealthRecord.record_date) == today)
                 .outerjoin(Elderly, HealthRecord.elderly_id == Elderly.id)
                 .with_entities(HealthRecord.id, Elderly.name, HealthRecord.source,
                                HealthRecord.device_id, HealthRecord.record_date,
                                HealthRecord.heart_rate, HealthRecord.systolic_bp,
                                HealthRecord.spo2)
                 .order_by(desc(HealthRecord.record_date))
                 .limit(10).all())
    return {
        'total': len(rows),
        'source_dist': [{'name': src_map.get(k, k), 'value': v} for k, v in src.items() if v > 0],
        'device_dist': sorted([{'name': k, 'value': v} for k, v in dev.items()],
                              key=lambda x: -x['value'])[:5],
        'list': [{'id': r.id, 'name': r.name or '-', 'source': r.source or '-',
                  'device': r.device_id or '-',
                  'time': r.record_date.strftime('%H:%M') if r.record_date else '-',
                  'vitals': f'心率{r.heart_rate or "-"} 收缩压{r.systolic_bp or "-"} SpO₂{r.spo2 or "-"}'}
                 for r in list_rows],
    }


def _card_institution_list():
    """接入医疗机构卡片详情: 类型分布 / 等级分布 / 前10条"""
    from models.models import MedicalInstitution
    total = MedicalInstitution.query.count()
    if total == 0:
        return {'total': 0, 'type_dist': [], 'level_dist': [], 'list': []}
    type_counter = {}
    level_counter = {}
    rows = MedicalInstitution.query.with_entities(
        MedicalInstitution.inst_type, MedicalInstitution.level
    ).all()
    for r in rows:
        if r.inst_type: type_counter[r.inst_type] = type_counter.get(r.inst_type, 0) + 1
        if r.level: level_counter[r.level] = level_counter.get(r.level, 0) + 1
    list_rows = (MedicalInstitution.query
                 .with_entities(MedicalInstitution.id, MedicalInstitution.name,
                                MedicalInstitution.inst_type, MedicalInstitution.level,
                                MedicalInstitution.bed_count, MedicalInstitution.address)
                 .order_by(desc(MedicalInstitution.bed_count))
                 .limit(10).all())
    return {
        'total': total,
        'type_dist': sorted([{'name': k, 'value': v} for k, v in type_counter.items()],
                            key=lambda x: -x['value']),
        'level_dist': sorted([{'name': k, 'value': v} for k, v in level_counter.items()],
                             key=lambda x: -x['value']),
        'list': [{'id': r.id, 'name': r.name, 'type': r.inst_type or '-',
                  'level': r.level or '-', 'beds': r.bed_count or 0,
                  'address': (r.address or '-')[:40]} for r in list_rows],
    }


@api_bp.route('/dashboard/card-detail')
@login_required
def card_detail():
    """统计卡片点击钻取详情。Query: ?card=elderly|warning|today|institution"""
    card = request.args.get('card', '').strip()
    dispatch = {
        'elderly': _card_elderly_list,
        'warning': _card_warning_list,
        'today': _card_today_records_list,
        'institution': _card_institution_list,
    }
    fn = dispatch.get(card)
    if not fn:
        return jsonify({'error': f'未知 card: {card}'}), 400
    return jsonify(fn())


@api_bp.route('/mongo/stats')
@login_required
@cache.cached(timeout=60, key_prefix='api_mongo_stats')
def mongo_stats():
    """MongoDB 文档统计（知识点：MongoDB）"""
    from utils.mongo_utils import get_mongo_stats
    return jsonify(get_mongo_stats())
