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
    from utils.hdfs_utils import get_hdfs_status
    try:
        status = get_hdfs_status()
        return render_template('analysis/hdfs_status.html', status=status)
    except Exception as e:
        # 兜底：连接失败/数据获取异常时返回空状态
        return render_template('analysis/hdfs_status.html', status={
            'connected': False,
            'cluster': {'live_nodes': 0, 'total_nodes': 0, 'namenode': 'unavailable'},
            'storage': {'usage_percent': 0, 'used_capacity_gb': 0, 'remaining_capacity_gb': 0},
            'paths': {},
            'error': str(e),
        })


@analysis_bp.route('/spark_status')
@login_required
def spark_status():
    """Spark 任务页"""
    return render_template('analysis/spark_status.html')
