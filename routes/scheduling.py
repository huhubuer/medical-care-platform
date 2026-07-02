"""
决策调度系统 - 5 个子模块
========================================
1. 基础数据管理  /scheduling/basedata
2. 决策分析管理  /scheduling/analysis
3. 调度过程管理  /scheduling/process
4. 调度模型管理  /scheduling/models
5. 调度任务管理  /scheduling/tasks
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from datetime import datetime, date
import random, string

from models.models import db, ServiceType, SchedulingTask, SchedulingModel, SchedulingProcessLog
from models.models import Elderly, ServiceProvider

scheduling_bp = Blueprint('scheduling', __name__, template_folder='../templates')


# ─────────────────────────────────────────────
# 工具函数
# ─────────────────────────────────────────────
def _gen_task_no():
    """生成工单编号：DD + 日期 + 4位随机"""
    date_str = datetime.now().strftime('%Y%m%d')
    rand = ''.join(random.choices(string.digits, k=4))
    return f'DD{date_str}{rand}'


# ══════════════════════════════════════════════
# 1. 调度任务管理（核心模块，放最前面）
# ══════════════════════════════════════════════
@scheduling_bp.route('/scheduling/tasks')
@login_required
def tasks_list():
    """工单列表"""
    status = request.args.get('status', '')
    keyword = request.args.get('keyword', '')
    page = request.args.get('page', 1, type=int)

    query = SchedulingTask.query
    # 用 outerjoin 避免空表导致查询失败
    query = query.outerjoin(Elderly, SchedulingTask.elderly_id == Elderly.id)
    query = query.outerjoin(ServiceType, SchedulingTask.service_type_id == ServiceType.id)

    if status:
        query = query.filter(SchedulingTask.status == status)
    if keyword:
        query = query.filter(Elderly.name.contains(keyword))

    pagination = query.order_by(SchedulingTask.created_at.desc()).paginate(
        page=page, per_page=15, error_out=False)
    tasks = pagination.items

    # 状态分布（用于统计卡片）
    from sqlalchemy import func
    status_dist = dict(db.session.query(
        SchedulingTask.status, func.count(SchedulingTask.id)
    ).group_by(SchedulingTask.status).all())

    # 下拉数据
    elderly_list = Elderly.query.filter_by(health_status='normal').limit(50).all()
    service_types = ServiceType.query.filter_by(is_active=True).all()
    providers = ServiceProvider.query.all()

    return render_template('scheduling/tasks_list.html',
                           tasks=tasks, pagination=pagination,
                           status=status, keyword=keyword,
                           status_dist=status_dist,
                           elderly_list=elderly_list,
                           service_types=service_types,
                           providers=providers)


@scheduling_bp.route('/scheduling/tasks/create', methods=['POST'])
@login_required
def tasks_create():
    """创建工单"""
    elderly_id = request.form.get('elderly_id', type=int)
    service_type_id = request.form.get('service_type_id', type=int)
    scheduled_date = request.form.get('scheduled_date')
    time_slot = request.form.get('time_slot', '')
    address = request.form.get('address', '')
    remark = request.form.get('remark', '')
    priority = request.form.get('priority', 'normal')

    task = SchedulingTask(
        task_no=_gen_task_no(),
        elderly_id=elderly_id,
        service_type_id=service_type_id,
        status='pending',
        priority=priority,
        scheduled_date=datetime.strptime(scheduled_date, '%Y-%m-%d').date() if scheduled_date else None,
        scheduled_time_slot=time_slot,
        address=address,
        remark=remark,
        created_by=current_user.id,
    )
    db.session.add(task)
    db.session.flush()

    # 写过程日志
    log = SchedulingProcessLog(
        task_id=task.id, from_status='', to_status='pending',
        operator_id=current_user.id, operator_name=current_user.name,
        action='创建', note=f'创建工单 {task.task_no}'
    )
    db.session.add(log)
    db.session.commit()
    flash(f'工单 {task.task_no} 创建成功', 'success')
    return redirect(url_for('scheduling.tasks_list'))


@scheduling_bp.route('/scheduling/tasks/<int:tid>/assign', methods=['POST'])
@login_required
def tasks_assign(tid):
    """派单（自动计算得分）"""
    task = SchedulingTask.query.get_or_404(tid)
    provider_id = request.form.get('provider_id', type=int)

    if task.status != 'pending':
        flash('只能对待派单状态的工单进行派单', 'warning')
        return redirect(url_for('scheduling.tasks_list'))

    # 获取启用的调度模型
    model = SchedulingModel.query.filter_by(is_active=True).first()

    # 计算得分（简化版）
    if model:
        # 距离得分（随机模拟，实际应计算真实距离）
        import random
        dist_score = round(random.uniform(60, 100), 1)
        rating_score = round(float(task.provider.rating * 20 if task.provider else 80), 1)
        workload_score = round(random.uniform(50, 100), 1)
        final = (dist_score * model.weight_distance +
                 rating_score * model.weight_rating +
                 workload_score * model.weight_workload)
    else:
        dist_score, rating_score, workload_score = 80.0, 80.0, 80.0
        final = 80.0

    task.provider_id = provider_id
    task.status = 'assigned'
    task.distance_score = dist_score
    task.rating_score = rating_score
    task.workload_score = workload_score
    task.final_score = round(final, 1)
    task.assigned_at = datetime.now()

    log = SchedulingProcessLog(
        task_id=task.id, from_status='pending', to_status='assigned',
        operator_id=current_user.id, operator_name=current_user.name,
        action='派单', note=f'派单至服务商 ID={provider_id}，得分={round(final, 1)}'
    )
    db.session.add(log)
    db.session.commit()
    flash(f'工单 {task.task_no} 已派单', 'success')
    return redirect(url_for('scheduling.tasks_list'))


@scheduling_bp.route('/scheduling/tasks/<int:tid>/start', methods=['POST'])
@login_required
def tasks_start(tid):
    """开始服务"""
    task = SchedulingTask.query.get_or_404(tid)
    if task.status != 'assigned':
        flash('只能对已派单的工单开始服务', 'warning')
        return redirect(url_for('scheduling.tasks_list'))

    task.status = 'in_progress'
    task.started_at = datetime.now()

    log = SchedulingProcessLog(
        task_id=task.id, from_status='assigned', to_status='in_progress',
        operator_id=current_user.id, operator_name=current_user.name,
        action='开始服务', note='服务人员确认开始'
    )
    db.session.add(log)
    db.session.commit()
    flash(f'工单 {task.task_no} 已开始服务', 'success')
    return redirect(url_for('scheduling.tasks_list'))


@scheduling_bp.route('/scheduling/tasks/<int:tid>/complete', methods=['POST'])
@login_required
def tasks_complete(tid):
    """完成工单"""
    task = SchedulingTask.query.get_or_404(tid)
    if task.status != 'in_progress':
        flash('只能对进行中的工单完成', 'warning')
        return redirect(url_for('scheduling.tasks_list'))

    task.status = 'completed'
    task.completed_at = datetime.now()

    log = SchedulingProcessLog(
        task_id=task.id, from_status='in_progress', to_status='completed',
        operator_id=current_user.id, operator_name=current_user.name,
        action='完成', note='服务完成'
    )
    db.session.add(log)
    db.session.commit()
    flash(f'工单 {task.task_no} 已完成', 'success')
    return redirect(url_for('scheduling.tasks_list'))


@scheduling_bp.route('/scheduling/tasks/<int:tid>/cancel', methods=['POST'])
@login_required
def tasks_cancel(tid):
    """取消工单"""
    task = SchedulingTask.query.get_or_404(tid)
    if task.status in ('completed', 'cancelled'):
        flash('该工单不能取消', 'warning')
        return redirect(url_for('scheduling.tasks_list'))

    task.status = 'cancelled'

    log = SchedulingProcessLog(
        task_id=task.id, from_status=task.status, to_status='cancelled',
        operator_id=current_user.id, operator_name=current_user.name,
        action='取消', note=request.form.get('note', '用户取消')
    )
    db.session.add(log)
    db.session.commit()
    flash(f'工单 {task.task_no} 已取消', 'success')
    return redirect(url_for('scheduling.tasks_list'))


@scheduling_bp.route('/scheduling/tasks/<int:tid>/score', methods=['POST'])
@login_required
def tasks_score(tid):
    """服务评分（仅已完成工单可评）"""
    task = SchedulingTask.query.get_or_404(tid)
    if task.status != 'completed':
        flash('只能对已完成的工单进行评分', 'warning')
        return redirect(url_for('scheduling.tasks_list'))

    score = request.form.get('score', type=float)
    if not score or score < 0 or score > 100:
        flash('请输入有效的评分（0-100）', 'warning')
        return redirect(url_for('scheduling.tasks_list'))

    task.final_score = round(score, 1)

    # 更新服务商平均评分
    if task.provider:
        provider = task.provider
        completed_tasks = SchedulingTask.query.filter_by(
            provider_id=provider.id, status='completed'
        ).filter(SchedulingTask.final_score.isnot(None)).all()
        total = sum(t.final_score for t in completed_tasks)
        provider.rating = round(total / len(completed_tasks), 1) if completed_tasks else 5.0

    log = SchedulingProcessLog(
        task_id=task.id, from_status='completed', to_status='completed',
        operator_id=current_user.id, operator_name=current_user.name,
        action='评分', note=f'评分: {score}分'
    )
    db.session.add(log)
    db.session.commit()
    flash(f'工单 {task.task_no} 评分成功：{score}分', 'success')
    return redirect(url_for('scheduling.tasks_list'))


# ══════════════════════════════════════════════
# 2. 基础数据管理 + 调度模型管理（合并到一个页面）
# ══════════════════════════════════════════════
@scheduling_bp.route('/scheduling/basedata')
@login_required
def basedata():
    """基础与模型管理主页 - 顶部 Tab 切换 服务类型 / 调度模型"""
    service_types = ServiceType.query.order_by(ServiceType.id).all()
    models = SchedulingModel.query.order_by(SchedulingModel.id).all()
    return render_template('scheduling/basedata.html',
                           service_types=service_types,
                           models=models)


# —— 旧 /scheduling/models 入口保留,重定向到合并页的 model Tab ——
@scheduling_bp.route('/scheduling/models')
@login_required
def models_list():
    """调度模型管理 - 重定向到合并页(保留旧 URL 兼容性)"""
    return redirect(url_for('scheduling.basedata', tab='model'))


@scheduling_bp.route('/scheduling/basedata/service_type/add', methods=['POST'])
@login_required
def basedata_service_type_add():
    """添加服务类型"""
    name = request.form.get('name', '').strip()
    category = request.form.get('category', '').strip()
    duration = request.form.get('estimated_duration', 60, type=int)

    if not name:
        flash('服务类型名称不能为空', 'danger')
        return redirect(url_for('scheduling.basedata'))

    if ServiceType.query.filter_by(name=name).first():
        flash(f'服务类型「{name}」已存在', 'warning')
        return redirect(url_for('scheduling.basedata'))

    st = ServiceType(name=name, category=category, estimated_duration=duration, is_active=True)
    db.session.add(st)
    db.session.commit()
    flash(f'服务类型「{name}」添加成功', 'success')
    return redirect(url_for('scheduling.basedata'))


@scheduling_bp.route('/scheduling/basedata/service_type/<int:sid>/toggle', methods=['POST'])
@login_required
def basedata_service_type_toggle(sid):
    """启用/停用服务类型"""
    st = ServiceType.query.get_or_404(sid)
    st.is_active = not st.is_active
    db.session.commit()
    status = '启用' if st.is_active else '停用'
    flash(f'服务类型「{st.name}」已{status}', 'success')
    return redirect(url_for('scheduling.basedata'))


# ══════════════════════════════════════════════
# 3. 决策分析管理
# ══════════════════════════════════════════════
@scheduling_bp.route('/scheduling/analysis')
@login_required
def scheduling_analysis():
    """调度决策分析页"""
    from sqlalchemy import func

    # 工单状态分布
    status_dist = db.session.query(
        SchedulingTask.status, func.count(SchedulingTask.id)
    ).group_by(SchedulingTask.status).all()

    # 今日工单数（SQLite 用 func.date 提取日期）
    today = date.today()
    today_str = today.strftime('%Y-%m-%d')
    today_count = SchedulingTask.query.filter(
        func.date(SchedulingTask.created_at) == today_str
    ).count()

    # 完成率
    total = SchedulingTask.query.count()
    completed = SchedulingTask.query.filter_by(status='completed').count()
    completion_rate = round(completed / total * 100, 1) if total > 0 else 0

    # 近7天工单趋势（SQLite 兼容写法）
    from datetime import timedelta
    week_ago_str = (today - timedelta(days=6)).strftime('%Y-%m-%d')
    daily_count = db.session.query(
        func.date(SchedulingTask.created_at).label('dt'),
        func.count(SchedulingTask.id)
    ).filter(func.date(SchedulingTask.created_at) >= week_ago_str
    ).group_by('dt').all()

    # 兼容 MySQL：func.date 返回 date 对象，转为 MM-DD 格式字符串
    daily_count_str = [(d[0].strftime('%m-%d') if hasattr(d[0], 'strftime') else str(d[0])[5:], d[1]) for d in daily_count]

    # 服务商接单排行
    provider_rank = db.session.query(
        ServiceProvider.name,
        func.count(SchedulingTask.id).label('cnt')
    ).join(SchedulingTask, SchedulingTask.provider_id == ServiceProvider.id
    ).filter(SchedulingTask.status == 'completed'
    ).group_by(ServiceProvider.id).order_by(func.count(SchedulingTask.id).desc()).limit(5).all()

    return render_template('scheduling/analysis.html',
                           status_dist=dict(status_dist),
                           today_count=today_count,
                           total=total,
                           completed=completed,
                           completion_rate=completion_rate,
                           daily_count=daily_count_str,
                           provider_rank=provider_rank)


# ══════════════════════════════════════════════
# 4. 调度过程管理
# ══════════════════════════════════════════════
@scheduling_bp.route('/scheduling/process')
@login_required
def process_list():
    """调度过程跟踪列表 - 按工单分组展示"""
    from collections import OrderedDict

    task_id = request.args.get('task_id', type=int)
    action = request.args.get('action', '')
    status_filter = request.args.get('status', '')

    # ── 状态配置（服务端渲染用）────────────────────
    STATUS_CFG = {
        'pending':     {'text': '待派单',   'color': '#9E9E9E', 'bg': '#F5F5F5',
                        'icon': 'clock'},
        'assigned':    {'text': '已派单',   'color': '#1976D2', 'bg': '#E3F2FD',
                        'icon': 'send'},
        'in_progress': {'text': '进行中',   'color': '#E65100', 'bg': '#FFF3E0',
                        'icon': 'play-circle'},
        'completed':   {'text': '已完成',   'color': '#2E7D32', 'bg': '#E8F5E9',
                        'icon': 'check-circle'},
        'cancelled':   {'text': '已取消',   'color': '#616161', 'bg': '#EEEEEE',
                        'icon': 'x-circle'},
    }
    ACTION_CFG = {
        '创建':     {'icon': 'plus-circle',       'color': '#1565C0'},
        '派单':     {'icon': 'send-fill',          'color': '#0288D1'},
        '开始服务':  {'icon': 'play-circle-fill',   'color': '#E65100'},
        '完成':     {'icon': 'check-circle-fill',  'color': '#4CAF50'},
        '取消':     {'icon': 'x-circle-fill',      'color': '#757575'},
    }

    query = SchedulingProcessLog.query.join(SchedulingTask)

    if task_id:
        query = query.filter(SchedulingProcessLog.task_id == task_id)
    if action:
        query = query.filter(SchedulingProcessLog.action == action)
    if status_filter:
        query = query.filter(SchedulingTask.status == status_filter)

    logs = query.order_by(SchedulingProcessLog.created_at.desc()).limit(300).all()

    # ── 按工单分组（保持最新活动时间排序）─────────────
    grouped = OrderedDict()
    for log in logs:
        tid = log.task_id
        if tid not in grouped:
            grouped[tid] = {
                'task': log.task,
                'logs': [],
                'effective_status': None,   # 从最后一条日志推导
            }
        grouped[tid]['logs'].append(log)

    # 每个工单：按时间正序排列 + 推导有效状态（取最后一条 to_status）
    for g in grouped.values():
        g['logs'].sort(key=lambda x: x.created_at)
        last_log = g['logs'][-1]
        g['effective_status'] = last_log.to_status or (g['task'].status or 'pending')

    # 工单列表（用于筛选下拉）
    tasks = SchedulingTask.query.order_by(SchedulingTask.id.desc()).limit(50).all()

    return render_template('scheduling/process.html',
                           grouped=grouped, tasks=tasks,
                           task_id=task_id, action=action,
                           status_filter=status_filter,
                           STATUS_CFG=STATUS_CFG, ACTION_CFG=ACTION_CFG)


# ══════════════════════════════════════════════
# 5. 调度模型管理（CRUD 路由保留）
# ══════════════════════════════════════════════
@scheduling_bp.route('/scheduling/models/create', methods=['POST'])
@login_required
def models_create():
    """创建调度模型"""
    name = request.form.get('name', '').strip()
    desc = request.form.get('description', '').strip()
    w_dist = request.form.get('weight_distance', 0.4, type=float)
    w_rating = request.form.get('weight_rating', 0.3, type=float)
    w_workload = request.form.get('weight_workload', 0.3, type=float)

    # 归一化
    total = w_dist + w_rating + w_workload
    if total <= 0:
        flash('权重之和必须大于0', 'danger')
        return redirect(url_for('scheduling.models_list'))
    w_dist, w_rating, w_workload = w_dist/total, w_rating/total, w_workload/total

    m = SchedulingModel(
        name=name, description=desc,
        weight_distance=round(w_dist, 2),
        weight_rating=round(w_rating, 2),
        weight_workload=round(w_workload, 2),
        is_active=False
    )
    db.session.add(m)
    db.session.commit()
    flash(f'调度模型「{name}」创建成功', 'success')
    return redirect(url_for('scheduling.models_list'))


@scheduling_bp.route('/scheduling/models/<int:mid>/activate', methods=['POST'])
@login_required
def models_activate(mid):
    """启用某个模型（同时停用其他）"""
    SchedulingModel.query.update({'is_active': False})
    m = SchedulingModel.query.get_or_404(mid)
    m.is_active = True
    db.session.commit()
    flash(f'调度模型「{m.name}」已启用', 'success')
    return redirect(url_for('scheduling.models_list'))


@scheduling_bp.route('/scheduling/models/<int:mid>/delete', methods=['POST'])
@login_required
def models_delete(mid):
    """删除调度模型"""
    m = SchedulingModel.query.get_or_404(mid)
    if m.is_active:
        flash('不能删除正在使用的模型，请先停用', 'danger')
        return redirect(url_for('scheduling.models_list'))
    db.session.delete(m)
    db.session.commit()
    flash(f'调度模型「{m.name}」已删除', 'success')
    return redirect(url_for('scheduling.models_list'))
