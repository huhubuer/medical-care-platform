"""
知识点1：MySQL结构化数据存储 - 数据模型定义
=============================================
使用 Flask-SQLAlchemy ORM，兼容 SQLite（开发）和 MySQL（生产）
表结构覆盖：老人档案、健康记录、预警、医疗机构、医生、知识库、服务商
"""
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import json

db = SQLAlchemy()


# ─────────────────────────────────────────────
# 用户表（管理员 / 医生 / 工作人员）
# ─────────────────────────────────────────────
class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    name = db.Column(db.String(50), nullable=False)
    role = db.Column(db.String(20), default='staff')   # admin | doctor | staff | family
    email = db.Column(db.String(120))
    phone = db.Column(db.String(20))
    avatar = db.Column(db.String(200))
    is_active = db.Column(db.Boolean, default=True)
    last_login = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.now)

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f'<User {self.username} ({self.role})>'


# ─────────────────────────────────────────────
# 行政区划（五级：省-市-县/区-乡镇/街道-村/社区）
# ─────────────────────────────────────────────
class Region(db.Model):
    __tablename__ = 'regions'

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True)    # 行政区划代码
    province = db.Column(db.String(50))
    city = db.Column(db.String(50))
    district = db.Column(db.String(50))
    street = db.Column(db.String(100))
    community = db.Column(db.String(100))
    level = db.Column(db.Integer, default=5)        # 1~5 对应五级

    def full_address(self) -> str:
        parts = [self.province, self.city, self.district, self.street, self.community]
        return ''.join(filter(None, parts))


# ─────────────────────────────────────────────
# 医疗机构
# ─────────────────────────────────────────────
class MedicalInstitution(db.Model):
    __tablename__ = 'medical_institutions'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    inst_type = db.Column(db.String(30))    # hospital | clinic | community_health | nursing_home
    level = db.Column(db.String(20))        # 三甲 | 二甲 | 一级
    address = db.Column(db.String(200))
    region_id = db.Column(db.Integer, db.ForeignKey('regions.id'))
    phone = db.Column(db.String(20))
    longitude = db.Column(db.Float)
    latitude = db.Column(db.Float)
    bed_count = db.Column(db.Integer, default=0)
    rating = db.Column(db.Float, default=4.0)
    created_at = db.Column(db.DateTime, default=datetime.now)

    region = db.relationship('Region', backref='institutions')
    doctors = db.relationship('Doctor', backref='institution', lazy='dynamic')


# ─────────────────────────────────────────────
# 医生
# ─────────────────────────────────────────────
class Doctor(db.Model):
    __tablename__ = 'doctors'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    specialty = db.Column(db.String(50))    # 老年科 | 心血管 | 内分泌 | 全科
    title = db.Column(db.String(30))        # 主任医师 | 副主任医师 | 主治医师
    institution_id = db.Column(db.Integer, db.ForeignKey('medical_institutions.id'))
    phone = db.Column(db.String(20))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))

    elderly_assigned = db.relationship('Elderly', backref='assigned_doctor', lazy='dynamic')


# ─────────────────────────────────────────────
# 老人档案（个人健康档案系统核心表）
# ─────────────────────────────────────────────
class Elderly(db.Model):
    __tablename__ = 'elderly'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    id_card = db.Column(db.String(18), unique=True, index=True)
    gender = db.Column(db.String(5))            # 男 | 女
    birth_date = db.Column(db.Date)
    age = db.Column(db.Integer)
    phone = db.Column(db.String(20))
    address = db.Column(db.String(200))
    region_id = db.Column(db.Integer, db.ForeignKey('regions.id'))

    # 亲属联系
    emergency_contact = db.Column(db.String(50))
    emergency_phone = db.Column(db.String(20))
    emergency_relation = db.Column(db.String(20))   # 儿子 | 女儿 | 配偶 …

    # 医疗绑定
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctors.id'))
    institution_id = db.Column(db.Integer, db.ForeignKey('medical_institutions.id'))

    # 健康状态
    health_status = db.Column(db.String(20), default='normal')  # normal | warning | critical
    care_level = db.Column(db.String(20), default='self_care')  # self_care | semi | full
    chronic_diseases = db.Column(db.Text)   # JSON: ["高血压","糖尿病"]
    allergies = db.Column(db.Text)
    long_term_meds = db.Column(db.Text)     # 长期用药

    # 设备
    device_id = db.Column(db.String(50))    # 绑定IoT设备编号
    wechat_openid = db.Column(db.String(100))

    # 老人端小程序登录 token
    token = db.Column(db.String(128))
    token_expire = db.Column(db.DateTime)

    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)

    region = db.relationship('Region', backref='elderly_list')
    health_records = db.relationship('HealthRecord', backref='elderly', lazy='dynamic',
                                     order_by='HealthRecord.record_date.desc()')
    warnings = db.relationship('HealthWarning', backref='elderly', lazy='dynamic',
                                order_by='HealthWarning.created_at.desc()')

    def get_chronic_diseases(self) -> list:
        try:
            return json.loads(self.chronic_diseases) if self.chronic_diseases else []
        except Exception:
            return []

    def latest_record(self):
        return self.health_records.first()

    def __repr__(self):
        return f'<Elderly {self.name} age={self.age}>'


