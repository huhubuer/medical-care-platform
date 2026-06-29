"""
知识点1：MySQL结构化数据存储 - 数据库初始化 & 样本数据填充
=============================================================
运行方式：python init_db.py
会自动创建所有表并插入演示数据（50位老人、健康记录、预警等）
"""
import sys
import os
import json
import random
from datetime import datetime, date, timedelta

sys.path.insert(0, os.path.dirname(__file__))

from app_factory import create_app
from models.models import (db, User, Region, MedicalInstitution, Doctor,
                    Elderly, HealthRecord, HealthWarning,
                    KnowledgeArticle, ServiceProvider,
                    ServiceType, SchedulingModel, SchedulingTask,
                    SchedulingProcessLog,
                    FamilyMember)


app = create_app('development')

# ─── 随机种子，保证可复现 ───────────────────────────────────────
random.seed(42)

# ─── 常量 ────────────────────────────────────────────────────────
MALE_NAMES = ['王建国', '李志远', '张大山', '刘德华', '陈国强', '赵民', '孙宝贵',
               '周文远', '吴国栋', '郑志刚', '何文广', '冯大海', '高明远', '韩进忠',
               '唐国宝', '曹志明', '许德胜', '邓国平', '谢大成', '钱国华']
FEMALE_NAMES = ['王秀英', '李秋梅', '张玉兰', '刘淑华', '陈桂花', '赵翠云', '孙桂英',
                '周淑珍', '吴秀珍', '郑桂兰', '何淑芳', '冯秀荣', '高丽萍', '韩玉梅',
                '唐凤英', '曹秀英', '许桂珍', '邓淑英', '谢秀云', '钱桂荣']
CHRONIC_DISEASES_POOL = ['高血压', '糖尿病', '冠心病', '慢性支气管炎', '骨质疏松',
                          '脑梗后遗症', '慢性肾病', '高血脂', '心房颤动', '帕金森病']
SPECIALTIES = ['老年科', '心血管内科', '内分泌科', '全科', '神经内科']
TITLES = ['主任医师', '副主任医师', '主治医师', '住院医师']
INST_TYPES = [
    ('三甲医院', 'hospital'), ('社区卫生服务中心', 'community_health'),
    ('养老院', 'nursing_home'), ('康复医院', 'clinic')
]
KNOWLEDGE_CATEGORIES = ['高血压', '糖尿病', '心脑血管', '老年保健', '用药指导', '康复护理']


def make_regions():
    """创建5级行政区划样本"""
    regions = []
    data = [
        ('广东省', '广州市', '天河区', '天园街道', '天园社区'),
        ('广东省', '广州市', '越秀区', '东山街道', '东风社区'),
        ('广东省', '深圳市', '南山区', '粤海街道', '科技园社区'),
        ('广东省', '深圳市', '福田区', '华强北街道', '华强北社区'),
        ('北京市',  '北京市', '朝阳区', '三里屯街道', '三里屯社区'),
        ('北京市',  '北京市', '海淀区', '中关村街道', '中关村社区'),
        ('上海市',  '上海市', '浦东新区', '陆家嘴街道', '陆家嘴社区'),
        ('上海市',  '上海市', '静安区', '静安寺街道', '静安社区'),
        ('四川省', '成都市', '锦江区', '盐市口街道', '盐市口社区'),
        ('四川省', '成都市', '武侯区', '高升桥街道', '高升桥社区'),
    ]
    for i, (prov, city, dist, street, comm) in enumerate(data, start=1):
        r = Region(
            code=f'{10000 + i:06d}',
            province=prov, city=city, district=dist,
            street=street, community=comm, level=5
        )
        regions.append(r)
    db.session.add_all(regions)
    db.session.flush()
    return regions


