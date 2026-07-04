# -*- coding: utf-8 -*-
"""
系统详细设计图表生成脚本
生成：UML类图、时序图、状态机图、模块结构图、包图
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Polygon
import numpy as np
import os

plt.rcParams['font.sans-serif'] = ['WenQuanYi Zen Hei', 'WenQuanYi Micro Hei', 'SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))


def draw_uml_class_diagram():
    """图2-10 核心数据模型UML类图"""
    fig, ax = plt.subplots(figsize=(16, 12))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 12)
    ax.axis('off')
    ax.set_title('图2-10 核心数据模型UML类图', fontsize=16, fontweight='bold', pad=20)

    def uml_class(x, y, w, class_name, attrs, methods, color='#3498DB'):
        h = 0.6 + len(attrs) * 0.25 + len(methods) * 0.25 + 0.2
        rect = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05",
                               facecolor='white', edgecolor=color, linewidth=2)
        ax.add_patch(rect)
        y_top = y + h
        ax.text(x + w/2, y_top - 0.3, class_name, ha='center', va='center',
                fontsize=10, fontweight='bold', color=color)
        y_sep1 = y_top - 0.55
        ax.plot([x+0.1, x+w-0.1], [y_sep1, y_sep1], color=color, linewidth=1.5)
        for i, attr in enumerate(attrs):
            ax.text(x + 0.15, y_sep1 - 0.15 - i * 0.25, attr, fontsize=7.5, color='#2C3E50')
        y_sep2 = y_sep1 - len(attrs) * 0.25 - 0.05
        ax.plot([x+0.1, x+w-0.1], [y_sep2, y_sep2], color=color, linewidth=1)
        for i, method in enumerate(methods):
            ax.text(x + 0.15, y_sep2 - 0.15 - i * 0.25, method, fontsize=7.5, color='#2C3E50')
        return h

    def association(x1, y1, x2, y2, label='', mult1='', mult2=''):
        ax.annotate('', xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle='-', color='#2C3E50', lw=1.5))
        if label:
            mx, my = (x1+x2)/2, (y1+y2)/2
            ax.text(mx, my + 0.1, label, fontsize=7, ha='center', color='#E74C3C',
                    bbox=dict(boxstyle='round,pad=0.15', facecolor='white', edgecolor='none'))
        if mult1:
            ax.text(x1 + 0.1, y1 + 0.1, mult1, fontsize=7, color='#16A085', fontweight='bold')
        if mult2:
            ax.text(x2 - 0.3, y2 + 0.1, mult2, fontsize=7, color='#16A085', fontweight='bold')

    # 类定义
    h1 = uml_class(0.5, 9.5, 2.8, 'User',
                   ['- id: Integer', '- username: String', '- password_hash: String',
                    '- name: String', '- role: String', '- email: String'],
                   ['+ set_password(password)', '+ check_password(password): bool'],
                   '#E74C3C')

    h2 = uml_class(4.0, 9.5, 2.8, 'Region',
                   ['- id: Integer', '- code: String', '- province: String',
                    '- city: String', '- district: String', '- street: String'],
                   ['+ full_address(): String'],
                   '#8E44AD')

    h3 = uml_class(7.5, 9.5, 2.8, 'MedicalInstitution',
                   ['- id: Integer', '- name: String', '- inst_type: String',
                    '- level: String', '- address: String', '- region_id: Integer'],
                   ['+ doctors: List<Doctor>'],
                   '#2980B9')

    h4 = uml_class(11.5, 9.5, 2.8, 'Doctor',
                   ['- id: Integer', '- name: String', '- specialty: String',
                    '- title: String', '- institution_id: Integer', '- user_id: Integer'],
                   ['+ elderly_assigned: List<Elderly>'],
                   '#16A085')

    h5 = uml_class(3.5, 6.0, 3.2, 'Elderly',
                   ['- id: Integer', '- name: String', '- id_card: String',
                    '- gender: String', '- age: Integer', '- phone: String',
                    '- health_status: String', '- care_level: String',
                    '- chronic_diseases: Text (JSON)', '- doctor_id: Integer'],
                   ['+ get_chronic_diseases(): List', '+ latest_record(): HealthRecord'],
                   '#E67E22')

    h6 = uml_class(7.5, 6.0, 3.0, 'HealthRecord',
                   ['- id: Integer', '- elderly_id: Integer', '- record_date: DateTime',
                    '- source: String', '- systolic_bp: Float', '- diastolic_bp: Float',
                    '- blood_sugar: Float', '- heart_rate: Float', '- spo2: Float'],
                   ['+ warnings: List<HealthWarning>'],
                   '#27AE60')

    h7 = uml_class(0.5, 3.0, 2.8, 'HealthWarning',
                   ['- id: Integer', '- elderly_id: Integer', '- warning_type: String',
                    '- severity: String', '- message: Text', '- is_resolved: Boolean'],
                   ['+ record: HealthRecord'],
                   '#C0392B')

    h8 = uml_class(4.0, 3.0, 2.8, 'KnowledgeArticle',
                   ['- id: Integer', '- title: String', '- category: String',
                    '- summary: String', '- content: Text', '- view_count: Integer'],
                   ['+ is_published: Boolean'],
                   '#2C3E50')

    h9 = uml_class(7.5, 3.0, 2.8, 'SchedulingTask',
                   ['- id: Integer', '- task_no: String', '- elderly_id: Integer',
                    '- status: String', '- priority: String', '- scheduled_date: Date',
                    '- distance_score: Float', '- final_score: Float'],
                   ['+ service_type: ServiceType', '+ provider: ServiceProvider'],
                   '#1ABC9C')

    h10 = uml_class(11.0, 3.0, 2.8, 'SchedulingModel',
                    ['- id: Integer', '- name: String', '- weight_distance: Float',
                     '- weight_rating: Float', '- weight_workload: Float'],
                    ['+ is_active: Boolean'],
                    '#D35400')

    h11 = uml_class(0.5, 0.3, 2.8, 'FamilyMember',
                    ['- id: Integer', '- elderly_id: Integer', '- name: String',
                     '- phone: String', '- relation: String', '- token: String'],
                    ['+ elderly: Elderly'],
                    '#34495E')

    # 关系线
    association(3.3, 10.0, 4.0, 10.0, '所属', '1', 'N')
    association(10.3, 10.0, 11.5, 10.0, '包含', '1', 'N')
    association(6.8, 8.0, 7.5, 8.0, '负责', '1', 'N')
    association(5.1, 6.0, 7.5, 7.0, '拥有', '1', 'N')
    association(1.9, 5.0, 5.1, 5.8, '产生', '1', 'N')
    association(3.3, 3.5, 3.5, 5.2, '创建', 'N', '1')
    association(6.0, 4.2, 7.5, 4.8, '关联', '1', 'N')
    association(8.9, 3.5, 11.0, 3.5, '使用', 'N', '1')
    association(1.9, 2.5, 3.5, 3.3, '属于', 'N', '1')

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'fig_2_10_uml_class.png'), dpi=150, bbox_inches='tight')
    plt.close()
    print('[OK] fig_2_10_uml_class.png')


def draw_sequence_diagram():
    """图2-11 小程序健康数据上传时序图"""
    fig, ax = plt.subplots(figsize=(14, 9))
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 9)
    ax.axis('off')
    ax.set_title('图2-11 小程序健康数据上传时序图', fontsize=16, fontweight='bold', pad=20)

    # 参与者
    participants = [
        (1.5, '用户\n(小程序)'),
        (4.5, 'Miniprogram\nAPI层'),
        (7.5, '业务逻辑层\n(预警判断)'),
        (10.5, '数据访问层\n(SQLAlchemy)'),
        (13.0, '数据库\n(MySQL)'),
    ]

    for x, name in participants:
        ax.text(x, 8.5, name, ha='center', va='center', fontsize=9, fontweight='bold',
                bbox=dict(boxstyle='round,pad=0.4', facecolor='#3498DB', edgecolor='#2C3E50'), color='white')
        ax.plot([x, x], [8.2, 0.5], '--', color='#7F8C8D', linewidth=1)

    def msg(x_from, x_to, y, text, color='#2C3E50', style='->'):
        ax.annotate('', xy=(x_to, y), xytext=(x_from, y),
                    arrowprops=dict(arrowstyle=style, color=color, lw=1.5))
        ax.text((x_from + x_to) / 2, y + 0.1, text, fontsize=7.5, ha='center', va='bottom', color=color)

    def activation(x, y_top, y_bottom, color='#AED6F1'):
        rect = FancyBboxPatch((x-0.12, y_bottom), 0.24, y_top - y_bottom,
                               boxstyle="round,pad=0.02", facecolor=color, edgecolor='#2980B9', linewidth=1)
        ax.add_patch(rect)

    # 消息流
    y = 7.8
    msg(1.5, 4.5, y, '1. POST /mp/health-record\n(带Token)')

    y = 7.2
    msg(4.5, 7.5, y, '2. 验证Token\n(_require_elderly)')

    y = 6.6
    msg(7.5, 4.5, y, '3. 返回用户对象', style='<-')

    y = 6.0
    msg(4.5, 7.5, y, '4. 校验权限\n(_get_elderly_ids_for_user)')

    y = 5.4
    msg(4.5, 7.5, y, '5. 数据范围校验\n(血压/血糖/血氧范围)')

    y = 4.8
    msg(7.5, 10.5, y, '6. 创建HealthRecord对象')
    activation(10.5, 5.2, 4.4)

    y = 4.2
    msg(10.5, 13.0, y, '7. INSERT INTO health_records')
    activation(13.0, 4.6, 3.8)

    y = 3.6
    msg(13.0, 10.5, y, '8. 返回record_id', style='<-')

    y = 3.0
    msg(7.5, 10.5, y, '9. _auto_check_warning()\n阈值判断')

    y = 2.4
    msg(10.5, 13.0, y, '10. INSERT INTO health_warnings\n(如超出阈值)')
    activation(13.0, 2.8, 2.0)

    y = 1.8
    msg(13.0, 10.5, y, '11. 提交事务', style='<-')

    y = 1.2
    msg(10.5, 4.5, y, '12. 返回{code:0, record_id}')

    y = 0.6
    msg(4.5, 1.5, y, '13. 返回JSON响应', style='<-')

    # 自调用
    ax.annotate('', xy=(7.7, 2.7), xytext=(7.3, 2.7),
                arrowprops=dict(arrowstyle='->', color='#E74C3C', lw=1.2,
                               connectionstyle="arc3,rad=0.5"))
    ax.text(7.5, 3.0, '自动预警判断', fontsize=7, ha='center', color='#E74C3C')

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'fig_2_11_sequence.png'), dpi=150, bbox_inches='tight')
    plt.close()
    print('[OK] fig_2_11_sequence.png')


def draw_state_machine_diagram():
    """图2-12 调度工单状态机图"""
    fig, ax = plt.subplots(figsize=(14, 8))
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 8)
    ax.axis('off')
    ax.set_title('图2-12 调度工单状态机图 (State Machine Diagram)', fontsize=16, fontweight='bold', pad=20)

    def state(x, y, w, h, name, color='#3498DB', desc=''):
        rect = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.15",
                               facecolor=color, edgecolor='#2C3E50', linewidth=2, alpha=0.9)
        ax.add_patch(rect)
        ax.text(x + w/2, y + h/2 + 0.15, name, ha='center', va='center',
                fontsize=11, fontweight='bold', color='white')
        if desc:
            ax.text(x + w/2, y + h/2 - 0.2, desc, ha='center', va='center',
                    fontsize=8, color='#ECF0F1')

    def initial(x, y):
        circle = plt.Circle((x, y), 0.2, facecolor='#2C3E50', edgecolor='#2C3E50')
        ax.add_patch(circle)

    def final(x, y):
        circle1 = plt.Circle((x, y), 0.25, facecolor='white', edgecolor='#2C3E50', linewidth=2)
        circle2 = plt.Circle((x, y), 0.15, facecolor='#2C3E50')
        ax.add_patch(circle1)
        ax.add_patch(circle2)

    def transition(x1, y1, x2, y2, label='', curve=0, color='#2C3E50'):
        if curve != 0:
            style = f"arc3,rad={curve}"
            ax.annotate('', xy=(x2, y2), xytext=(x1, y1),
                        arrowprops=dict(arrowstyle='->', color=color, lw=1.8,
                                       connectionstyle=style))
        else:
            ax.annotate('', xy=(x2, y2), xytext=(x1, y1),
                        arrowprops=dict(arrowstyle='->', color=color, lw=1.8))
        if label:
            mx, my = (x1+x2)/2, (y1+y2)/2
            ax.text(mx, my + 0.15, label, fontsize=8.5, ha='center', va='bottom',
                    color=color, fontweight='bold',
                    bbox=dict(boxstyle='round,pad=0.2', facecolor='white', edgecolor='none', alpha=0.9))

    # 状态节点
    state(5.5, 6.0, 3.0, 1.0, 'pending', '#95A5A6', '待派单')
    state(1.5, 3.5, 3.0, 1.0, 'assigned', '#3498DB', '已派单')
    state(5.5, 1.0, 3.0, 1.0, 'in_progress', '#E67E22', '进行中')
    state(9.5, 3.5, 3.0, 1.0, 'completed', '#27AE60', '已完成')

    # 初始和结束
    initial(6.0, 7.5)
    final(11.0, 1.0)

    # cancelled 状态
    state(0.5, 1.0, 2.5, 0.9, 'cancelled', '#7F8C8D', '已取消')

    # 转换
    transition(6.5, 7.3, 7.0, 7.0, '创建工单\n/创建过程日志')
    transition(7.0, 6.0, 4.5, 4.5, '派单\n/计算综合得分\n/更新状态')
    transition(3.0, 3.5, 5.5, 2.0, '开始服务\n/服务人员确认')
    transition(8.5, 2.0, 11.0, 3.5, '完成服务\n/更新完成时间\n/计算评分')
    transition(11.0, 3.5, 11.5, 1.5, '')

    # 取消路径
    transition(4.5, 6.0, 2.0, 1.9, '取消', -0.3)
    transition(2.5, 3.5, 2.0, 1.9, '取消', -0.2)

    # 评分自环
    transition(12.5, 3.8, 12.5, 4.2, '服务评分', 0.5, '#8E44AD')

    # 状态说明表
    table_data = [
        ['状态', '状态码', '说明'],
        ['待派单', 'pending', '工单已创建，等待调度派单'],
        ['已派单', 'assigned', '已指派服务商，等待开始'],
        ['进行中', 'in_progress', '服务人员正在提供服务'],
        ['已完成', 'completed', '服务已完成，可评分'],
        ['已取消', 'cancelled', '工单被取消，流程终止'],
    ]
    table = ax.table(cellText=table_data, loc='lower right',
                     bbox=[0.55, 0.02, 0.42, 0.25], cellLoc='left')
    table.auto_set_font_size(False)
    table.set_fontsize(8)
    for (i, j), cell in table.get_celld().items():
        if i == 0:
            cell.set_facecolor('#3498DB')
            cell.set_text_props(color='white', fontweight='bold')
        cell.set_edgecolor('#BDC3C7')

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'fig_2_12_state_machine.png'), dpi=150, bbox_inches='tight')
    plt.close()
    print('[OK] fig_2_12_state_machine.png')


def draw_module_structure_diagram():
    """图2-13 后端模块包结构UML图"""
    fig, ax = plt.subplots(figsize=(14, 10))
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 10)
    ax.axis('off')
    ax.set_title('图2-13 后端模块包结构图 (Package Diagram)', fontsize=16, fontweight='bold', pad=20)

    def package(x, y, w, h, name, sub_modules, color='#AED6F1'):
        rect = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.1",
                               facecolor='white', edgecolor=color, linewidth=2)
        ax.add_patch(rect)
        tab = FancyBboxPatch((x, y + h - 0.5), w * 0.4, 0.5, boxstyle="round,pad=0.05",
                              facecolor=color, edgecolor=color, linewidth=2)
        ax.add_patch(tab)
        ax.text(x + w*0.2, y + h - 0.25, name, ha='center', va='center',
                fontsize=10, fontweight='bold', color='white')
        for i, sub in enumerate(sub_modules):
            ax.text(x + 0.3, y + h - 0.9 - i * 0.35, '• ' + sub, fontsize=8.5, color='#2C3E50')

    def dependency(x1, y1, x2, y2, label=''):
        ax.annotate('', xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle='->', color='#E74C3C', lw=1.5, linestyle='--'))
        if label:
            mx, my = (x1+x2)/2, (y1+y2)/2
            ax.text(mx, my + 0.1, '<<import>>', fontsize=7, ha='center', color='#E74C3C', style='italic')

    # 顶层包
    package(5.5, 8.5, 3.0, 1.2, 'app (主应用)',
            ['create_app() 工厂函数', 'Flask app 实例', '全局配置管理'], '#2C3E50')

    # 路由层
    package(0.5, 6.0, 3.0, 2.0, 'routes (路由层)',
            ['api.py - 管理端API', 'miniprogram_api.py - 小程序API',
             'auth.py - 认证路由', 'elderly.py - 老人管理',
             'warnings.py - 预警管理', 'scheduling.py - 调度系统',
             'knowledge.py - 知识库', 'dashboard.py - 仪表盘'], '#3498DB')

    # 模型层
    package(5.5, 6.0, 3.0, 2.0, 'models (模型层)',
            ['User - 用户模型', 'Elderly - 老人档案',
             'HealthRecord - 健康记录', 'HealthWarning - 健康预警',
             'SchedulingTask - 调度工单', 'KnowledgeArticle - 知识库',
             'Doctor / Region / ...', 'db = SQLAlchemy()'], '#E67E22')

    # 工具层
    package(10.5, 6.0, 3.0, 2.0, 'utils (工具层)',
            ['cache.py - Redis缓存', 'hdfs_utils.py - HDFS工具',
             'mongo_utils.py - MongoDB工具', 'flume_logger.py - Flume日志',
             'python_analysis.py - Python分析'], '#27AE60')

    # ML层
    package(0.5, 2.5, 3.0, 2.0, 'ml_models (机器学习)',
            ['health_predictor.py - 风险预测', 'pytorch_predictor.py - PyTorch模型',
             'bp_risk_model.pkl - 血压模型', 'dm_risk_model.pkl - 糖尿病模型',
             'health_cluster_model.pkl - 聚类模型'], '#9B59B6')

    # 数据采集层
    package(5.5, 2.5, 3.0, 2.0, 'data_collection (数据采集)',
            ['health_crawler.py - 健康资讯爬虫', 'real_crawler.py - 真实爬虫',
             'batch_crawl.py - 批量采集', 'HealthNewsCrawler类',
             'MedicalInfoCrawler类', 'IoTDeviceCollector类'], '#E74C3C')

    # 数据处理层
    package(10.5, 2.5, 3.0, 2.0, 'data_processing (数据处理)',
            ['health_processor.py - 健康数据处理', 'HealthDataCleaner清洗器',
             'HealthAnalyzer分析器', 'ReportExporter导出器',
             'PDF报告生成', 'Excel导出'], '#16A085')

    # 依赖关系
    dependency(2.0, 6.0, 5.5, 7.0)
    dependency(7.0, 6.0, 7.0, 8.5)
    dependency(12.0, 6.0, 8.5, 7.0)
    dependency(2.0, 4.5, 2.0, 6.0)
    dependency(7.0, 4.5, 7.0, 6.0)
    dependency(12.0, 4.5, 12.0, 6.0)
    dependency(7.0, 2.5, 8.5, 2.5)
    dependency(12.0, 2.5, 10.5, 2.5)

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'fig_2_13_package.png'), dpi=150, bbox_inches='tight')
    plt.close()
    print('[OK] fig_2_13_package.png')


def draw_api_architecture_diagram():
    """图2-14 API接口分层架构图"""
    fig, ax = plt.subplots(figsize=(14, 10))
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 10)
    ax.axis('off')
    ax.set_title('图2-14 API接口分层架构图', fontsize=16, fontweight='bold', pad=20)

    def layer(y, h, label, color, items):
        rect = FancyBboxPatch((1, y), 12, h, boxstyle="round,pad=0.1",
                               facecolor=color, edgecolor='#2C3E50', linewidth=2, alpha=0.85)
        ax.add_patch(rect)
        ax.text(1.5, y + h/2, label, fontsize=11, fontweight='bold', va='center', color='white')
        for i, item in enumerate(items):
            ax.text(4.5 + i * 2.5, y + h/2, item, fontsize=9, ha='center', va='center',
                    color='white', fontweight='bold',
                    bbox=dict(boxstyle='round,pad=0.3', facecolor='white', alpha=0.2, edgecolor='none'))

    # 客户端层
    layer(8.8, 0.9, '客户端', '#2C3E50',
          ['PC管理后台', '微信小程序', 'IoT设备', '第三方系统'])

    # 网关/认证层
    layer(7.5, 0.9, '认证层', '#E74C3C',
          ['Session认证', 'Token认证', '权限校验', '请求限流'])

    # 路由层
    layer(6.2, 0.9, '路由层\n(Blueprint)', '#E67E22',
          ['api_bp', 'mp_bp', 'auth_bp', 'elderly_bp', 'warnings_bp', 'scheduling_bp'])

    # 业务服务层
    layer(4.9, 0.9, '业务服务层', '#F39C12',
          ['用户服务', '老人档案服务', '健康数据服务', '预警服务', '调度服务', 'ML预测服务'])

    # 数据访问层
    layer(3.6, 0.9, '数据访问层\n(DAO)', '#27AE60',
          ['SQLAlchemy\nORM', 'Redis\nCache', 'MongoDB\nDriver', 'HDFS\nClient', 'Spark\nConnector'])

    # 数据存储层
    layer(2.3, 0.9, '数据存储层', '#3498DB',
          ['MySQL', 'SQLite', 'Redis', 'MongoDB', 'HDFS', 'Parquet'])

    # 基础设施层
    layer(1.0, 0.9, '基础设施', '#8E44AD',
          ['Docker', 'Nginx', 'Flume', 'Cron任务', '日志系统', '监控告警'])

    # 垂直箭头
    for y_pos in [8.8, 7.5, 6.2, 4.9, 3.6, 2.3]:
        ax.annotate('', xy=(7, y_pos - 0.1), xytext=(7, y_pos + 0.9),
                    arrowprops=dict(arrowstyle='<->', color='#2C3E50', lw=1.5))

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'fig_2_14_api_arch.png'), dpi=150, bbox_inches='tight')
    plt.close()
    print('[OK] fig_2_14_api_arch.png')


def draw_ml_pipeline_diagram():
    """图2-15 机器学习模型训练与推理流程图"""
    fig, ax = plt.subplots(figsize=(14, 8))
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 8)
    ax.axis('off')
    ax.set_title('图2-15 机器学习模型训练与推理流水线', fontsize=16, fontweight='bold', pad=20)

    def box(x, y, w, h, text, color='#3498DB', fontsize=10):
        rect = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.1",
                               facecolor=color, edgecolor='#2C3E50', linewidth=2, alpha=0.9)
        ax.add_patch(rect)
        ax.text(x + w/2, y + h/2, text, ha='center', va='center',
                fontsize=fontsize, fontweight='bold', color='white', wrap=True)

    def arrow(x1, y1, x2, y2, label=''):
        ax.annotate('', xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle='->', color='#2C3E50', lw=2))
        if label:
            mx, my = (x1+x2)/2, (y1+y2)/2
            ax.text(mx, my + 0.15, label, fontsize=8, ha='center', color='#E74C3C',
                    fontweight='bold')

    # 训练流水线（上半部分）
    ax.text(7, 7.5, '【训练流水线】', fontsize=12, fontweight='bold', ha='center', color='#8E44AD')

    box(0.3, 6.3, 2.0, 0.9, '数据采集\nHealthRecord\n+ Elderly', '#3498DB', 9)
    box(2.8, 6.3, 2.0, 0.9, '数据预处理\n清洗/编码\n特征工程', '#2980B9', 9)
    box(5.3, 6.3, 2.0, 0.9, '数据集划分\n80%训练\n20%测试', '#1ABC9C', 9)
    box(7.8, 6.3, 2.5, 0.9, '模型训练\nRandomForest\n+ GBDT + KMeans', '#E67E22', 9)
    box(10.8, 6.3, 2.8, 0.9, '模型评估\n5折交叉验证\nAccuracy/AUC/F1', '#E74C3C', 9)

    arrow(2.3, 6.75, 2.8, 6.75)
    arrow(4.8, 6.75, 5.3, 6.75)
    arrow(7.3, 6.75, 7.8, 6.75)
    arrow(10.3, 6.75, 10.8, 6.75)

    # 模型保存
    box(5.5, 4.5, 3.0, 1.0, '模型持久化\nsaved_models/\nbp_risk_model.pkl\ndm_risk_model.pkl', '#9B59B6', 9)
    arrow(9.0, 6.3, 7.0, 5.5, '保存模型')

    # 推理流水线（下半部分）
    ax.text(7, 3.8, '【推理/预测流水线】', fontsize=12, fontweight='bold', ha='center', color='#27AE60')

    box(0.3, 2.3, 2.0, 0.9, 'API请求\nPOST /predict\n/disease-risk', '#3498DB', 9)
    box(2.8, 2.3, 2.0, 0.9, '参数校验\n输入特征验证\n数值范围检查', '#2980B9', 9)
    box(5.3, 2.3, 2.0, 0.9, '模型加载\njoblib.load\n(pkl文件)', '#1ABC9C', 9)
    box(7.8, 2.3, 2.5, 0.9, '特征向量化\nStandardScaler\n特征归一化', '#E67E22', 9)
    box(10.8, 2.3, 2.8, 0.9, '预测输出\n风险概率\n风险等级\n干预建议', '#27AE60', 9)

    arrow(2.3, 2.75, 2.8, 2.75)
    arrow(4.8, 2.75, 5.3, 2.75)
    arrow(7.3, 2.75, 7.8, 2.75)
    arrow(10.3, 2.75, 10.8, 2.75)

    # 模型加载箭头
    arrow(7.0, 4.5, 6.3, 3.2, '加载模型')

    # SHAP解释模块
    box(5.5, 0.5, 3.0, 1.0, 'SHAP可解释性\nforce_plot /\nsummary_plot\n特征贡献分析', '#D35400', 9)
    arrow(8.5, 2.3, 7.0, 1.5, '解释预测')

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'fig_2_15_ml_pipeline.png'), dpi=150, bbox_inches='tight')
    plt.close()
    print('[OK] fig_2_15_ml_pipeline.png')


if __name__ == '__main__':
    print('开始生成系统详细设计图表...')
    draw_uml_class_diagram()
    draw_sequence_diagram()
    draw_state_machine_diagram()
    draw_module_structure_diagram()
    draw_api_architecture_diagram()
    draw_ml_pipeline_diagram()
    print('\n所有系统详细设计图表生成完成！')
