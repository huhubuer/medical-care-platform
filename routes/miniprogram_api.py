"""
小程序 API - Token 认证体系（供微信小程序调用）
===============================================
支持两类用户登录：
  1. 家属（FamilyMember）：通过手机号+关系登录，查看绑定老人的健康数据
  2. 老人（Elderly）：通过手机号登录，查看和管理自己的健康数据
"""
import secrets
from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request
from sqlalchemy import desc, func

from models.models import (Elderly, FamilyMember, FamilyViewLog,
                         HealthRecord, HealthWarning, KnowledgeArticle,
                         SchedulingProcessLog, SchedulingTask, ServiceType, db)

mp_bp = Blueprint('miniprogram', __name__)


# ─────────────────────────────────────────────
# 工具函数
# ─────────────────────────────────────────────

def _get_elderly_by_token(token):
    """通过 token 获取老人对象"""
    if not token:
        return None
    return Elderly.query.filter_by(token=token).first()


def _require_elderly():
    """强制要求老人 token 认证，返回 (elderly, None, None) 或 (None, error_response, status_code)"""
    token = request.headers.get('X-Auth-Token') or request.args.get('token', '')
    e = _get_elderly_by_token(token)
    if not e:
        return None, jsonify({'code': 401, 'msg': '未登录或token已失效'}), 401
    return e, None, None


def _get_family_by_token():
    """从请求头或参数中提取 token 并返回 FamilyMember 对象"""
    token = request.headers.get('X-Auth-Token') or request.args.get('token', '')
    if not token:
        return None
    return FamilyMember.query.filter_by(token=token).first()


def _require_family():
    """强制要求家属 token 认证，返回 (family, None, None) 或 (None, error_response, status_code)"""
    f = _get_family_by_token()
    if not f:
        return None, jsonify({'code': 401, 'msg': '未登录或token已失效'}), 401
    return f, None, None


def _resolve_user():
    """
    通用：尝试以老人或家属身份解析 token
    返回 (user_type, user_obj) 或 (None, None)
    user_type: 'elderly' | 'family'
    """
    token = request.headers.get('X-Auth-Token') or request.args.get('token', '')
    if not token:
        return None, None
    e = _get_elderly_by_token(token)
    if e:
        return 'elderly', e
    f = _get_family_by_token()
    if f:
        return 'family', f
    return None, None


def _get_elderly_ids_for_user(user_type, user_obj):
    """根据登录用户类型，返回其有权查看的老人 ID 列表"""
    if user_type == 'elderly':
        return [user_obj.id]
    else:
        members = FamilyMember.query.filter_by(phone=user_obj.phone).all()
        return list(set(m.elderly_id for m in members))


# ─────────────────────────────────────────────
# 1. 登录接口（支持老人 + 家属）
# ─────────────────────────────────────────────