def make_institutions(regions):
    """创建医疗机构样本"""
    insts = []
    names = ['广州市天河区人民医院', '深圳市南山区医院', '北京朝阳医院',
             '上海浦东医院', '成都市锦江区卫生院',
             '天河区社区卫生服务中心', '越秀区养老服务中心',
             '海淀区康复医院', '浦东康复护理院', '武侯区养老中心']
    for i, (nm, (lvl, tp)) in enumerate(zip(names, INST_TYPES * 3)):
        inst = MedicalInstitution(
            name=nm, inst_type=tp, level=lvl,
            address=f'{nm}路{random.randint(1,200)}号',
            region_id=regions[i % len(regions)].id,
            phone=f'020-{random.randint(10000000,99999999)}',
            longitude=round(113.0 + random.uniform(0, 3), 4),
            latitude=round(23.0 + random.uniform(0, 2), 4),
            bed_count=random.randint(50, 500),
            rating=round(random.uniform(3.5, 5.0), 1)
        )
        insts.append(inst)
    db.session.add_all(insts)
    db.session.flush()
    return insts


def make_doctors(insts):
    """创建医生样本"""
    doctors = []
    all_names = MALE_NAMES[:10] + FEMALE_NAMES[:10]
    for i in range(20):
        u = User(
            username=f'doctor{i+1:02d}',
            name=all_names[i],
            role='doctor',
            phone=f'138{random.randint(10000000,99999999)}'
        )
        u.set_password('doctor123')
        db.session.add(u)
        db.session.flush()
        d = Doctor(
            name=all_names[i],
            specialty=random.choice(SPECIALTIES),
            title=random.choice(TITLES),
            institution_id=insts[i % len(insts)].id,
            phone=u.phone,
            user_id=u.id
        )
        doctors.append(d)
    db.session.add_all(doctors)
    db.session.flush()
    return doctors


def make_elderly(regions, doctors, insts, n=60):
    """创建老人档案样本"""
    elderly_list = []
    for i in range(n):
        is_male = random.random() > 0.45
        name = random.choice(MALE_NAMES if is_male else FEMALE_NAMES)
        age = random.randint(60, 95)
        birth = date.today().replace(year=date.today().year - age)

        num_diseases = random.choices([0, 1, 2, 3], weights=[20, 35, 30, 15])[0]
        diseases = random.sample(CHRONIC_DISEASES_POOL, num_diseases)

        status = 'normal'
        if num_diseases >= 2 or age >= 80:
            status = random.choice(['warning', 'normal'])
        if num_diseases >= 3:
            status = random.choice(['warning', 'critical'])

        e = Elderly(
            name=f'{name}{i+1}',
            id_card=f'44010{random.randint(1000000000000,9999999999999)}',
            gender='男' if is_male else '女',
            birth_date=birth, age=age,
            phone=f'136{random.randint(10000000,99999999)}',
            address=f'广州市天河区XX路{random.randint(1,200)}号',
            region_id=regions[i % len(regions)].id,
            emergency_contact=f'联系人{i+1}',
            emergency_phone=f'137{random.randint(10000000,99999999)}',
            emergency_relation=random.choice(['儿子', '女儿', '配偶', '孙子']),
            doctor_id=doctors[i % len(doctors)].id,
            institution_id=insts[i % len(insts)].id,
            health_status=status,
            care_level=random.choice(['self_care', 'semi', 'full']),
            chronic_diseases=json.dumps(diseases, ensure_ascii=False),
            device_id=f'DEV{10001 + i:05d}'
        )
        elderly_list.append(e)
    db.session.add_all(elderly_list)
    db.session.flush()
    return elderly_list


