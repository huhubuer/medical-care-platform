"""
Dashboard blueprint - 主仪表盘页面
"""
from datetime import datetime

from flask import Blueprint, render_template
from flask_login import login_required
from sqlalchemy import desc, func

from models.models import (Elderly, HealthRecord, HealthWarning,
                            MedicalInstitution)
from utils.cache import cache


def _ym_label(col):
    """按月分组，兼容 MySQL / SQLite"""
    from flask import current_app
    uri = current_app.config.get('SQLALCHEMY_DATABASE_URI', '')
    if 'sqlite' in uri:
        return func.strftime('%Y-%m', col).label('ym')
    else:
        return func.date_format(col, '%Y-%m').label('ym')

dashboard_bp = Blueprint('dashboard', __name__)


@dashboard_bp.route('/dashboard')
@login_required
def index():
    """主仪表盘 - Flask + Jinja2 模板渲染"""
    total_elderly = Elderly.query.count()
    warning_count = HealthWarning.query.filter_by(is_resolved=False).count()
    today_records = HealthRecord.query.filter(
        func.date(HealthRecord.record_date) == datetime.today().date()
    ).count()
    institution_count = MedicalInstitution.query.count()

    # 近6月预警趋势（按月统计，区分已处理/未处理）
    # 从今年1月开始，避免12月数据因天数不足而差距过大
    from datetime import datetime as dt
    start_date = dt(dt.now().year, 1, 1)
    rows = (HealthWarning.query
            .with_entities(
                _ym_label(HealthWarning.created_at),
                HealthWarning.is_resolved,
                func.count(HealthWarning.id).label('cnt'))
            .filter(HealthWarning.created_at >= start_date)
            .group_by(_ym_label(HealthWarning.created_at), HealthWarning.is_resolved)
            .order_by('ym')
            .all())

    monthly_data = {}
    for ym, resolved, cnt in rows:
        label = f'{int(ym[5:7])}月'  # 2026-04 → 4月
        if label not in monthly_data:
            monthly_data[label] = {'未处理': 0, '已处理': 0}
        key = '已处理' if resolved else '未处理'
        monthly_data[label][key] = cnt

    months = list(monthly_data.keys())
    unresolved_counts = [monthly_data[m]['未处理'] for m in months]
    resolved_counts = [monthly_data[m]['已处理'] for m in months]

    latest_warnings = (
        HealthWarning.query
        .order_by(desc(HealthWarning.created_at))
        .limit(12).all()
    )

    return render_template('dashboard.html',
                           total_elderly=total_elderly,
                           warning_count=warning_count,
                           today_records=today_records,
                           institution_count=institution_count,
                           months=months,
                           unresolved_counts=unresolved_counts,
                           resolved_counts=resolved_counts,
                           latest_warnings=latest_warnings)
