"""
Analysis blueprint - 数据分析
"""
from flask import Blueprint, render_template
from flask_login import login_required

analysis_bp = Blueprint('analysis', __name__)


@analysis_bp.route('/analysis')
@login_required
def index():
    """数据分析页 - 慢病风险预测、聚类、Spark/HDFS结果展示"""
    return render_template('analysis/index.html')