def make_health_records(elderly_list, days=90):
    """
    知识点1：MySQL结构化数据存储
    为每位老人生成近90天健康记录，模拟IoT设备上传
    """
    records_all = []

    for e in elderly_list:
        has_hyper = '高血压' in (e.get_chronic_diseases())
        has_dm = '糖尿病' in (e.get_chronic_diseases())

        for day_offset in range(days, 0, -3):
            # 每条记录加随机时分秒，模拟不同时段的IoT设备上报
            base_date = datetime.now() - timedelta(days=day_offset)
            record_date = base_date.replace(
                hour=random.randint(6, 21),
                minute=random.randint(0, 59),
                second=random.randint(0, 59)
            )

            # 收缩压：高血压患者约70%记录偏高，不代表每条都高
            base_sys = 150 if has_hyper else 120
            if has_hyper and has_dm and random.random() < 0.35:
                base_sys = 120  # 共病患者35%记录只反映血糖问题
            sys_bp = round(base_sys + random.gauss(0, 10), 1)
            dias_bp = round(sys_bp * 0.65 + random.gauss(0, 5), 1)

            # 血糖：糖尿病患者约65%记录偏高，不一定每次测量都高
            base_sugar = 8.5 if has_dm else 5.2
            if has_dm and has_hyper and random.random() < 0.30:
                base_sugar = 5.2  # 共病患者30%记录只反映血压问题
            sugar = round(base_sugar + random.gauss(0, 0.8), 1)

            hr = round(random.gauss(75, 8), 0)
            temp = round(36.5 + random.gauss(0, 0.3), 1)
            spo2 = round(random.gauss(97, 1.5), 1)
            spo2 = max(88.0, min(100.0, spo2))

            weight = round(random.gauss(65, 10), 1)
            height = round(random.gauss(165, 8), 1)
            bmi = round(weight / (height / 100) ** 2, 1)

            rec = HealthRecord(
                elderly_id=e.id,
                record_date=record_date,
                source=random.choice([
                    'device', 'device', 'device', 'device', 'device',
                    'manual', 'manual',
                    'hospital',
                    'wechat',
                ]),
                systolic_bp=sys_bp,
                diastolic_bp=dias_bp,
                heart_rate=hr,
                blood_sugar=sugar,
                body_temp=temp,
                weight=weight,
                height=height,
                bmi=bmi,
                spo2=spo2,
                steps=random.randint(500, 8000),
                device_id=e.device_id
            )
            records_all.append(rec)

    db.session.add_all(records_all)
    db.session.flush()


def _calc_resolve_chance(days_ago, severity, warning_type, freq_rank):
    """
    综合因素计算「已处置」概率。

    四个维度：
    ① 时间因素（基础分）：越旧越可能已处理
    ② 严重程度：critical 必优先处理，low 可能被搁置
    ③ 预警类型：低血氧最为危急，优先处置
    ④ 累计频率：同一老人预警越多，越被关注 → 后续预警处理更快
    """
    # ── ① 时间基础分 ──
    if days_ago > 60:
        base = 0.85
    elif days_ago > 30:
        base = 0.60
    elif days_ago > 14:
        base = 0.40
    else:
        base = 0.15

    # ── ② 严重程度加成 ──
    sev_bonus = {'critical': 0.25, 'high': 0.15, 'medium': 0.00, 'low': -0.10}
    bonus = sev_bonus.get(severity, 0.0)

    # ── ③ 预警类型加成（低血氧最紧急）──
    if warning_type == 'low_spo2':
        bonus += 0.12

    # ── ④ 累计频率加成（同老人第N条预警，被重点关照）──
    bonus += min(0.18, freq_rank * 0.025)

    # 最终概率，夹在 3%~95% 之间（避免 0% 和 100% 极端值）
    return max(0.03, min(0.95, base + bonus))


