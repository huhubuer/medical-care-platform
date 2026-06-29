"""
Analysis blueprint - 数据分析 + 数据库存储统计
"""
from collections import defaultdict
from datetime import datetime

from flask import Blueprint, render_template
from flask_login import login_required

analysis_bp = Blueprint('analysis', __name__)


@analysis_bp.route('/analysis')
@login_required
def index():
    """数据分析页 - 慢病风险预测、聚类、Spark 结果展示"""
    return render_template('analysis/index.html')


@analysis_bp.route('/db_storage')
@login_required
def db_storage():
    """数据库存储统计页 - 展示真实数据量、月度趋势、预警分布等"""
    from models.models import Elderly, HealthRecord, HealthWarning

    def _empty_stats():
        # 兜底：数据库无数据或异常时返回空结构，避免模板报错
        return dict(
            elderly_count=0, record_count=0, warning_count=0,
            resolved_count=0, pending_count=0, resolve_rate=0,
            months=[], monthly_record_counts=[], monthly_warning_counts=[],
            severity_labels=['紧急','高危','中等','低危'],
            severity_counts=[0,0,0,0],
            type_labels=['高血压','高血糖','低血氧'],
            type_counts=[0,0,0],
            source_labels=['设备上传','人工录入','医院同步','小程序'],
            source_counts=[0,0,0,0],
        )

    try:
        today = datetime.now()

        # ── 基础统计 ──────────────────────────
        elderly_count  = Elderly.query.count()
        record_count   = HealthRecord.query.count()
        warning_count  = HealthWarning.query.count()
        resolved_count = HealthWarning.query.filter_by(is_resolved=True).count()
        pending_count  = warning_count - resolved_count
        resolve_rate   = round(resolved_count / warning_count * 100, 1) if warning_count else 0

        # ── 近6个月月份列表 ───────────────────
        months = []
        for i in range(5, -1, -1):
            y, m = today.year, today.month - i
            while m <= 0:
                m += 12
                y -= 1
            months.append(f'{y}-{m:02d}')

        # ── 按月统计记录 & 预警 ──────────────
        rec_dates = HealthRecord.query.with_entities(HealthRecord.record_date).all()
        monthly_records = defaultdict(int)
        for (rd,) in rec_dates:
            if rd:
                monthly_records[rd.strftime('%Y-%m')] += 1

        warn_dates = HealthWarning.query.with_entities(HealthWarning.created_at).all()
        monthly_warnings = defaultdict(int)
        for (wd,) in warn_dates:
            if wd:
                monthly_warnings[wd.strftime('%Y-%m')] += 1

        monthly_record_counts  = [monthly_records[m] for m in months]
        monthly_warning_counts = [monthly_warnings[m] for m in months]

        # ── 严重程度 / 类型 / 来源 ───────────
        severity_counts = [
            HealthWarning.query.filter_by(severity='critical').count(),
            HealthWarning.query.filter_by(severity='high').count(),
            HealthWarning.query.filter_by(severity='medium').count(),
            HealthWarning.query.filter_by(severity='low').count(),
        ]

        type_counts = [HealthWarning.query.filter_by(warning_type=k).count()
                       for k in ('high_bp','high_sugar','low_spo2')]

        source_counts = [HealthRecord.query.filter_by(source=k).count()
                         for k in ('device','manual','hospital','wechat')]

        stats = dict(
            elderly_count=elderly_count, record_count=record_count,
            warning_count=warning_count, resolved_count=resolved_count,
            pending_count=pending_count, resolve_rate=resolve_rate,
            months=months, monthly_record_counts=monthly_record_counts,
            monthly_warning_counts=monthly_warning_counts,
            severity_labels=['紧急','高危','中等','低危'],
            severity_counts=severity_counts,
            type_labels=['高血压','高血糖','低血氧'],
            type_counts=type_counts,
            source_labels=['设备上传','人工录入','医院同步','小程序'],
            source_counts=source_counts,
        )
        return render_template('analysis/hdfs_status.html', stats=stats)

    except Exception as e:
        import traceback
        traceback.print_exc()
        return render_template('analysis/hdfs_status.html',
                               stats=_empty_stats(),
                               error=str(e))


@analysis_bp.route('/smart_analysis')
@login_required
def smart_analysis():
    """智能分析中心 - 纯 Python 实现（替代 Spark 模拟页）"""
    import pandas as pd
    from models.models import Elderly, HealthRecord, HealthWarning

    try:
        # ── 尝试加载 utils.python_analysis（同学可能漏 push 的模块） ──
        try:
            from utils.python_analysis import run_analysis
            _has_analysis_module = True
        except ImportError as _ie:
            _has_analysis_module = False
            _import_err = str(_ie)

        # ── 从数据库加载完整数据 → DataFrame ─────
        elderly_rows = Elderly.query.with_entities(
            Elderly.id, Elderly.name, Elderly.age
        ).all()
        elderly_df = pd.DataFrame(elderly_rows, columns=['id', 'name', 'age'])

        rec_cols = ['id', 'elderly_id', 'record_date', 'systolic_bp',
                    'diastolic_bp', 'blood_sugar', 'spo2', 'bmi',
                    'heart_rate', 'source']
        rec_rows = HealthRecord.query.with_entities(
            HealthRecord.id, HealthRecord.elderly_id, HealthRecord.record_date,
            HealthRecord.systolic_bp, HealthRecord.diastolic_bp,
            HealthRecord.blood_sugar, HealthRecord.spo2, HealthRecord.bmi,
            HealthRecord.heart_rate, HealthRecord.source
        ).all()
        records_df = pd.DataFrame(rec_rows, columns=rec_cols)

        warn_rows = HealthWarning.query.with_entities(
            HealthWarning.id, HealthWarning.elderly_id,
            HealthWarning.warning_type, HealthWarning.severity,
            HealthWarning.is_resolved, HealthWarning.created_at
        ).all()
        warnings_df = pd.DataFrame(warn_rows, columns=[
            'id', 'elderly_id', 'warning_type', 'severity',
            'is_resolved', 'created_at'
        ])

        # ── 执行分析 ─────────────────────────
        if not _has_analysis_module:
            # 缺分析模块：返回纯错误页（不走 spark_status.html 模板，
            # 因为模板里 regression/cluster 等字段无 if 包裹会触发 UndefinedError）
            return render_template(
                'analysis/analysis_unavailable.html',
                error_msg=f'分析模块未就绪 ({_import_err})。请等待团队成员提交 utils/python_analysis.py 后再访问此页。'
            )

        result = run_analysis(elderly_df, records_df, warnings_df)

        return render_template('analysis/spark_status.html', analysis=result)

    except Exception as e:
        import traceback
        traceback.print_exc()
        return render_template('analysis/spark_status.html',
                               analysis={'error': str(e)})
