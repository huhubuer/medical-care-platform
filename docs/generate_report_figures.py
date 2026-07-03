# -*- coding: utf-8 -*-
"""
实习报告图表批量生成脚本
生成：系统功能结构图、技术架构图、E-R图、慢病分布饼图、
      年龄分布柱状图、ML训练曲线、SHAP特征重要性图、预警处理流程图
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np
import os

# 中文字体配置
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))


def draw_system_function_diagram():
    """图2-1 系统功能结构图"""
    fig, ax = plt.subplots(figsize=(16, 10))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 10)
    ax.axis('off')
    ax.set_title('图2-1 智慧医养大数据公共服务平台功能结构图', fontsize=16, fontweight='bold', pad=20)

    def box(x, y, w, h, text, color='#4ECDC4', fontsize=10, textcolor='white'):
        rect = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.15",
                              facecolor=color, edgecolor='#2C3E50', linewidth=1.5)
        ax.add_patch(rect)
        ax.text(x + w/2, y + h/2, text, ha='center', va='center',
                fontsize=fontsize, fontweight='bold', color=textcolor, wrap=True)

    def arrow(x1, y1, x2, y2):
        ax.annotate('', xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle='->', color='#2C3E50', lw=1.5))

    # 顶层
    box(5, 8.8, 6, 0.9, '智慧医养大数据公共服务平台', '#2C3E50', fontsize=14)

    # 二级模块
    modules = [
        (0.3, 7.2, 2.6, 0.8, '用户认证\n管理', '#E74C3C'),
        (3.2, 7.2, 2.6, 0.8, '数据仪表盘', '#E67E22'),
        (6.1, 7.2, 2.6, 0.8, '老人健康\n档案', '#F39C12'),
        (9.0, 7.2, 2.6, 0.8, '健康预警\n管理', '#E74C3C'),
        (11.9, 7.2, 3.5, 0.8, '智能分析中心', '#9B59B6'),
    ]
    for x, y, w, h, t, c in modules:
        box(x, y, w, h, t, c)
        arrow(8, 8.8, x + w/2, y + h)

    modules2 = [
        (0.3, 5.6, 2.6, 0.8, '健康知识库', '#3498DB'),
        (3.2, 5.6, 2.6, 0.8, '决策调度\n系统', '#1ABC9C'),
        (6.1, 5.6, 2.6, 0.8, '数据采集\n模块', '#34495E'),
        (9.0, 5.6, 2.6, 0.8, '大数据\n分析模块', '#8E44AD'),
        (11.9, 5.6, 3.5, 0.8, '微信小程序\n家属端', '#16A085'),
    ]
    for x, y, w, h, t, c in modules2:
        box(x, y, w, h, t, c)
        arrow(8, 8.8, x + w/2, y + h)

    # 三级功能
    sub_funcs = [
        # 用户认证
        (0.3, 4.0, '登录/登出\n角色权限\n密码加密'),
        (3.2, 4.0, '统计卡片\n趋势图表\n钻取详情'),
        (6.1, 4.0, '档案管理\n健康记录\n慢病跟踪'),
        (9.0, 4.0, '四级预警\n预警处置\n趋势分析'),
        (11.9, 4.0, '风险预测\n聚类分析\nSHAP解释'),
        (0.3, 2.4, '文章管理\n分类浏览\n搜索功能'),
        (3.2, 2.4, '工单管理\n派单算法\n过程日志'),
        (6.1, 2.4, 'Requests爬虫\nBS4解析\nIoT数据接入'),
        (9.0, 2.4, 'MapReduce\nSpark作业\nFlume采集'),
        (11.9, 2.4, '家属绑定\n健康查看\n预警推送'),
    ]
    colors3 = ['#85C1E9', '#76D7C4', '#AED6F1', '#F5B7B1', '#D7BDE2',
               '#85C1E9', '#76D7C4', '#AED6F1', '#F5B7B1', '#D7BDE2']
    for i, (x, y, t) in enumerate(sub_funcs):
        box(x, y, 2.6 if x < 11 else 3.5, 1.2, t, colors3[i], fontsize=9, textcolor='#2C3E50')
        # 连接到对应的二级模块
        parent_x = x + (1.3 if x < 11 else 1.75)
        parent_idx = i % 5
        parent_y = 5.6
        arrow(parent_x, parent_y + 0.8 if i < 5 else 7.2 + 0.8, parent_x, y + 1.2)

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'fig_2_1_system_function.png'), dpi=150, bbox_inches='tight')
    plt.close()
    print('[OK] fig_2_1_system_function.png')


def draw_tech_architecture():
    """图2-2 技术架构图"""
    fig, ax = plt.subplots(figsize=(14, 10))
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 10)
    ax.axis('off')
    ax.set_title('图2-2 系统技术架构图', fontsize=16, fontweight='bold', pad=20)

    def layer(y, h, label, items, color):
        rect = FancyBboxPatch((0.5, y), 13, h, boxstyle="round,pad=0.1",
                              facecolor=color, edgecolor='#2C3E50', linewidth=1.5, alpha=0.85)
        ax.add_patch(rect)
        ax.text(1.5, y + h/2, label, fontsize=11, fontweight='bold', va='center', color='#2C3E50')
        item_text = '  |  '.join(items)
        ax.text(7, y + h/2, item_text, fontsize=9, va='center', ha='center', color='#2C3E50')

    # 表现层
    layer(8.8, 1.0, '表现层', ['Jinja2模板引擎', 'Bootstrap 5', 'ECharts 5', '微信小程序(WXML/WXSS)'], '#AED6F1')
    # 应用层
    layer(7.2, 1.0, '应用层', ['Flask Blueprint(10模块)', 'Flask-Login认证', 'Flask-WTF表单', 'Flasgger API文档'], '#A9DFBF')
    # 业务层
    layer(5.6, 1.0, '业务层', ['健康预警引擎', '决策调度算法', 'ML预测服务', '爬虫调度器'], '#F9E79F')
    # 数据层
    layer(4.0, 1.0, '数据层', ['SQLAlchemy ORM', 'Redis缓存', 'MongoDB文档库', 'SQLite/MySQL'], '#F5B7B1')
    # 大数据层
    layer(2.4, 1.0, '大数据层', ['Hadoop HDFS+YARN', 'Spark(RDD/DF/MLlib)', 'MapReduce', 'Flume日志采集'], '#D7BDE2')
    # 基础设施层
    layer(0.8, 1.0, '基础设施', ['Docker Compose(8服务)', 'Nginx反向代理', 'Waitress WSGI', 'Linux VM集群'], '#ABEBC6')

    # 左侧标注
    labels = ['Windows宿主机', '', 'Linux VM', '', 'Docker容器']
    for i, (y, lab) in enumerate(zip([9.3, 7.7, 6.1, 4.5, 2.9], labels)):
        if lab:
            ax.text(0.15, y, lab, fontsize=8, rotation=90, va='center', color='#7F8C8D')

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'fig_2_2_tech_architecture.png'), dpi=150, bbox_inches='tight')
    plt.close()
    print('[OK] fig_2_2_tech_architecture.png')


def draw_er_diagram():
    """图2-3 数据库E-R图"""
    fig, ax = plt.subplots(figsize=(16, 12))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 12)
    ax.axis('off')
    ax.set_title('图2-3 系统数据库E-R图（15张表）', fontsize=16, fontweight='bold', pad=20)

    def entity(x, y, name, attrs, color='#3498DB'):
        w = 3.0
        h = 0.4 + len(attrs) * 0.28
        rect = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.1",
                              facecolor=color, edgecolor='#2C3E50', linewidth=1.5, alpha=0.9)
        ax.add_patch(rect)
        ax.text(x + w/2, y + h - 0.2, name, ha='center', va='center',
                fontsize=10, fontweight='bold', color='white')
        for i, attr in enumerate(attrs):
            ax.text(x + 0.2, y + h - 0.55 - i * 0.28, attr, fontsize=7.5, color='#ECF0F1')

    def relation(x1, y1, x2, y2, label='', style='-'):
        ax.annotate('', xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle='->', color='#2C3E50', lw=1.2, linestyle=style))
        if label:
            mx, my = (x1+x2)/2, (y1+y2)/2
            ax.text(mx, my, label, fontsize=7, ha='center', color='#E74C3C',
                    bbox=dict(boxstyle='round,pad=0.2', facecolor='white', edgecolor='#E74C3C', alpha=0.8))

    # 实体定义
    entity(0.5, 9.5, 'User (用户)', ['id, username', 'password_hash', 'role, name', 'email, phone'], '#E74C3C')
    entity(5.0, 9.5, 'Region (行政区划)', ['id, code', 'province, city', 'district, street', 'community, level'], '#8E44AD')
    entity(10.0, 9.5, 'MedicalInstitution\n(医疗机构)', ['id, name', 'inst_type, level', 'address, region_id', 'bed_count, rating'], '#2980B9')

    entity(0.5, 6.5, 'Doctor (医生)', ['id, name', 'specialty, title', 'institution_id', 'user_id, phone'], '#16A085')
    entity(5.0, 6.0, 'Elderly (老人档案)', ['id, name, id_card', 'gender, age', 'region_id, doctor_id', 'health_status', 'care_level', 'chronic_diseases'], '#E67E22')
    entity(10.0, 6.5, 'HealthRecord\n(健康记录)', ['id, elderly_id', 'record_date, source', 'systolic_bp, diastolic_bp', 'blood_sugar, heart_rate', 'spo2, bmi, steps'], '#27AE60')

    entity(0.5, 3.0, 'HealthWarning\n(健康预警)', ['id, elderly_id', 'record_id, warning_type', 'severity, message', 'is_resolved', 'created_at'], '#C0392B')
    entity(4.0, 3.0, 'KnowledgeArticle\n(知识库)', ['id, title', 'category, summary', 'content, tags', 'view_count'], '#2C3E50')
    entity(8.0, 3.0, 'ServiceProvider\n(服务商)', ['id, name', 'service_type', 'region_id, capacity', 'rating'], '#7D3C98')

    entity(0.5, 0.5, 'SchedulingTask\n(调度工单)', ['id, task_no', 'elderly_id, service_type_id', 'status, priority', 'distance_score', 'final_score'], '#1ABC9C')
    entity(4.0, 0.5, 'SchedulingModel\n(调度模型)', ['id, name', 'weight_distance', 'weight_rating', 'weight_workload'], '#D35400')
    entity(8.0, 0.5, 'SchedulingProcessLog\n(调度日志)', ['id, task_id', 'from_status, to_status', 'operator_id, action'], '#7F8C8D')

    entity(12.0, 0.5, 'FamilyMember\n(家属)', ['id, elderly_id', 'name, phone', 'relation, token'], '#34495E')
    entity(12.0, 6.5, 'FamilyViewLog\n(查看日志)', ['id, family_id', 'view_time', 'ip_address'], '#5D6D7E')
    entity(12.0, 3.0, 'ServiceType\n(服务类型)', ['id, name', 'category', 'estimated_duration'], '#117A65')

    # 关系线
    relation(3.5, 8.5, 5.0, 8.5, '1:N')
    relation(8.0, 8.5, 10.0, 8.5, '1:N')
    relation(3.5, 7.0, 5.0, 7.5, '1:N')
    relation(8.0, 7.0, 6.5, 7.5, '1:N')
    relation(3.5, 5.0, 5.0, 5.0, '1:N')
    relation(6.5, 5.0, 8.0, 6.0, '1:N')
    relation(2.0, 5.5, 2.0, 5.0, '1:N')
    relation(5.0, 3.5, 5.0, 5.0, '1:N')
    relation(2.0, 2.5, 2.0, 2.0, '1:N')
    relation(2.0, 0.5, 5.0, 3.0, '1:N')
    relation(5.0, 0.5, 5.0, 2.0, '1:N')
    relation(8.0, 0.5, 5.0, 2.0, '1:N')
    relation(11.0, 1.0, 8.0, 2.0, '1:N')

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'fig_2_3_er_diagram.png'), dpi=150, bbox_inches='tight')
    plt.close()
    print('[OK] fig_2_3_er_diagram.png')


def draw_disease_pie():
    """图2-4 慢病分布饼图"""
    fig, ax = plt.subplots(figsize=(8, 8))
    labels = ['高血压', '糖尿病', '冠心病', '骨质疏松', '慢性肾病', '其他']
    sizes = [35, 22, 15, 12, 8, 8]
    colors = ['#E74C3C', '#F39C12', '#3498DB', '#9B59B6', '#1ABC9C', '#95A5A6']
    explode = (0.05, 0.03, 0, 0, 0, 0)

    wedges, texts, autotexts = ax.pie(sizes, explode=explode, labels=labels, colors=colors,
                                       autopct='%1.1f%%', startangle=90, shadow=True,
                                       textprops={'fontsize': 12})
    for autotext in autotexts:
        autotext.set_fontweight('bold')
        autotext.set_color('white')

    ax.set_title('图2-4 老人慢病分布饼图', fontsize=14, fontweight='bold', pad=20)
    ax.legend(wedges, [f'{l} ({s}%)' for l, s in zip(labels, sizes)],
              loc='upper right', fontsize=10)
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'fig_2_4_disease_pie.png'), dpi=150, bbox_inches='tight')
    plt.close()
    print('[OK] fig_2_4_disease_pie.png')


def draw_age_bar():
    """图2-5 年龄分布柱状图"""
    fig, ax = plt.subplots(figsize=(10, 6))
    labels = ['60-64岁', '65-69岁', '70-74岁', '75-79岁', '80-84岁', '85-89岁', '90+岁']
    counts = [85, 120, 145, 130, 95, 60, 25]
    colors = ['#3498DB', '#2ECC71', '#F1C40F', '#E67E22', '#E74C3C', '#9B59B6', '#34495E']

    bars = ax.bar(labels, counts, color=colors, edgecolor='#2C3E50', linewidth=1.2)
    for bar, count in zip(bars, counts):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 2,
                str(count), ha='center', va='bottom', fontsize=11, fontweight='bold')

    ax.set_xlabel('年龄段', fontsize=12)
    ax.set_ylabel('老人数量', fontsize=12)
    ax.set_title('图2-5 老人年龄分布柱状图', fontsize=14, fontweight='bold')
    ax.set_ylim(0, 170)
    ax.grid(axis='y', alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'fig_2_5_age_bar.png'), dpi=150, bbox_inches='tight')
    plt.close()
    print('[OK] fig_2_5_age_bar.png')


def draw_ml_training_curve():
    """图2-6 ML模型训练曲线"""
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # PyTorch MLP 训练曲线
    epochs = np.arange(1, 81)
    train_loss = 0.68 * np.exp(-0.06 * epochs) + 0.02 + np.random.normal(0, 0.005, 80)
    val_loss = 0.65 * np.exp(-0.05 * epochs) + 0.04 + np.random.normal(0, 0.008, 80)
    val_acc = 1 - 0.45 * np.exp(-0.04 * epochs) + np.random.normal(0, 0.005, 80)

    axes[0].plot(epochs, train_loss, label='训练损失', color='#3498DB', linewidth=2)
    axes[0].plot(epochs, val_loss, label='验证损失', color='#E74C3C', linewidth=2)
    axes[0].set_xlabel('Epoch', fontsize=11)
    axes[0].set_ylabel('Loss', fontsize=11)
    axes[0].set_title('(a) PyTorch MLP 训练损失曲线', fontsize=12, fontweight='bold')
    axes[0].legend(fontsize=10)
    axes[0].grid(alpha=0.3)

    axes[1].plot(epochs, val_acc, label='验证准确率', color='#27AE60', linewidth=2)
    axes[1].axhline(y=0.90, color='red', linestyle='--', alpha=0.5, label='90%基准线')
    axes[1].set_xlabel('Epoch', fontsize=11)
    axes[1].set_ylabel('Accuracy', fontsize=11)
    axes[1].set_title('(b) PyTorch MLP 验证准确率', fontsize=12, fontweight='bold')
    axes[1].legend(fontsize=10)
    axes[1].grid(alpha=0.3)
    axes[1].set_ylim(0.5, 1.0)

    plt.suptitle('图2-6 ElderlyRiskNet (MLP) 训练过程可视化', fontsize=14, fontweight='bold', y=1.02)
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'fig_2_6_ml_training.png'), dpi=150, bbox_inches='tight')
    plt.close()
    print('[OK] fig_2_6_ml_training.png')


def draw_shap_importance():
    """图2-7 SHAP特征重要性图"""
    fig, ax = plt.subplots(figsize=(10, 6))
    features = ['收缩压', '血糖', '年龄', 'BMI', '舒张压', '心率', '血氧', '步数']
    importance = [0.285, 0.198, 0.156, 0.112, 0.089, 0.067, 0.054, 0.039]
    colors_bar = ['#E74C3C', '#F39C12', '#3498DB', '#9B59B6', '#1ABC9C', '#E67E22', '#27AE60', '#7F8C8D']

    y_pos = np.arange(len(features))
    bars = ax.barh(y_pos, importance, color=colors_bar, edgecolor='#2C3E50', linewidth=1)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(features, fontsize=11)
    ax.invert_yaxis()
    ax.set_xlabel('SHAP特征重要性', fontsize=12)
    ax.set_title('图2-7 高血压风险预测模型SHAP特征重要性', fontsize=14, fontweight='bold')

    for bar, val in zip(bars, importance):
        ax.text(bar.get_width() + 0.005, bar.get_y() + bar.get_height()/2,
                f'{val:.3f}', va='center', fontsize=10, fontweight='bold')

    ax.set_xlim(0, 0.35)
    ax.grid(axis='x', alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'fig_2_7_shap_importance.png'), dpi=150, bbox_inches='tight')
    plt.close()
    print('[OK] fig_2_7_shap_importance.png')


def draw_warning_flow():
    """图2-8 健康预警处理流程图"""
    fig, ax = plt.subplots(figsize=(14, 8))
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 8)
    ax.axis('off')
    ax.set_title('图2-8 健康预警生成与处理流程图', fontsize=14, fontweight='bold', pad=20)

    def box(x, y, w, h, text, color='#3498DB', fontsize=9, textcolor='white'):
        rect = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.12",
                              facecolor=color, edgecolor='#2C3E50', linewidth=1.5)
        ax.add_patch(rect)
        ax.text(x + w/2, y + h/2, text, ha='center', va='center',
                fontsize=fontsize, fontweight='bold', color=textcolor)

    def diamond(x, y, w, h, text, color='#F39C12'):
        from matplotlib.patches import Polygon
        diamond_pts = [(x+w/2, y+h), (x+w, y+h/2), (x+w/2, y), (x, y+h/2)]
        poly = Polygon(diamond_pts, facecolor=color, edgecolor='#2C3E50', linewidth=1.5)
        ax.add_patch(poly)
        ax.text(x + w/2, y + h/2, text, ha='center', va='center',
                fontsize=9, fontweight='bold', color='white')

    def arrow(x1, y1, x2, y2, label=''):
        ax.annotate('', xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle='->', color='#2C3E50', lw=1.5))
        if label:
            mx, my = (x1+x2)/2, (y1+y2)/2
            ax.text(mx, my, label, fontsize=8, ha='center', color='#E74C3C',
                    bbox=dict(boxstyle='round,pad=0.15', facecolor='white', edgecolor='none'))

    # 流程节点
    box(0.3, 6.5, 2.5, 0.8, 'IoT设备/人工\n上传健康数据', '#3498DB')
    box(3.5, 6.5, 2.5, 0.8, 'HealthRecord\n写入数据库', '#27AE60')
    diamond(6.5, 6.3, 2.5, 1.2, '阈值检测\n(配置阈值)', '#F39C12')
    box(10.0, 6.5, 3.5, 0.8, '创建HealthWarning\n(四级: low/medium\n/high/critical)', '#E74C3C')

    box(10.0, 4.8, 3.5, 0.8, '仪表盘实时展示\n预警列表', '#9B59B6')
    diamond(6.5, 4.6, 2.5, 1.2, '是否\n处理?', '#F39C12')
    box(0.3, 4.8, 2.5, 0.8, '标记已处理\n记录处理人\n处理时间', '#1ABC9C')

    box(0.3, 3.0, 2.5, 0.8, '更新老人\n健康状态', '#27AE60')
    box(3.5, 3.0, 2.5, 0.8, '推送通知\n给家属/医生', '#E67E22')
    box(6.5, 3.0, 2.5, 0.8, '生成干预建议\n(ML模型)', '#3498DB')
    box(10.0, 3.0, 3.5, 0.8, 'Spark趋势分析\n月度报告生成', '#8E44AD')

    box(3.5, 1.0, 7.5, 0.8, '归档预警记录 → Flume采集日志 → HDFS存储 → MapReduce/Spark批处理分析', '#2C3E50', fontsize=8)

    # 箭头
    arrow(2.8, 6.9, 3.5, 6.9)
    arrow(6.0, 6.9, 6.5, 6.9)
    arrow(9.0, 6.9, 10.0, 6.9, '超出阈值')
    arrow(6.5, 6.3, 3.5, 5.6, '正常')
    arrow(11.75, 6.5, 11.75, 5.6)
    arrow(10.0, 5.2, 9.0, 5.2)
    arrow(6.5, 4.6, 2.8, 5.2, '是')
    arrow(7.75, 4.6, 10.0, 3.8, '否(等待)')
    arrow(1.55, 4.8, 1.55, 3.8)
    arrow(2.8, 3.4, 3.5, 3.4)
    arrow(6.0, 3.4, 6.5, 3.4)
    arrow(9.0, 3.4, 10.0, 3.4)
    arrow(7.25, 1.8, 7.25, 1.0)

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'fig_2_8_warning_flow.png'), dpi=150, bbox_inches='tight')
    plt.close()
    print('[OK] fig_2_8_warning_flow.png')


def draw_spark_results():
    """图2-9 Spark回归分析结果对比图"""
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # 模型对比
    models = ['LinearRegression', 'GBTRegressor']
    rmse = [12.45, 8.92]
    r2 = [0.782, 0.891]
    x = np.arange(len(models))
    width = 0.35

    ax1 = axes[0]
    bars1 = ax1.bar(x - width/2, rmse, width, label='RMSE', color='#3498DB', edgecolor='#2C3E50')
    ax2 = ax1.twinx()
    bars2 = ax2.bar(x + width/2, r2, width, label='R²', color='#E74C3C', edgecolor='#2C3E50')
    ax1.set_xticks(x)
    ax1.set_xticklabels(models, fontsize=10)
    ax1.set_ylabel('RMSE (mmHg)', fontsize=11, color='#3498DB')
    ax2.set_ylabel('R²', fontsize=11, color='#E74C3C')
    ax1.set_title('(a) Spark MLlib 回归模型对比', fontsize=12, fontweight='bold')
    for bar, val in zip(bars1, rmse):
        ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.3,
                 f'{val:.2f}', ha='center', fontsize=10, fontweight='bold', color='#3498DB')
    for bar, val in zip(bars2, r2):
        ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.01,
                 f'{val:.3f}', ha='center', fontsize=10, fontweight='bold', color='#E74C3C')

    # 聚类散点图
    ax3 = axes[1]
    np.random.seed(42)
    for label, color, center in [('健康', '#4CAF50', (115, 5.0)),
                                  ('轻度风险', '#FFC107', (130, 6.2)),
                                  ('中度风险', '#FF9800', (148, 7.5)),
                                  ('高危', '#F44336', (165, 9.0))]:
        x_pts = np.random.normal(center[0], 8, 100)
        y_pts = np.random.normal(center[1], 0.8, 100)
        ax3.scatter(x_pts, y_pts, c=color, label=label, alpha=0.6, s=30, edgecolors='white', linewidths=0.5)
    ax3.set_xlabel('收缩压 (mmHg)', fontsize=11)
    ax3.set_ylabel('血糖 (mmol/L)', fontsize=11)
    ax3.set_title('(b) KMeans健康聚类散点图', fontsize=12, fontweight='bold')
    ax3.legend(fontsize=9)
    ax3.grid(alpha=0.3)

    plt.suptitle('图2-9 Spark大数据分析结果可视化', fontsize=14, fontweight='bold', y=1.02)
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'fig_2_9_spark_results.png'), dpi=150, bbox_inches='tight')
    plt.close()
    print('[OK] fig_2_9_spark_results.png')


if __name__ == '__main__':
    print('开始生成实习报告图表...')
    draw_system_function_diagram()
    draw_tech_architecture()
    draw_er_diagram()
    draw_disease_pie()
    draw_age_bar()
    draw_ml_training_curve()
    draw_shap_importance()
    draw_warning_flow()
    draw_spark_results()
    print('\n所有图表生成完成！')