def make_warnings(force=False):
    """基于健康记录生成预警，按月均匀分布，综合因素决定状态"""
    existing = HealthWarning.query.count()
    if existing > 0 and not force:
        print(f'  ✓ 预警数据已存在（{existing}条），跳过。需要重建请用 --force-warnings 或 --force-records')
        return
    if force and existing > 0:
        HealthWarning.query.delete()
        db.session.flush()
        print(f'  🗑 已清除旧预警 {existing} 条，重新生成...')

    records_all = (HealthRecord.query
                   .order_by(HealthRecord.record_date).all())
    if not records_all:
        print('  ⚠ 无健康记录，跳过预警生成')
        return

    THRESHOLDS = {'systolic_bp': 140, 'blood_sugar': 7.0, 'spo2': 95}

    # ━━━ 第1步：收集所有超阈值记录，按(月份,老人)分组 ━━━
    # 结构：{(month_key, elderly_id): [(record, candidate_dict), ...]}
    monthly_candidates = {}
    for rec in records_all:
        month_key = rec.record_date.strftime('%Y-%m')
        eid = rec.elderly_id

        entries = []
        # 血压
        if rec.systolic_bp and rec.systolic_bp >= THRESHOLDS['systolic_bp']:
            sev = 'critical' if rec.systolic_bp >= 160 else 'medium'
            entries.append({
                'type': 'high_bp', 'severity': sev,
                'message': f'收缩压 {rec.systolic_bp} mmHg，超过正常范围，请及时关注！'
            })
        # 血糖
        if rec.blood_sugar and rec.blood_sugar >= THRESHOLDS['blood_sugar']:
            entries.append({
                'type': 'high_sugar', 'severity': 'medium',
                'message': f'空腹血糖 {rec.blood_sugar} mmol/L，偏高，建议复查饮食。'
            })
        # 血氧
        if rec.spo2 and rec.spo2 < THRESHOLDS['spo2']:
            sev = 'critical' if rec.spo2 < 90 else 'high'
            entries.append({
                'type': 'low_spo2', 'severity': sev,
                'message': f'血氧饱和度 {rec.spo2}%，低于安全阈值，请立即处置！'
            })

        if entries:
            key = (month_key, eid)
            monthly_candidates.setdefault(key, []).extend(
                [(rec, e) for e in entries]
            )

    # ━━━ 第2步：每月每人随机抽取 1~2 条记录生成预警 ━━━
    # 而不是按遍历顺序"先到先得"，避免早期月份吃光配额
    sampled = []  # [(record, candidate_dict), ...]
    for (month_key, eid), items in monthly_candidates.items():
        max_pick = random.choices([1, 1, 1, 2, 2], weights=[3, 3, 2, 1, 1])[0]
        n = min(max_pick, len(items))
        sampled.extend(random.sample(items, n))

    # ━━━ 第3步：生成预警，综合因素计算 is_resolved ━━━
    today = datetime.now().date()
    warnings_all = []
    elderly_warning_order = {}  # eid → 已生成序号（第1条、第2条...）

    for rec, cand in sampled:
        eid = rec.elderly_id
        elderly_warning_order[eid] = elderly_warning_order.get(eid, 0) + 1

        warn_time = rec.record_date + timedelta(
            hours=random.randint(7, 19),
            minutes=random.randint(0, 59)
        )

        # 综合计算
        days_ago = (today - warn_time.date()).days
        chance = _calc_resolve_chance(
            days_ago=days_ago,
            severity=cand['severity'],
            warning_type=cand['type'],
            freq_rank=elderly_warning_order[eid]
        )

        is_resolved_now = random.random() < chance
        resolved_at_val = None
        if is_resolved_now:
            resolved_at_val = warn_time + timedelta(days=random.randint(1, 3))

        warnings_all.append(HealthWarning(
            elderly_id=eid,
            record_id=rec.id,
            warning_type=cand['type'],
            severity=cand['severity'],
            message=cand['message'],
            is_resolved=is_resolved_now,
            created_at=warn_time,
            resolved_at=resolved_at_val,
        ))

    db.session.add_all(warnings_all)
    resolved_cnt = sum(1 for w in warnings_all if w.is_resolved)
    print(f'  ✓ 已生成 {len(warnings_all)} 条预警（已处理 {resolved_cnt}，'
          f'未处理 {len(warnings_all)-resolved_cnt}）')