@mp_bp.route('/mp/login', methods=['POST'])
def login():
    """
    通用登录接口，支持两类用户：
    1. 老人登录：{"phone": "138xxxx", "role": "elderly"}
    2. 家属登录：{"phone": "138xxxx", "role": "family", "relation": "儿子"}
    返回: {"code": 0, "token": "xxx", "role": "elderly|family", "data": {...}}
    """
    data = request.get_json() or {}
    phone = data.get('phone', '').strip()
    role = data.get('role', 'family').strip()

    if not phone:
        return jsonify({'code': 400, 'msg': '请输入手机号'}), 400

    if role == 'elderly':
        # ── 老人自己登录 ──
        elder = Elderly.query.filter_by(phone=phone).first()
        if not elder:
            return jsonify({'code': 404, 'msg': '未找到该手机号对应的老人信息，请联系管理员'}), 404

        if not elder.token or (elder.token_expire and elder.token_expire < datetime.now()):
            elder.token = secrets.token_hex(32)
            elder.token_expire = datetime.now() + timedelta(hours=24)
        db.session.commit()

        return jsonify({
            'code': 0, 'msg': '登录成功',
            'data': {
                'token': elder.token,
                'role': 'elderly',
                'elderly_id': elder.id,
                'elderly_name': elder.name,
                'name': elder.name,
                'age': elder.age,
                'gender': elder.gender or '',
                'health_status': elder.health_status or 'normal',
                'chronic_diseases': elder.get_chronic_diseases(),
            }
        })

    else:
        # ── 家属登录 ──
        relation = data.get('relation', '').strip()
        members = FamilyMember.query.filter_by(phone=phone).all()

        if not members:
            return jsonify({'code': 404, 'msg': '未找到该手机号绑定的家属信息，请联系管理员添加'}), 404

        if relation:
            members = [m for m in members if m.relation == relation]

        if not members:
            return jsonify({'code': 404, 'msg': f'未找到与"{relation}"匹配的家属信息'}), 404

        member = members[0]
        if not member.token or (member.token_expire and member.token_expire < datetime.now()):
            member.token = secrets.token_hex(32)
            member.token_expire = datetime.now() + timedelta(hours=24)
        member.last_view_time = datetime.now()
        db.session.commit()

        all_members = FamilyMember.query.filter_by(phone=phone).all()
        elderly_ids = list(set(m.elderly_id for m in all_members))
        elderly_list = []
        for e in Elderly.query.filter(Elderly.id.in_(elderly_ids)).all():
            latest = e.latest_record()
            elderly_list.append({
                'id': e.id,
                'name': e.name,
                'age': e.age,
                'gender': e.gender or '',
                'health_status': e.health_status or 'normal',
                'last_bp': f'{int(latest.systolic_bp)}/{int(latest.diastolic_bp)}' if latest else '--',
                'last_sugar': round(latest.blood_sugar, 1) if latest and latest.blood_sugar else '--',
                'last_hr': int(latest.heart_rate) if latest and latest.heart_rate else '--',
            })

        return jsonify({
            'code': 0, 'msg': '登录成功',
            'data': {
                'token': member.token,
                'role': 'family',
                'family_name': member.name,
                'elderly_list': elderly_list,
            }
        })


# ─────────────────────────────────────────────
# 2. 获取老人列表（自动识别登录身份）
# ─────────────────────────────────────────────

@mp_bp.route('/mp/elderly')
def get_elderly_list():
    """
    获取当前用户有权查看的老人列表
    - 老人登录：返回自己的信息
    - 家属登录：返回绑定的所有老人
    """
    user_type, user_obj = _resolve_user()
    if not user_obj:
        return jsonify({'code': 401, 'msg': '未登录或token已失效'}), 401

    if user_type == 'elderly':
        e = user_obj
        latest = e.latest_record()
        elderly_list = [{
            'id': e.id,
            'name': e.name,
            'age': e.age,
            'gender': e.gender or '',
            'health_status': e.health_status or 'normal',
            'care_level': e.care_level or 'self_care',
            'chronic_diseases': e.get_chronic_diseases(),
            'last_bp': f'{int(latest.systolic_bp)}/{int(latest.diastolic_bp)}' if latest else '--/--',
            'last_sugar': round(latest.blood_sugar, 1) if latest and latest.blood_sugar else None,
            'last_hr': int(latest.heart_rate) if latest and latest.heart_rate else None,
            'last_spo2': int(latest.spo2) if latest and latest.spo2 else None,
            'last_time': latest.record_date.strftime('%m-%d %H:%M') if latest else None,
            'warn_count': HealthWarning.query.filter_by(elderly_id=e.id, is_resolved=False).count(),
        }]
    else:
        members = FamilyMember.query.filter_by(phone=user_obj.phone).all()
        elderly_ids = list(set(m.elderly_id for m in members))
        elderly_list = []
        for e in Elderly.query.filter(Elderly.id.in_(elderly_ids)).all():
            latest = e.latest_record()
            warn_count = HealthWarning.query.filter_by(elderly_id=e.id, is_resolved=False).count()
            elderly_list.append({
                'id': e.id,
                'name': e.name,
                'age': e.age,
                'gender': e.gender or '',
                'health_status': e.health_status or 'normal',
                'care_level': e.care_level or 'self_care',
                'chronic_diseases': e.get_chronic_diseases(),
                'last_bp': f'{int(latest.systolic_bp)}/{int(latest.diastolic_bp)}' if latest else '--/--',
                'last_sugar': round(latest.blood_sugar, 1) if latest and latest.blood_sugar else None,
                'last_hr': int(latest.heart_rate) if latest and latest.heart_rate else None,
                'last_spo2': int(latest.spo2) if latest and latest.spo2 else None,
                'last_time': latest.record_date.strftime('%m-%d %H:%M') if latest else None,
                'warn_count': warn_count,
            })

    return jsonify({'code': 0, 'data': {'elderly_list': elderly_list}})


