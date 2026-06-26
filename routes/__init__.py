"""
知识点2：Flask可视化（Pycharm + Jinja2）
=========================================
主路由文件，所有页面路由与JSON API均在此定义
"""
from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from sqlalchemy import func, desc
from datetime import datetime, timedelta
from models.models import (db, User, Elderly, HealthRecord, HealthWarning,
                            KnowledgeArticle, MedicalInstitution, Doctor,
                            ServiceProvider, Region)
import json

main_bp = Blueprint('main', __name__)
api_bp = Blueprint('api', __name__)


# ═══════════════════════════════════════════════════════
# ① 认证路由
# ═══════════════════════════════════════════════════════
@main_bp.route('/', methods=['GET', 'POST'])
@main_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password) and user.is_active:
            login_user(user, remember=True)
            user.last_login = datetime.now()
            db.session.commit()
            return redirect(url_for('main.dashboard'))
        flash('用户名或密码错误', 'danger')
    return render_template('index.html')


@main_bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('main.login'))


# ═══════════════════════════════════════════════════════
# ② 主仪表盘
# ═══════════════════════════════════════════════════════
@main_bp.route('/dashboard')
@login_required
def dashboard():
    """知识点2：Flask + Jinja2 模板渲染"""
    total_elderly = Elderly.query.count()
    warning_count = HealthWarning.query.filter_by(is_resolved=False).count()
    today_records = HealthRecord.query.filter(
        func.date(HealthRecord.record_date) == datetime.today().date()
    ).count()
    institution_count = MedicalInstitution.query.count()

    # 近7天未解决预警趋势
    recent_warnings = []
    for i in range(6, -1, -1):
        day = datetime.now() - timedelta(days=i)
        cnt = HealthWarning.query.filter(
            func.date(HealthWarning.created_at) == day.date()
        ).count()
        recent_warnings.append({'date': day.strftime('%m-%d'), 'count': cnt})

    # 最新预警列表（10条）
    latest_warnings = (
        HealthWarning.query
        .filter_by(is_resolved=False)
        .order_by(desc(HealthWarning.created_at))
        .limit(10).all()
    )

    return render_template('dashboard.html',
                           total_elderly=total_elderly,
                           warning_count=warning_count,
                           today_records=today_records,
                           institution_count=institution_count,
                           recent_warnings=recent_warnings,
                           latest_warnings=latest_warnings)


# ═══════════════════════════════════════════════════════
# ③ 老人管理
# ═══════════════════════════════════════════════════════
@main_bp.route('/elderly')
@login_required
def elderly_list():
    page = request.args.get('page', 1, type=int)
    keyword = request.args.get('q', '').strip()
    status = request.args.get('status', '')

    query = Elderly.query
    if keyword:
        query = query.filter(Elderly.name.contains(keyword))
    if status:
        query = query.filter_by(health_status=status)

    pagination = query.order_by(desc(Elderly.created_at)).paginate(
        page=page, per_page=15, error_out=False
    )
    return render_template('elderly/list.html',
                           pagination=pagination,
                           keyword=keyword,
                           status=status)


@main_bp.route('/elderly/<int:eid>')
@login_required
def elderly_detail(eid):
    elderly = Elderly.query.get_or_404(eid)
    records = elderly.health_records.limit(30).all()
    warnings = elderly.warnings.limit(10).all()
    doctor = Doctor.query.get(elderly.doctor_id) if elderly.doctor_id else None

    # 最近30条记录的趋势数据（供ECharts使用）
    trend_dates = [r.record_date.strftime('%m-%d') for r in reversed(records)]
    trend_sys   = [r.systolic_bp  for r in reversed(records)]
    trend_dias  = [r.diastolic_bp for r in reversed(records)]
    trend_sugar = [r.blood_sugar  for r in reversed(records)]
    trend_hr    = [r.heart_rate   for r in reversed(records)]

    return render_template('elderly/detail.html',
                           elderly=elderly,
                           records=records,
                           warnings=warnings,
                           doctor=doctor,
                           trend_dates=json.dumps(trend_dates),
                           trend_sys=json.dumps(trend_sys),
                           trend_dias=json.dumps(trend_dias),
                           trend_sugar=json.dumps(trend_sugar),
                           trend_hr=json.dumps(trend_hr))


