"""
小程序 API - Token 认证体系（供微信小程序调用）
===============================================
家属通过手机号+关系登录，获取 Token 后查看绑定老人的健康数据
"""
import json
import secrets
from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request
from sqlalchemy import desc

from models.models import (Elderly, FamilyMember, FamilyViewLog,
                            HealthRecord, HealthWarning, db)

mp_bp = Blueprint('miniprogram', __name__)


def _get_family_by_token():
    """从请求头或参数中提取 token 并返回 FamilyMember 对象"""
    token = request.headers.get('X-Auth-Token') or request.args.get('token', '')
    if not token:
        return None
    return FamilyMember.query.filter_by(token=token).first()


def _require_family():
    """装饰器：强制要求 token 认证"""
    f = _get_family_by_token()
    if not f:
        return None, jsonify({'code': 401, 'msg': '未登录或token已失效'}), 401
    return f, None, None


# ═══════════════════════════════════════════════════════
# 1. 家属登录
# ═══════════════════════════════════════════════════════
@mp_bp.route('/mp/login', methods=['POST'])
def login():
    """
    家属登录接口
    请求体: {"phone": "138xxxx", "relation": "儿子"}
    返回:   {"code": 0, "token": "xxx", "elderly_list": [...]}
    """
    data = request.get_json() or {}
    phone = data.get('phone', '').strip()
    relation = data.get('relation', '').strip()

    if not phone:
        return jsonify({'code': 400, 'msg': '请输入手机号'}), 400

    # 按手机号查找家属
    members = FamilyMember.query.filter_by(phone=phone).all()

    if not members:
        return jsonify({'code': 404, 'msg': '未找到该手机号绑定的家属信息，请联系管理员添加'}), 404

    # 如果指定了关系，进一步筛选
    if relation:
        members = [m for m in members if m.relation == relation]

    if not members:
        return jsonify({'code': 404, 'msg': f'未找到与"{relation}"匹配的家属信息'}), 404

    # 取第一个匹配的家属，生成/更新 token（24小时有效）
    member = members[0]
    if not member.token or (member.token_expire and member.token_expire < datetime.now()):
        member.token = secrets.token_hex(32)
        member.token_expire = datetime.now() + timedelta(hours=24)

    member.last_view_time = datetime.now()
    db.session.commit()

    # 查询该家属绑定的所有老人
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
        'code': 0,
        'msg': '登录成功',
        'data': {
            'token': member.token,
            'family_name': member.name,
            'elderly_list': elderly_list,
        }
    })


# ═══════════════════════════════════════════════════════
# 2. 获取绑定老人列表
# ═══════════════════════════════════════════════════════
@mp_bp.route('/mp/elderly')
def get_elderly_list():
    """获取当前家属绑定的老人列表（需要 token）"""
    f, err, code = _require_family()
    if not f:
        return err, code

    # 同一手机号可能绑定多位老人
    members = FamilyMember.query.filter_by(phone=f.phone).all()
    elderly_ids = list(set(m.elderly_id for m in members))
    elderly_list = []
    for e in Elderly.query.filter(Elderly.id.in_(elderly_ids)).all():
        latest = e.latest_record()
        # 统计未处理预警数
        warn_count = HealthWarning.query.filter_by(
            elderly_id=e.id, is_resolved=False
        ).count()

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

    # 记录查看日志
    log = FamilyViewLog(family_id=f.id)
    db.session.add(log)
    db.session.commit()

    return jsonify({
        'code': 0,
        'data': {
            'family_name': f.name,
            'phone': f.phone,
            'elderly_list': elderly_list,
        }
    })


# ═══════════════════════════════════════════════════════
# 3. 获取单个老人详情
# ═══════════════════════════════════════════════════════
@mp_bp.route('/mp/elderly/<int:eid>')
def get_elderly_detail(eid):
    """获取老人详细健康数据"""
    f, err, code = _require_family()
    if not f:
        return err, code

    elderly = Elderly.query.get_or_404(eid)

    # 验证该老人是否绑定了此家属
    bound = FamilyMember.query.filter_by(phone=f.phone, elderly_id=eid).first()
    if not bound:
        return jsonify({'code': 403, 'msg': '无权限查看该老人数据'}), 403

    # 最新健康记录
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

    # 当前指标 + 状态判断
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

    # 未处理预警
    warnings = (HealthWarning.query
                .filter_by(elderly_id=eid, is_resolved=False)
                .order_by(desc(HealthWarning.created_at))
                .limit(5).all())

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
            'current': current,
            'trend': trend,
            'warnings': warn_list,
            'emergency_contact': elderly.emergency_contact or '',
            'emergency_phone': elderly.emergency_phone or '',
        }
    })


# ═══════════════════════════════════════════════════════
# 4. 获取预警列表
# ═══════════════════════════════════════════════════════
@mp_bp.route('/mp/warnings')
def get_warnings():
    """获取当前家属所有绑定老人的未处理预警"""
    f, err, code = _require_family()
    if not f:
        return err, code

    members = FamilyMember.query.filter_by(phone=f.phone).all()
    elderly_ids = list(set(m.elderly_id for m in members))

    warnings = (HealthWarning.query
                .filter(HealthWarning.elderly_id.in_(elderly_ids))
                .order_by(desc(HealthWarning.is_resolved), desc(HealthWarning.created_at))
                .limit(100).all())

    unresolved_count = 0
    warn_list = []
    for w in warnings:
        if not w.is_resolved:
            unresolved_count += 1
        warn_list.append({
            'id': w.id,
            'elderly_id': w.elderly_id,
            'elderly_name': w.elderly.name,
            'type': w.warning_type,
            'severity': w.severity,
            'message': w.message,
            'time': w.created_at.strftime('%m-%d %H:%M'),
            'is_resolved': bool(w.is_resolved),
        })

    # 按严重程度排序: critical > high > medium > low
    severity_order = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}
    warn_list.sort(key=lambda x: severity_order.get(x['severity'], 99))

    return jsonify({
        'code': 0,
        'data': {
            'total': len(warn_list),
            'unresolved': unresolved_count,
            'warnings': warn_list,
        }
    })