# ─────────────────────────────────────────────
# 3. 获取单个老人健康详情（自动识别登录身份）
# ─────────────────────────────────────────────

@mp_bp.route('/mp/elderly/<int:eid>')
def get_elderly_detail(eid):
    """获取老人详细健康数据，自动校验权限"""
    user_type, user_obj = _resolve_user()
    if not user_obj:
        return jsonify({'code': 401, 'msg': '未登录或token已失效'}), 401

    elderly = Elderly.query.get_or_404(eid)

    # 权限校验
    if user_type == 'elderly':
        if elderly.id != user_obj.id:
            return jsonify({'code': 403, 'msg': '无权限查看该老人数据'}), 403
    else:
        bound = FamilyMember.query.filter_by(phone=user_obj.phone, elderly_id=eid).first()
        if not bound:
            return jsonify({'code': 403, 'msg': '无权限查看该老人数据'}), 403

    latest = elderly.latest_record()

    # 近7天趋势数据
    seven_days_ago = datetime.now() - timedelta(days=7)
    records = (HealthRecord.query
               .filter(HealthRecord.elderly_id == eid,
                       HealthRecord.record_date >= seven_days_ago)
               .order_by(HealthRecord.record_date.asc())
               .all())

    trend = {
        'dates': [r.record_date.strftime('%m-%d') for r in records],
        'systolic': [r.systolic_bp for r in records],
        'diastolic': [r.diastolic_bp for r in records],
        'sugar': [r.blood_sugar for r in records],
        'heart_rate': [r.heart_rate for r in records],
    }

    current = {}
    if latest:
        current = {
            'systolic_bp': latest.systolic_bp,
            'diastolic_bp': latest.diastolic_bp,
            'heart_rate': latest.heart_rate,
            'blood_sugar': latest.blood_sugar,
            'spo2': latest.spo2,
            'bmi': round(latest.bmi, 1) if latest.bmi else None,
            'steps': latest.steps,
            'record_time': latest.record_date.strftime('%m-%d %H:%M'),
        }

    # 预警列表（含已处置）
    warnings = (HealthWarning.query
                .filter_by(elderly_id=eid)
                .order_by(desc(HealthWarning.is_resolved), desc(HealthWarning.created_at))
                .limit(20).all())

    warn_list = [{
        'id': w.id,
        'type': w.warning_type,
        'severity': w.severity,
        'message': w.message,
        'time': w.created_at.strftime('%m-%d %H:%M'),
        'is_resolved': bool(w.is_resolved),
    } for w in warnings]

    return jsonify({
        'code': 0,
        'data': {
            'id': elderly.id,
            'name': elderly.name,
            'age': elderly.age,
            'gender': elderly.gender or '',
            'chronic_diseases': elderly.get_chronic_diseases(),
            'health_status': elderly.health_status or 'normal',
            'care_level': elderly.care_level or 'self_care',
            'emergency_contact': elderly.emergency_contact or '',
            'emergency_phone': elderly.emergency_phone or '',
            'current': current,
            'trend': trend,
            'warnings': warn_list,
        }
    })


# ─────────────────────────────────────────────
# 4. 预警列表（自动识别登录身份）
# ─────────────────────────────────────────────