# ─────────────────────────────────────────────
# 健康档案记录（IoT设备上传 / 人工录入 / 医院同步）
# ─────────────────────────────────────────────
class HealthRecord(db.Model):
    __tablename__ = 'health_records'

    id = db.Column(db.Integer, primary_key=True)
    elderly_id = db.Column(db.Integer, db.ForeignKey('elderly.id'), nullable=False, index=True)
    record_date = db.Column(db.DateTime, default=datetime.now, index=True)
    source = db.Column(db.String(30), default='device')  # device | manual | hospital | wechat

    # 生命体征
    systolic_bp = db.Column(db.Float)   # 收缩压 mmHg
    diastolic_bp = db.Column(db.Float)  # 舒张压 mmHg
    heart_rate = db.Column(db.Float)    # 心率 bpm
    blood_sugar = db.Column(db.Float)   # 血糖 mmol/L（空腹）
    body_temp = db.Column(db.Float)     # 体温 °C
    weight = db.Column(db.Float)        # 体重 kg
    height = db.Column(db.Float)        # 身高 cm
    bmi = db.Column(db.Float)           # BMI kg/m²
    spo2 = db.Column(db.Float)          # 血氧饱和度 %
    steps = db.Column(db.Integer)       # 当日步数

    device_id = db.Column(db.String(50))
    notes = db.Column(db.Text)

    warnings = db.relationship('HealthWarning', backref='record', lazy='dynamic')


# ─────────────────────────────────────────────
# 健康预警
# ─────────────────────────────────────────────
class HealthWarning(db.Model):
    __tablename__ = 'health_warnings'

    id = db.Column(db.Integer, primary_key=True)
    elderly_id = db.Column(db.Integer, db.ForeignKey('elderly.id'), nullable=False, index=True)
    record_id = db.Column(db.Integer, db.ForeignKey('health_records.id'))
    warning_type = db.Column(db.String(50))     # high_bp | high_sugar | low_spo2 | arrhythmia …
    severity = db.Column(db.String(20))         # low | medium | high | critical
    message = db.Column(db.Text)
    is_resolved = db.Column(db.Boolean, default=False)
    resolved_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.now, index=True)
    resolved_at = db.Column(db.DateTime)


# ─────────────────────────────────────────────
# 健康知识库
# ─────────────────────────────────────────────
class KnowledgeArticle(db.Model):
    __tablename__ = 'knowledge_articles'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(50))     # 高血压 | 糖尿病 | 心脑血管 | 老年保健 | 用药指导
    summary = db.Column(db.String(500))
    content = db.Column(db.Text)
    tags = db.Column(db.String(200))
    source = db.Column(db.String(100))
    cover_url = db.Column(db.String(300))
    view_count = db.Column(db.Integer, default=0)
    is_published = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.now)


# ─────────────────────────────────────────────
# 养老服务商
# ─────────────────────────────────────────────
class ServiceProvider(db.Model):
    __tablename__ = 'service_providers'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    service_type = db.Column(db.String(50))     # 居家上门 | 日托 | 全托 | 生活辅助
    address = db.Column(db.String(200))
    region_id = db.Column(db.Integer, db.ForeignKey('regions.id'))
    phone = db.Column(db.String(20))
    capacity = db.Column(db.Integer, default=0)
    current_count = db.Column(db.Integer, default=0)
    rating = db.Column(db.Float, default=4.0)
    created_at = db.Column(db.DateTime, default=datetime.now)


# ═══════════════════════════════════════════════
# 决策调度系统 - 服务类型基础数据
# ═══════════════════════════════════════════════
class ServiceType(db.Model):
    __tablename__ = 'service_types'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)       # 助浴 | 助餐 | 助洁 | 助医 | 陪诊
    category = db.Column(db.String(30))                   # 生活照料 | 医疗护理 | 精神慰藉
    estimated_duration = db.Column(db.Integer, default=60)  # 预估时长（分钟）
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.now)