def make_knowledge():
    """创建健康知识库样本"""
    articles = [
        ('老年高血压的日常管理', '高血压',
         '老年高血压指60岁以上人群收缩压≥140mmHg和（或）舒张压≥90mmHg。日常注意低盐饮食、适当运动、规律作息、坚持服药。',
         '老年高血压是最常见的慢性病之一，患病率超50%。老年人血压波动大，需每日监测并记录。饮食建议每日食盐少于6克，增加钾的摄入（蔬菜水果）。运动以散步、太极拳为宜，每次20~30分钟。切勿擅自停药。'),
        ('糖尿病老人的饮食指导', '糖尿病',
         '糖尿病饮食控制是基础治疗手段，科学饮食有助于稳定血糖。',
         '糖尿病饮食应做到：1）主食定量，每餐不超过二两；2）多吃蔬菜，少吃水果；3）优质蛋白（鱼肉、豆腐）替代肥肉；4）严格控制甜食和含糖饮料；5）规律用餐，不漏餐。血糖监测建议：空腹目标4.4~7.0mmol/L，餐后2小时<10.0mmol/L。'),
        ('预防老年跌倒的五大措施', '老年保健',
         '跌倒是老年人伤残的主要原因，正确预防可大幅降低风险。',
         '1. 居家改造：地面防滑、光线充足、浴室装扶手；2. 适量锻炼：平衡训练（单脚站立）、下肢肌力训练；3. 合理用药：部分降压药和安眠药会增加跌倒风险；4. 视力矫正：定期检查视力，配戴合适眼镜；5. 营养补充：补充钙和维生素D，预防骨质疏松。'),
        ('冠心病患者的自我管理', '心脑血管',
         '冠心病患者需长期坚持治疗和生活方式干预。',
         '冠心病自我管理要点：1）规律服药（阿司匹林、他汀类）；2）识别急性发作信号（胸痛、憋气、大汗）；3）随身携带急救药物（硝酸甘油）；4）避免过度劳累和情绪激动；5）戒烟限酒；6）每日监测血压和心率；7）定期门诊复查。'),
        ('常见老年用药注意事项', '用药指导',
         '老年人肝肾功能减退，用药需特别谨慎，合理用药是健康保证。',
         '老年人用药原则：1）少用药（≤5种）；2）从小剂量开始；3）注意药物相互作用；4）定期评估用药合理性；5）不擅自停药或加药；6）定期监测肾功能和电解质；7）服药困难时可与医生商量改变剂型；8）使用日历式药盒减少漏服。'),
        ('脑梗后的康复训练指导', '康复护理',
         '脑梗后科学康复可最大程度恢复功能，改善生活质量。',
         '脑梗后康复应在发病后24~48小时内尽早开始：1）肢体功能：被动活动→主动活动→站立→行走，循序渐进；2）言语训练：每日30分钟，从简单词汇到句子；3）认知训练：数字游戏、记忆训练；4）日常生活：穿衣、进食自我照顾训练；5）心理支持：防治抑郁，家属积极参与；6）预防复发：控制血压、血糖、血脂。'),
    ]
    items = []
    for title, cat, summary, content in articles:
        for j in range(4):
            items.append(KnowledgeArticle(
                title=f'{title}（{j+1}）' if j > 0 else title,
                category=cat,
                summary=summary,
                content=content,
                tags=f'{cat},老年,健康',
                source='爬虫采集-健康网',
                view_count=random.randint(50, 2000)
            ))
    db.session.add_all(items)


def make_service_providers(regions):
    """创建养老服务商样本"""
    types = ['居家上门', '日托', '全托', '生活辅助']
    providers = []
    names = ['阳光养老服务', '爱心居家护理', '健康之家养老', '暖心护理中心',
             '安康养老服务', '颐和养老院', '幸福晚年服务', '乐龄生活服务']
    for i, name in enumerate(names):
        providers.append(ServiceProvider(
            name=name,
            service_type=types[i % len(types)],
            address=f'广州市天河区XX路{i+1}号',
            region_id=regions[i % len(regions)].id,
            phone=f'020-{random.randint(10000000,99999999)}',
            capacity=random.randint(20, 200),
            current_count=random.randint(5, 80),
            rating=round(random.uniform(3.8, 5.0), 1)
        ))
    db.session.add_all(providers)


