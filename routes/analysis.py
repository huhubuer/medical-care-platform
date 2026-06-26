"""
Analysis blueprint - 数据分析 + 大数据层
"""
from flask import Blueprint, jsonify, render_template
from flask_login import login_required

analysis_bp = Blueprint('analysis', __name__)


@analysis_bp.route('/analysis')
@login_required
def index():
    """数据分析页 - 慢病风险预测、聚类、Spark/HDFS结果展示"""
    return render_template('analysis/index.html')


@analysis_bp.route('/hdfs_status')
@login_required
def hdfs_status():
    """HDFS 状态页"""
    from utils.hdfs_utils import HDFSClient
    try:
        client = HDFSClient()
        ok = client.check_available()
        return render_template('analysis/hdfs_status.html', available=ok)
    except Exception as e:
        return render_template('analysis/hdfs_status.html', available=False, error=str(e))


@analysis_bp.route('/spark_status')
@login_required
def spark_status():
    """Spark 任务页"""
    return render_template('analysis/spark_status.html')