@mp_bp.route('/mp/warnings')
def get_warnings():
    """获取当前用户有权查看的预警列表"""
    user_type, user_obj = _resolve_user()
    if not user_obj:
        return jsonify({'code': 401, 'msg': '未登录或token已失效'}), 401

    elderly_ids = _get_elderly_ids_for_user(user_type, user_obj)

    warnings = (HealthWarning.query
                .filter(HealthWarning.elderly_id.in_(elderly_ids))
                .order_by(desc(HealthWarning.created_at))
                .limit(100).all())

    unresolved_count = sum(1 for w in warnings if not w.is_resolved)
    severity_order = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}
    warn_list = [{
        'id': w.id,
        'elderly_id': w.elderly_id,
        'elderly_name': w.elderly.name,
        'type': w.warning_type,
        'severity': w.severity,
        'message': w.message,
        'time': w.created_at.strftime('%m-%d %H:%M'),
        'is_resolved': bool(w.is_resolved),
    } for w in warnings]
    warn_list.sort(key=lambda x: severity_order.get(x['severity'], 99))

    return jsonify({
        'code': 0,
        'data': {
            'total': len(warn_list),
            'unresolved': unresolved_count,
            'warnings': warn_list,
        }
    })


# ─────────────────────────────────────────────
# 5. 知识库文章列表（小程序端查看）
# ─────────────────────────────────────────────

@mp_bp.route('/mp/knowledge')
def get_knowledge_list():
    """
    小程序端查看知识库文章列表
    参数: ?category=高血压&keyword=饮食&page=1&per_page=10
    """
    category = request.args.get('category', '').strip()
    keyword = request.args.get('keyword', '').strip()
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 10))

    q = KnowledgeArticle.query.filter_by(is_published=True)
    if category:
        q = q.filter(KnowledgeArticle.category == category)
    if keyword:
        q = q.filter(KnowledgeArticle.title.contains(keyword) |
                     KnowledgeArticle.content.contains(keyword))
    q = q.order_by(desc(KnowledgeArticle.created_at))

    total = q.count()
    articles = q.offset((page - 1) * per_page).limit(per_page).all()

    category_list = db.session.query(KnowledgeArticle.category, func.count()).filter_by(
        is_published=True).group_by(KnowledgeArticle.category).all()

    return jsonify({
        'code': 0,
        'data': {
            'total': total,
            'page': page,
            'per_page': per_page,
            'categories': [{'name': c, 'count': n} for c, n in category_list],
            'articles': [{
                'id': a.id,
                'title': a.title,
                'category': a.category,
                'source': a.source or '',
                'summary': (a.content or '')[:100] + '...' if a.content and len(a.content) > 100 else (a.content or ''),
                'view_count': a.view_count or 0,
                'publish_date': a.created_at.strftime('%Y-%m-%d') if a.created_at else '',
            } for a in articles],
        }
    })


@mp_bp.route('/mp/knowledge/<int:aid>')
def get_knowledge_detail(aid):
    """小程序端查看知识库文章详情"""
    article = KnowledgeArticle.query.get_or_404(aid)
    article.view_count = (article.view_count or 0) + 1
    db.session.commit()

    return jsonify({
        'code': 0,
        'data': {
            'id': article.id,
            'title': article.title,
            'category': article.category,
            'source': article.source or '',
            'content': article.content or '',
            'view_count': article.view_count,
            'publish_date': article.created_at.strftime('%Y-%m-%d') if article.created_at else '',
        }
    })


# ─────────────────────────────────────────────
# 6. 上传/录入健康数据（老人或家属均可）
# ─────────────────────────────────────────────