def make_family_members(elderly_list):
    """创建家属绑定数据（供小程序登录测试）"""
    test_accounts = [
        ('13800000001', '张大明', '儿子', 0),
        ('13800000001', '张大明', '儿子', 1),
        ('13800000002', '李小红', '女儿', 0),
        ('13800000002', '李小红', '女儿', 2),
        ('13800000003', '王建国', '配偶', 3),
        ('13900000001', '赵小丽', '女儿', 4),
        ('13900000001', '赵小丽', '女儿', 5),
        ('13900000002', '刘伟', '儿子', 6),
        ('13900000003', '孙芳', '孙女', 7),
        ('13900000004', '周强', '孙子', 8),
    ]
    members = []
    for phone, name, rel, idx in test_accounts:
        if idx < len(elderly_list):
            members.append(FamilyMember(
                elderly_id=elderly_list[idx].id,
                name=name,
                phone=phone,
                relation=rel,
            ))
    db.session.add_all(members)


# ─── 调度系统：服务类型基础数据 ──────────────────────────────────
def make_service_types():
    """创建服务类型基础数据"""
    items = [
        ('助浴', '生活照料', 60),
        ('助餐', '生活照料', 60),
        ('助洁', '生活照料', 90),
        ('助行', '生活照料', 60),
        ('助医', '医疗护理', 120),
        ('陪诊', '医疗护理', 180),
        ('康复训练', '医疗护理', 90),
        ('心理陪护', '精神慰藉', 60),
        ('紧急呼叫响应', '生活照料', 30),
        ('日间托养', '生活照料', 480),
    ]
    for name, cat, dur in items:
        if not ServiceType.query.filter_by(name=name).first():
            db.session.add(ServiceType(name=name, category=cat, estimated_duration=dur, is_active=True))
    print('  ✓ 服务类型基础数据已创建')


# ─── 调度系统：默认调度模型 ──────────────────────────────────────
def make_scheduling_models():
    """创建默认调度模型"""
    if SchedulingModel.query.count() == 0:
        db.session.add(SchedulingModel(
            name='综合优先模型',
            description='距离、评分、忙碌度三要素综合加权，默认模型',
            weight_distance=0.4,
            weight_rating=0.3,
            weight_workload=0.3,
            is_active=True
        ))
        db.session.add(SchedulingModel(
            name='距离优先模型',
            description='优先派单给距离最近的服务商',
            weight_distance=0.6,
            weight_rating=0.2,
            weight_workload=0.2,
            is_active=False
        ))
        db.session.add(SchedulingModel(
            name='评分优先模型',
            description='优先派单给历史评分最高的服务商',
            weight_distance=0.2,
            weight_rating=0.6,
            weight_workload=0.2,
            is_active=False
        ))
        print('  ✓ 默认调度模型已创建')