# ═══════════════════════════════════════════════
# 决策调度系统 - 调度任务（工单）
# ═══════════════════════════════════════════════
class SchedulingTask(db.Model):
    __tablename__ = 'scheduling_tasks'

    id = db.Column(db.Integer, primary_key=True)
    task_no = db.Column(db.String(30), unique=True, index=True)  # 工单编号：DD+日期+序号
    elderly_id = db.Column(db.Integer, db.ForeignKey('elderly.id'), nullable=False)
    service_type_id = db.Column(db.Integer, db.ForeignKey('service_types.id'))
    provider_id = db.Column(db.Integer, db.ForeignKey('service_providers.id'))

    # 任务状态：pending(待派单) -> assigned(已派单) -> in_progress(进行中) -> completed(已完成) -> cancelled(已取消)
    status = db.Column(db.String(20), default='pending', index=True)
    priority = db.Column(db.String(20), default='normal')  # low | normal | high | urgent

    # 预约信息
    scheduled_date = db.Column(db.Date)
    scheduled_time_slot = db.Column(db.String(20))  # 上午 | 下午 | 晚上
    address = db.Column(db.String(200))
    remark = db.Column(db.Text)

    # 派单算法得分（用于决策分析）
    distance_score = db.Column(db.Float, default=0.0)
    rating_score = db.Column(db.Float, default=0.0)
    workload_score = db.Column(db.Float, default=0.0)
    final_score = db.Column(db.Float, default=0.0)

    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    assigned_to = db.Column(db.Integer, db.ForeignKey('users.id'))  # 接单工作人员
    created_at = db.Column(db.DateTime, default=datetime.now, index=True)
    assigned_at = db.Column(db.DateTime)
    started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)

    # 关系
    elderly = db.relationship('Elderly', backref='scheduling_tasks')
    service_type = db.relationship('ServiceType', backref='tasks')
    provider = db.relationship('ServiceProvider', backref='tasks')
    creator = db.relationship('User', foreign_keys=[created_by], backref='created_tasks')
    assignee = db.relationship('User', foreign_keys=[assigned_to], backref='assigned_tasks')


# ═══════════════════════════════════════════════
# 决策调度系统 - 调度模型配置
# ═══════════════════════════════════════════════
class SchedulingModel(db.Model):
    __tablename__ = 'scheduling_models'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)  # 距离优先模型 | 评分优先模型 | 综合模型
    description = db.Column(db.String(200))

    # 权重配置（三要素加权）
    weight_distance = db.Column(db.Float, default=0.4)   # 距离权重
    weight_rating = db.Column(db.Float, default=0.3)     # 评分权重
    weight_workload = db.Column(db.Float, default=0.3)   # 忙碌度权重

    is_active = db.Column(db.Boolean, default=False)     # 是否当前启用
    created_at = db.Column(db.DateTime, default=datetime.now)


# ═══════════════════════════════════════════════
# 决策调度系统 - 调度过程日志
# ═══════════════════════════════════════════════
class SchedulingProcessLog(db.Model):
    __tablename__ = 'scheduling_process_logs'

    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey('scheduling_tasks.id'), nullable=False)
    from_status = db.Column(db.String(20))
    to_status = db.Column(db.String(20))
    operator_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    operator_name = db.Column(db.String(50))
    action = db.Column(db.String(50))       # 创建 | 派单 | 接单 | 开始服务 | 完成 | 取消
    note = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.now)

    task = db.relationship('SchedulingTask', backref='process_logs')
    operator = db.relationship('User', backref='process_logs')

# ────────────────────────────────────────────
# 家属绑定表（供小程序/网页端家属查看入口）
# ────────────────────────────────────────────
class FamilyMember(db.Model):
    __tablename__ = 'family_members'

    id = db.Column(db.Integer, primary_key=True)
    elderly_id = db.Column(db.Integer, db.ForeignKey('elderly.id'), nullable=False, index=True)
    name = db.Column(db.String(50), nullable=False)
    phone = db.Column(db.String(20), nullable=False, index=True)
    relation = db.Column(db.String(20))       # 儿子 | 女儿 | 配偶 | 其他
    token = db.Column(db.String(64), unique=True, index=True)
    token_expire = db.Column(db.DateTime)
    last_view_time = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.now)

    elderly = db.relationship('Elderly', backref='family_members')


# ────────────────────────────────────────────
# 家属查看日志
# ────────────────────────────────────────────
class FamilyViewLog(db.Model):
    __tablename__ = 'family_view_logs'

    id = db.Column(db.Integer, primary_key=True)
    family_id = db.Column(db.Integer, db.ForeignKey('family_members.id'), nullable=False)
    view_time = db.Column(db.DateTime, default=datetime.now)
    ip_address = db.Column(db.String(50))


