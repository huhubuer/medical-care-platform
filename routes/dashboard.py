"""
Dashboard blueprint - 主仪表盘页面
"""
from datetime import datetime, timedelta

from flask import Blueprint, render_template
from flask_login import login_required
from sqlalchemy import desc, func

from models.models import (Elderly, HealthRecord, HealthWarning,
                            MedicalInstitution)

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

    # 近7天未解决预警趋势
    recent_warnings = []
    for i in range(6, -1, -1):
        day = datetime.now() - timedelta(days=i)
        cnt = HealthWarning.query.filter(
            func.date(HealthWarning.created_at) == day.date()
        ).count()
        recent_warnings.append({'date': day.strftime('%m-%d'), 'count': cnt})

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