# ═══════════════════════════════════════════════════════
# ④ 健康预警
# ═══════════════════════════════════════════════════════
@main_bp.route('/warnings')
@login_required
def warnings():
    page = request.args.get('page', 1, type=int)
    severity = request.args.get('severity', '')
    resolved = request.args.get('resolved', '0')

    query = HealthWarning.query
    if severity:
        query = query.filter_by(severity=severity)
    query = query.filter_by(is_resolved=(resolved == '1'))

    pagination = query.order_by(desc(HealthWarning.created_at)).paginate(
        page=page, per_page=20, error_out=False
    )
    return render_template('health/warnings.html',
                           pagination=pagination,
                           severity=severity,
                           resolved=resolved)


@main_bp.route('/warnings/<int:wid>/resolve', methods=['POST'])
@login_required
def resolve_warning(wid):
    w = HealthWarning.query.get_or_404(wid)
    w.is_resolved = True
    w.resolved_by = current_user.id
    w.resolved_at = datetime.now()
    db.session.commit()
    return jsonify({'success': True})


# ═══════════════════════════════════════════════════════
# ⑤ 数据分析（知识点6：Python数据挖掘）
# ═══════════════════════════════════════════════════════
@main_bp.route('/analysis')
@login_required
def analysis():
    return render_template('analysis/index.html')


# ═══════════════════════════════════════════════════════
# ⑥ 大数据层 — HDFS 存储状态 & Spark 计算任务
# ═══════════════════════════════════════════════════════
@main_bp.route('/bigdata/hdfs')
@login_required
def hdfs_status():
    """知识点8：HDFS 分布式文件存储状态页面"""
    try:
        from utils.hdfs_utils import get_hdfs_status
        status = get_hdfs_status()
    except Exception:
        status = {
            'connected': False,
            'cluster': {'live_nodes': 1, 'total_nodes': 1, 'namenode': 'hdfs://hadoop01:9000'},
            'storage': {'usage_percent': 35, 'used_capacity_gb': 8.5, 'remaining_capacity_gb': 15.8},
            'paths': {},
        }
    return render_template('bigdata/hdfs.html', status=status)


@main_bp.route('/bigdata/spark')
@login_required
def spark_status():
    """知识点9：Spark 分布式计算任务页面"""
    return render_template('bigdata/spark.html')


# ═══════════════════════════════════════════════════════
# ⑦ 健康知识库
# ═══════════════════════════════════════════════════════
@main_bp.route('/knowledge')
@login_required
def knowledge():
    category = request.args.get('category', '')
    page = request.args.get('page', 1, type=int)
    query = KnowledgeArticle.query.filter_by(is_published=True)
    if category:
        query = query.filter_by(category=category)
    pagination = query.order_by(desc(KnowledgeArticle.view_count)).paginate(
        page=page, per_page=12, error_out=False
    )
    categories = db.session.query(KnowledgeArticle.category,
                                  func.count(KnowledgeArticle.id).label('cnt')
                                  ).group_by(KnowledgeArticle.category).all()
    return render_template('knowledge/index.html',
                           pagination=pagination,
                           categories=categories,
                           current_category=category)


# ═══════════════════════════════════════════════════════
# ⑦ JSON API（供前端 ECharts 动态请求）
# ═══════════════════════════════════════════════════════
@api_bp.route('/dashboard/stats')
@login_required
def api_dashboard_stats():
    """仪表盘统计卡片数据"""
    return jsonify({
        'total_elderly': Elderly.query.count(),
        'warning_count': HealthWarning.query.filter_by(is_resolved=False).count(),
        'today_records': HealthRecord.query.filter(
            func.date(HealthRecord.record_date) == datetime.today().date()).count(),
        'institution_count': MedicalInstitution.query.count(),
    })


