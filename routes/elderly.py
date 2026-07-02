"""
Elderly blueprint - 老人管理
"""
import json
import tempfile
from datetime import datetime

from flask import Blueprint, render_template, request, send_file
from flask_login import login_required
from sqlalchemy import desc

from models.models import Doctor, Elderly

elderly_bp = Blueprint('elderly', __name__)


@elderly_bp.route('/elderly')
@login_required
def list_view():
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


@elderly_bp.route('/elderly/<int:eid>')
@login_required
def detail(eid):
    elderly = Elderly.query.get_or_404(eid)
    records = elderly.health_records.limit(30).all()
    warnings = elderly.warnings.limit(10).all()
    doctor = Doctor.query.get(elderly.doctor_id) if elderly.doctor_id else None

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


@elderly_bp.route('/elderly/<int:eid>/report.pdf')
@login_required
def download_report(eid):
    """下载个人健康报告 PDF"""
    try:
        from data_processing.health_processor import ReportExporter
        from ml_models.health_predictor import predict_risk
    except ImportError as e:
        msg = (f'<div style="padding:40px;text-align:center;color:#e53935;">'
               f'<h3>⚠ 缺少依赖包</h3>'
               f'<p>请在终端运行以下命令安装：</p>'
               f'<pre style="background:#f5f5f5;padding:12px;border-radius:6px;display:inline-block;">'
               f'pip install reportlab numpy pandas matplotlib openpyxl</pre>'
               f'<br><br><small>详细错误：{e}</small></div>')
        return msg, 500

    elderly = Elderly.query.get_or_404(eid)
    records = elderly.health_records.limit(30).all()
    records_df = _records_to_df(records)

    # 调预测模型（确保所有值为有效数字，避免NaN）
    latest = records_df.iloc[0].to_dict() if not records_df.empty else {}

    def _safe(val, default):
        try:
            v = float(val)
            if v != v:  # NaN check
                return default
            return v
        except (TypeError, ValueError):
            return default

    risk = predict_risk({
        'age': elderly.age or 70,
        'systolic_bp': _safe(latest.get('systolic_bp'), 130),
        'diastolic_bp': _safe(latest.get('diastolic_bp'), 85),
        'blood_sugar': _safe(latest.get('blood_sugar'), 6.0),
        'heart_rate': _safe(latest.get('heart_rate'), 75),
        'spo2': _safe(latest.get('spo2'), 97),
        'bmi': _safe(latest.get('bmi'), 24),
        'steps': _safe(latest.get('steps'), 3000),
    })

    exporter = ReportExporter()
    with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
        tmp_path = exporter.export_pdf(
            {
                'name': elderly.name,
                'id': elderly.id,
                'age': elderly.age,
                'gender': elderly.gender,
                'chronic_diseases': elderly.chronic_diseases or '无',
                'records': records_df,
                'risk_assessment': risk,
            },
            output_path=tmp.name,
        )

    return send_file(
        tmp_path, as_attachment=True,
        download_name=f'{elderly.name}_健康报告_{datetime.now().strftime("%Y%m%d")}.pdf',
        mimetype='application/pdf',
    )


def _records_to_df(records):
    """将 HealthRecord 列表转 DataFrame（避免循环导入）"""
    import pandas as pd
    if not records:
        return pd.DataFrame()
    return pd.DataFrame([{
        'record_date': r.record_date,
        'systolic_bp': r.systolic_bp,
        'diastolic_bp': r.diastolic_bp,
        'heart_rate': r.heart_rate,
        'blood_sugar': r.blood_sugar,
        'spo2': r.spo2,
        'bmi': getattr(r, 'bmi', None),
        'steps': getattr(r, 'steps', None),
    } for r in records])