@mp_bp.route('/mp/health-record', methods=['POST'])
def upload_health_record():
    """
    小程序端录入健康数据
    请求体: {
        "elderly_id": 1,
        "systolic_bp": 125, "diastolic_bp": 80,
        "blood_sugar": 5.8, "heart_rate": 72,
        "spo2": 98, "bmi": 23.5, "steps": 3200
    }
    权限: 老人只能录自己的；家属只能录绑定的老人
    """
    user_type, user_obj = _resolve_user()
    if not user_obj:
        return jsonify({'code': 401, 'msg': '未登录或token已失效'}), 401

    data = request.get_json() or {}
    eid = data.get('elderly_id')
    if not eid:
        return jsonify({'code': 400, 'msg': '缺少 elderly_id'}), 400

    # 权限校验
    elderly_ids = _get_elderly_ids_for_user(user_type, user_obj)
    if eid not in elderly_ids:
        return jsonify({'code': 403, 'msg': '无权限为该老人录入数据'}), 403

    # 数据范围校验
    bp_sys = data.get('systolic_bp')
    bp_dia = data.get('diastolic_bp')
    hr = data.get('heart_rate')
    bs = data.get('blood_sugar')
    spo2 = data.get('spo2')

    if bp_sys and (bp_sys < 60 or bp_sys > 250):
        return jsonify({'code': 400, 'msg': '收缩压数值异常，请重新确认'}), 400
    if bp_dia and (bp_dia < 40 or bp_dia > 150):
        return jsonify({'code': 400, 'msg': '舒张压数值异常，请重新确认'}), 400
    if hr and (hr < 40 or hr > 200):
        return jsonify({'code': 400, 'msg': '心率数值异常，请重新确认'}), 400
    if bs and (bs < 2 or bs > 30):
        return jsonify({'code': 400, 'msg': '血糖数值异常，请重新确认'}), 400
    if spo2 and (spo2 < 80 or spo2 > 100):
        return jsonify({'code': 400, 'msg': '血氧数值异常，请重新确认'}), 400

    record = HealthRecord(
        elderly_id=eid,
        record_date=datetime.now(),
        source='wechat',
        systolic_bp=bp_sys,
        diastolic_bp=bp_dia,
        heart_rate=hr,
        blood_sugar=bs,
        spo2=spo2,
        bmi=data.get('bmi'),
        steps=data.get('steps'),
        notes=data.get('notes', '小程序录入'),
    )
    db.session.add(record)

    # 自动触发预警判断
    _auto_check_warning(eid, record)
    db.session.commit()

    return jsonify({'code': 0, 'msg': '健康数据录入成功', 'data': {'record_id': record.id}})


# ─────────────────────────────────────────────
# 7. 服务派单列表（小程序端查看）
# ─────────────────────────────────────────────

@mp_bp.route('/mp/dispatch')
def get_dispatch_list():
    """获取服务工单/派单记录（与网页端调度任务管理数据联通）"""
    user_type, user_obj = _resolve_user()
    if not user_obj:
        return jsonify({'code': 401, 'msg': '未登录或token已失效'}), 401

    elderly_ids = _get_elderly_ids_for_user(user_type, user_obj)
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))

    q = SchedulingTask.query.filter(SchedulingTask.elderly_id.in_(elderly_ids))
    total = q.count()
    tasks = q.order_by(desc(SchedulingTask.created_at)).offset((page - 1) * per_page).limit(per_page).all()

    status_map = {
        'pending': '待派单', 'assigned': '已派单',
        'in_progress': '进行中', 'completed': '已完成', 'cancelled': '已取消'
    }
    priority_map = { 'low': '低', 'normal': '中', 'high': '高', 'urgent': '紧急' }

    task_list = [{
        'id': t.id,
        'task_no': t.task_no,
        'elderly_name': t.elderly.name if t.elderly else '?',
        'service_type': t.service_type.name if t.service_type else '-',
        'status': t.status,
        'status_text': status_map.get(t.status, t.status),
        'priority': t.priority,
        'priority_text': priority_map.get(t.priority, t.priority),
        'scheduled_date': t.scheduled_date.strftime('%Y-%m-%d') if t.scheduled_date else '',
        'provider_name': t.provider.name if t.provider else '-',
        'final_score': round(t.final_score, 1) if t.final_score else '-',
        'created_at': t.created_at.strftime('%Y-%m-%d %H:%M') if t.created_at else '',
    } for t in tasks]

    return jsonify({
        'code': 0, 'data': {
            'total': total, 'page': page,
            'per_page': per_page, 'tasks': task_list
        }
    })


@mp_bp.route('/mp/service-types')
def get_service_types():
    """获取可用服务类型列表"""
    types = ServiceType.query.filter_by(is_active=True).all()
    return jsonify({'code': 0, 'data': {
        'types': [{'id': t.id, 'name': t.name, 'category': t.category} for t in types]
    }})