# ─── 调度系统：示例工单数据 ──────────────────────────────────────
def make_scheduling_tasks():
    """创建示例调度工单（含过程日志），支持重复运行"""
    if SchedulingTask.query.count() > 0:
        print('  ✓ 示例工单数据已存在，跳过')
        return

    elderly_list = Elderly.query.limit(40).all()
    service_types = ServiceType.query.filter_by(is_active=True).all()
    providers = ServiceProvider.query.all()
    admin = User.query.filter_by(username='admin').first()

    if not elderly_list or not service_types or not providers:
        print('  ⚠ 缺少关联数据（老人/服务类型/服务商），跳过工单生成')
        return

    STATUSES = ['pending', 'assigned', 'in_progress', 'completed', 'completed',
                'cancelled', 'completed', 'completed']
    PRIORITIES = ['low', 'normal', 'normal', 'high', 'urgent']
    TIME_SLOTS = ['上午', '下午', '晚上']

    task_count = 0
    log_count = 0

    for i in range(35):
        e = random.choice(elderly_list)
        st = random.choice(service_types)
        prov = random.choice(providers)

        status = random.choice(STATUSES)
        priority = random.choice(PRIORITIES)

        days_ago = random.randint(0, 6)
        created_at = datetime.now() - timedelta(days=days_ago, hours=random.randint(0, 20))
        scheduled_date = (date.today() - timedelta(days=random.randint(-1, 3)))

        task_no = f'DD{created_at.strftime("%Y%m%d")}{i+1:04d}'

        task = SchedulingTask(
            task_no=task_no,
            elderly_id=e.id,
            service_type_id=st.id,
            provider_id=prov.id if status != 'pending' else None,
            status=status,
            priority=priority,
            scheduled_date=scheduled_date,
            scheduled_time_slot=random.choice(TIME_SLOTS),
            address=f'{e.address}（{st.name}服务）',
            remark=f'为{e.name}安排{st.name}服务',
            distance_score=round(random.uniform(60, 98), 1),
            rating_score=round(random.uniform(65, 100), 1),
            workload_score=round(random.uniform(50, 95), 1),
            final_score=round(random.uniform(65, 95), 1) if status == 'completed' else None,
            created_by=admin.id if admin else None,
            created_at=created_at,
        )

        if status in ('assigned', 'in_progress', 'completed', 'cancelled'):
            task.assigned_at = created_at + timedelta(minutes=random.randint(5, 30))
        if status in ('in_progress', 'completed'):
            task.started_at = task.assigned_at + timedelta(hours=random.randint(1, 12))
        if status == 'completed':
            task.completed_at = task.started_at + timedelta(minutes=random.randint(30, 120))

        db.session.add(task)
        db.session.flush()
        task_count += 1

        log1 = SchedulingProcessLog(
            task_id=task.id, from_status='', to_status='pending',
            operator_id=admin.id if admin else None,
            operator_name=admin.name if admin else '系统管理员',
            action='创建',
            note=f'创建{st.name}工单，对象：{e.name}',
            created_at=created_at,
        )
        db.session.add(log1)
        log_count += 1

        if status in ('assigned', 'in_progress', 'completed', 'cancelled'):
            log2 = SchedulingProcessLog(
                task_id=task.id, from_status='pending', to_status='assigned',
                operator_id=admin.id if admin else None,
                operator_name=admin.name if admin else '调度员',
                action='派单',
                note=f'派单至【{prov.name}】，综合得分={task.final_score}',
                created_at=task.assigned_at,
            )
            db.session.add(log2)
            log_count += 1

        if status == 'cancelled':
            log_c = SchedulingProcessLog(
                task_id=task.id, from_status=status, to_status='cancelled',
                operator_id=admin.id if admin else None,
                operator_name=admin.name if admin else '调度员',
                action='取消',
                note='用户临时取消预约',
                created_at=task.assigned_at + timedelta(minutes=random.randint(5, 20)),
            )
            db.session.add(log_c)
            log_count += 1
        elif status in ('in_progress', 'completed'):
            log3 = SchedulingProcessLog(
                task_id=task.id, from_status='assigned', to_status='in_progress',
                operator_id=admin.id if admin else None,
                operator_name=prov.name if prov else '服务员',
                action='开始服务',
                note='服务人员已到达，开始服务',
                created_at=task.started_at,
            )
            db.session.add(log3)
            log_count += 1

        if status == 'completed':
            log4 = SchedulingProcessLog(
                task_id=task.id, from_status='in_progress', to_status='completed',
                operator_id=admin.id if admin else None,
                operator_name=prov.name if prov else '服务员',
                action='完成',
                note=f'{st.name}服务已完成，老人满意',
                created_at=task.completed_at,
            )
            db.session.add(log4)
            log_count += 1

    print(f'  ✓ 已生成 {task_count} 条示例工单 + {log_count} 条过程日志')


