"""
Warnings blueprint - 健康预警
"""
from datetime import datetime

from flask import Blueprint, jsonify, render_template, request
from flask_login import login_required, current_user
from sqlalchemy import desc

from models.models import HealthWarning, db

warnings_bp = Blueprint('warnings', __name__)


@warnings_bp.route('/warnings')
@login_required
def list_view():
    page = request.args.get('page', 1, type=int)
    severity = request.args.get('severity', '')
    resolved = request.args.get('resolved', '')   # 空=全部，0=待处置，1=已处置

    query = HealthWarning.query
    if severity:
        query = query.filter_by(severity=severity)
    if resolved != '':                            # 仅当明确选择时才过滤
        query = query.filter_by(is_resolved=(resolved == '1'))

    pagination = query.order_by(desc(HealthWarning.created_at)).paginate(
        page=page, per_page=20, error_out=False
    )
    return render_template('health/warnings.html',
                           pagination=pagination,
                           severity=severity,
                           resolved=resolved)


@warnings_bp.route('/warnings/<int:wid>/resolve', methods=['POST'])
@login_required
def resolve(wid):
    w = HealthWarning.query.get_or_404(wid)
    w.is_resolved = True
    w.resolved_by = current_user.id
    w.resolved_at = datetime.now()
    db.session.commit()
    return jsonify({'success': True})