@mp_bp.route('/mp/dispatch', methods=['POST'])
def create_dispatch():
    """小程序端创建服务工单"""
    user_type, user_obj = _resolve_user()
    if not user_obj:
        return jsonify({'code': 401, 'msg': '未登录或token已失效'}), 401

    data = request.get_json() or {}
    eid = data.get('elderly_id')
    sid = data.get('service_type_id')
    sdate = data.get('scheduled_date')
    remark = data.get('remark', '小程序创建')

    if not all([eid, sid, sdate]):
        return jsonify({'code': 400, 'msg': '缺少必要参数(elderly_id/service_type_id/scheduled_date)'}), 400

    elderly_ids = _get_elderly_ids_for_user(user_type, user_obj)
    if eid not in elderly_ids:
        return jsonify({'code': 403, 'msg': '无权限为该老人创建工单'}), 403

    # 生成工单编号
    today_str = datetime.now().strftime('%Y%m%d')
    latest = SchedulingTask.query.filter(SchedulingTask.task_no.like(f'DD{today_str}%')).order_by(desc(SchedulingTask.task_no)).first()
    seq = 1
    if latest:
        try: seq = int(latest.task_no[10:]) + 1
        except: pass

    task = SchedulingTask(
        task_no=f'DD{today_str}{seq:04d}',
        elderly_id=eid,
        service_type_id=sid,
        status='pending',
        priority=data.get('priority', 'normal'),
        scheduled_date=datetime.strptime(sdate, '%Y-%m-%d').date(),
        scheduled_time_slot=data.get('time_slot', ''),
        address=data.get('address', ''),
        remark=remark,
    )
    db.session.add(task)
    db.session.flush()  # 获取 task.id

    # 同步写入过程日志，确保调度过程跟踪可见
    log = SchedulingProcessLog(
        task_id=task.id,
        from_status=None,
        to_status='pending',
        operator_id=getattr(user_obj, 'id', 0),
        operator_name=getattr(user_obj, 'name', '小程序用户') if hasattr(user_obj, 'name') else '小程序用户',
        action='创建',
        note=f'小程序创建工单{remark and ("：" + remark) or ""}',
    )
    db.session.add(log)
    db.session.commit()

    return jsonify({'code': 0, 'msg': '工单创建成功', 'data': {'id': task.id, 'task_no': task.task_no}})


def _auto_check_warning(elderly_id, record):
    """
    自动检查并生成预警（与网页端逻辑一致）
    血压/血糖/心率/血氧超标时自动写入 health_warnings 表
    """
    warnings_to_add = []

    if record.systolic_bp and record.systolic_bp >= 140:
        warnings_to_add.append({
            'type': 'high_bp', 'severity': 'high',
            'message': f'收缩压偏高：{int(record.systolic_bp)} mmHg（正常<140）'
        })
    elif record.systolic_bp and record.systolic_bp <= 90:
        warnings_to_add.append({
            'type': 'low_bp', 'severity': 'medium',
            'message': f'收缩压偏低：{int(record.systolic_bp)} mmHg（正常>90）'
        })

    if record.blood_sugar and record.blood_sugar >= 7.0:
        warnings_to_add.append({
            'type': 'high_sugar', 'severity': 'high',
            'message': f'血糖偏高：{record.blood_sugar} mmol/L（空腹正常<7.0）'
        })

    if record.heart_rate and (record.heart_rate >= 100 or record.heart_rate <= 50):
        sev = 'high' if record.heart_rate >= 120 or record.heart_rate <= 40 else 'medium'
        warnings_to_add.append({
            'type': 'abnormal_hr', 'severity': sev,
            'message': f'心率异常：{int(record.heart_rate)} bpm'
        })

    if record.spo2 and record.spo2 < 94:
        sev = 'critical' if record.spo2 < 90 else 'high'
        warnings_to_add.append({
            'type': 'low_spo2', 'severity': sev,
            'message': f'血氧偏低：{int(record.spo2)}%（正常≥94%）'
        })

    for w in warnings_to_add:
        db.session.add(HealthWarning(
            elderly_id=elderly_id,
            record_id=record.id,
            warning_type=w['type'],
            severity=w['severity'],
            message=w['message'],
        ))