def init_database():
    """主初始化函数（支持重复运行，已有数据自动跳过）"""
    with app.app_context():
        force_records = '--force-records' in sys.argv
        force_warnings = '--force-warnings' in sys.argv

        # 强制重建时，先删旧数据
        if force_records:
            print('🔄 --force-records：准备重建健康记录和预警...')
            HealthWarning.query.delete()
            HealthRecord.query.delete()
            db.session.flush()
            print('  🗑 已清除旧健康记录和预警')

        print('🗄️  正在创建数据库表...')
        db.create_all()

        # ── 核心数据：仅首次创建 ──────────────────────────
        elderly_list = None
        if User.query.count() == 0:
            print('👤 创建管理员账号...')
            admin = User(username='admin', name='系统管理员', role='admin',
                         email='admin@medical-care.com', phone='13800000000')
            admin.set_password('admin123')
            db.session.add(admin)

            print('🗺️ 创建行政区划...')
            regions = make_regions()

            print('🏥 创建医疗机构...')
            insts = make_institutions(regions)

            print('👨‍⚕️ 创建医生信息...')
            doctors = make_doctors(insts)

            print('👴 创建老人档案（60人）...')
            elderly_list = make_elderly(regions, doctors, insts, n=60)

            print('📊 生成健康记录（约3600条，180天）...')
            make_health_records(elderly_list, days=180)

            print('📚 创建健康知识库...')
            make_knowledge()

            print('🏠 创建养老服务商...')
            make_service_providers(regions)
        else:
            print('⚠️  核心数据已存在，跳过重复创建。')
            # 从数据库重新加载老人列表（用于后续家属绑定等）
            elderly_list = Elderly.query.all()

            # --force-records：已有用户但需重建健康记录和预警
            if force_records:
                print('📊 --force-records：重建健康记录（180天）...')
                make_health_records(elderly_list, days=180)
                force_warnings = True  # 一并重建预警

        # ── 调度系统基础数据：始终检查并补录 ─────────────
        print('📋 检查调度系统基础数据...')
        make_service_types()
        make_scheduling_models()
        make_scheduling_tasks()

        # ── 预警数据：始终检查并补录 ───────────────────
        print('🔔 检查预警数据...')
        make_warnings(force=force_warnings)

        # ── 知识库数据：修复source + 补充文章 ──────────
        print('📚 检查知识库数据...')
        fix_knowledge_articles()

        # ── 家属绑定 ────────────────────────────────
        print('👪 创建家属绑定...')
        make_family_members(elderly_list)

        # ── 提交 & 汇总 ─────────────────────────────
        db.session.commit()
        print('\n✅ 数据库初始化完成！')
        print('=' * 50)
        print(f'  老人档案：{Elderly.query.count()} 条')
        print(f'  健康记录：{HealthRecord.query.count()} 条')
        print(f'  健康预警：{HealthWarning.query.count()} 条')
        print(f'  知识文章：{KnowledgeArticle.query.count()} 篇')
        print(f'  医疗机构：{MedicalInstitution.query.count()} 家')
        print(f'  服务类型：{ServiceType.query.count()} 种')
        print(f'  调度模型：{SchedulingModel.query.count()} 个')
        print(f'  调度工单：{SchedulingTask.query.count()} 条')
        print(f'  过程日志：{SchedulingProcessLog.query.count()} 条')
        print(f'  家属绑定：{FamilyMember.query.count()} 人')
        print('=' * 50)
        print('\n🌐 启动服务：python app.py')
        print('🔑 管理员账号：admin / admin123')
        print('🔑 医生账号：doctor01~doctor20 / doctor123')
        print('📱 小程序家属测试：13800000001~13800000005')


if __name__ == '__main__':
    init_database()