@api_bp.route('/chart/disease-distribution')
@login_required
def api_disease_distribution():
    """慢病分布饼图数据（知识点4：Pandas数据处理）"""
    import pandas as pd
    rows = Elderly.query.with_entities(Elderly.chronic_diseases).all()
    disease_counter = {}
    for (diseases_json,) in rows:
        if diseases_json:
            try:
                for d in json.loads(diseases_json):
                    disease_counter[d] = disease_counter.get(d, 0) + 1
            except Exception:
                pass
    # 用 Pandas 处理
    df = pd.DataFrame(list(disease_counter.items()), columns=['name', 'value'])
    df = df.sort_values('value', ascending=False)
    return jsonify(df.to_dict(orient='records'))


@api_bp.route('/chart/age-distribution')
@login_required
def api_age_distribution():
    """年龄分布柱状图"""
    import pandas as pd
    rows = Elderly.query.with_entities(Elderly.age).all()
    df = pd.DataFrame([r[0] for r in rows], columns=['age'])
    bins = [60, 65, 70, 75, 80, 85, 90, 100]
    labels = ['60-64', '65-69', '70-74', '75-79', '80-84', '85-89', '90+']
    df['group'] = pd.cut(df['age'], bins=bins, labels=labels, right=False)
    result = df['group'].value_counts().reindex(labels).fillna(0)
    return jsonify({'labels': labels, 'data': result.tolist()})


@api_bp.route('/chart/health-trend')
@login_required
def api_health_trend():
    """近30天全平台血压/血糖平均趋势折线图"""
    import pandas as pd
    thirty_days_ago = datetime.now() - timedelta(days=30)
    records = HealthRecord.query.filter(
        HealthRecord.record_date >= thirty_days_ago
    ).with_entities(
        func.date(HealthRecord.record_date).label('day'),
        func.avg(HealthRecord.systolic_bp).label('avg_sys'),
        func.avg(HealthRecord.blood_sugar).label('avg_sugar'),
    ).group_by(func.date(HealthRecord.record_date)).order_by('day').all()

    df = pd.DataFrame(records, columns=['day', 'avg_sys', 'avg_sugar'])
    df['day'] = pd.to_datetime(df['day']).dt.strftime('%m-%d')
    df = df.round(1).fillna(0)
    return jsonify({
        'dates':      df['day'].tolist(),
        'avg_sys':    df['avg_sys'].tolist(),
        'avg_sugar':  df['avg_sugar'].tolist(),
    })


@api_bp.route('/chart/warning-stats')
@login_required
def api_warning_stats():
    """预警类型分布"""
    import pandas as pd
    rows = (HealthWarning.query
            .with_entities(HealthWarning.warning_type,
                           func.count(HealthWarning.id).label('cnt'))
            .group_by(HealthWarning.warning_type).all())
    df = pd.DataFrame(rows, columns=['type', 'count'])
    label_map = {
        'high_bp': '高血压预警', 'high_sugar': '高血糖预警',
        'low_spo2': '低血氧预警', 'arrhythmia': '心律异常'
    }
    df['type'] = df['type'].map(label_map).fillna(df['type'])
    return jsonify(df.to_dict(orient='records'))


@api_bp.route('/chart/regional-distribution')
@login_required
def api_regional_distribution():
    """各地区老人覆盖数量"""
    rows = (db.session.query(Region.city, func.count(Elderly.id).label('cnt'))
            .join(Elderly, Elderly.region_id == Region.id)
            .group_by(Region.city).all())
    return jsonify([{'name': r.city, 'value': r.cnt} for r in rows])


@api_bp.route('/predict/disease-risk', methods=['POST'])
@login_required
def api_predict_risk():
    """
    知识点6：Python数据挖掘 - 调用已训练的慢病风险预测模型
    输入：年龄、BMI、收缩压、血糖、心率
    输出：高血压风险、糖尿病风险评分
    """
    from ml_models.health_predictor import predict_risk
    data = request.get_json()
    result = predict_risk(data)
    return jsonify(result)


@api_bp.route('/predict/clustering')
@login_required
def api_clustering():
    """知识点6：健康聚类分析结果"""
    from ml_models.health_predictor import get_clustering_data
    return jsonify(get_clustering_data())


@api_bp.route('/hdfs/status')
@login_required
def api_hdfs_status():
    """知识点8：HDFS存储状态模拟展示"""
    from utils.hdfs_utils import get_hdfs_status
    return jsonify(get_hdfs_status())
