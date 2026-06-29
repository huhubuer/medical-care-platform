"""
知识点6：Python数据挖掘 - 健康风险预测 & 聚类分析
==================================================
模型一：慢病风险分类器（Random Forest）
  - 输入：年龄、BMI、收缩压、血糖、心率等
  - 输出：高血压风险概率、糖尿病风险概率

模型二：健康状态聚类（KMeans）
  - 将老人按健康状态分为K组
  - 辅助医护人员进行分级管理

训练数据：由数据库健康记录生成
"""
import os
import sys
import json
import warnings
import numpy as np
import joblib
from typing import Optional

from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import (accuracy_score, classification_report,
                              confusion_matrix, roc_auc_score)
from sklearn.pipeline import Pipeline

warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# 模型保存路径
MODEL_DIR = os.path.join(os.path.dirname(__file__), 'saved_models')
os.makedirs(MODEL_DIR, exist_ok=True)

BP_MODEL_PATH = os.path.join(MODEL_DIR, 'bp_risk_model.pkl')
DM_MODEL_PATH = os.path.join(MODEL_DIR, 'dm_risk_model.pkl')
CLUSTER_MODEL_PATH = os.path.join(MODEL_DIR, 'health_cluster_model.pkl')
SCALER_PATH = os.path.join(MODEL_DIR, 'scaler.pkl')


# ─────────────────────────────────────────────────────────────────
# 1. 数据准备
# ─────────────────────────────────────────────────────────────────
def prepare_training_data():
    """
    从数据库提取特征和标签，构建训练集
    特征: 年龄, BMI, 收缩压, 舒张压, 血糖, 心率, 血氧, 步数
    标签: 高血压风险(0/1), 糖尿病风险(0/1)
    """
    try:
        from app_factory import create_app
        from models.models import HealthRecord, Elderly
        app = create_app('development')
        with app.app_context():
            import pandas as pd
            records = (
                HealthRecord.query
                .join(Elderly, Elderly.id == HealthRecord.elderly_id)
                .with_entities(
                    Elderly.age,
                    HealthRecord.systolic_bp,
                    HealthRecord.diastolic_bp,
                    HealthRecord.blood_sugar,
                    HealthRecord.heart_rate,
                    HealthRecord.spo2,
                    HealthRecord.bmi,
                    HealthRecord.steps,
                ).all()
            )
            df = pd.DataFrame(records,
                              columns=['age', 'systolic_bp', 'diastolic_bp',
                                       'blood_sugar', 'heart_rate', 'spo2', 'bmi', 'steps'])
            df.dropna(inplace=True)
            # 生成标签
            df['bp_risk'] = (df['systolic_bp'] >= 140).astype(int)
            df['dm_risk'] = (df['blood_sugar'] >= 7.0).astype(int)
            return df
    except Exception:
        # 数据库未初始化时使用模拟数据
        return _generate_mock_data()


def _generate_mock_data():
    """生成模拟训练数据（当数据库不可用时）
    
    数据设计原则：收缩压和血糖只有弱相关（共病率约40%），
    即收缩压高的人不一定血糖高，更贴近真实医学分布。
    """
    import pandas as pd
    np.random.seed(42)
    n = 2000

    # ── 年龄 ──
    age = np.random.randint(60, 95, n)

    # ── 收缩压：约30%为高血压（>=140），其余正常/临界 ──
    is_hypertension = np.random.rand(n) < 0.30
    systolic_bp = np.where(
        is_hypertension,
        np.random.normal(155, 15, n).clip(140, 200),   # 高血压组
        np.random.normal(125, 12, n).clip(90, 139)      # 正常组
    )
    diastolic_bp = np.where(
        is_hypertension,
        np.random.normal(95, 10, n).clip(85, 120),
        np.random.normal(80, 8, n).clip(50, 84)
    )

    # ── 血糖：约20%为糖尿病（>=7.0），与血压仅弱相关 ──
    # 高血压患者中约40%同时血糖偏高（共病），非高血压中约10%
    is_diabetes = np.zeros(n, dtype=bool)
    for i in range(n):
        if is_hypertension[i]:
            is_diabetes[i] = np.random.rand() < 0.40  # 共病率40%
        else:
            is_diabetes[i] = np.random.rand() < 0.10  # 仅10%血糖高
    blood_sugar = np.where(
        is_diabetes,
        np.random.normal(8.5, 2.0, n).clip(7.0, 20.0),
        np.random.normal(5.2, 0.9, n).clip(3.0, 6.9)
    )

    # ── 其他特征独立生成 ──
    heart_rate = np.random.normal(75, 12, n).clip(45, 130)
    spo2 = np.random.normal(97, 2, n).clip(90, 100)
    # BMI与高血压弱相关
    bmi = np.where(
        is_hypertension,
        np.random.normal(26, 4, n).clip(18, 40),
        np.random.normal(23, 3.5, n).clip(16, 35)
    )
    steps = np.where(
        is_hypertension | is_diabetes,
        np.random.randint(200, 4000, n).astype(float),
        np.random.randint(1500, 9000, n).astype(float)
    )

    df = pd.DataFrame({
        'age':          age,
        'systolic_bp':  np.round(systolic_bp, 1),
        'diastolic_bp': np.round(diastolic_bp, 1),
        'blood_sugar':  np.round(blood_sugar, 1),
        'heart_rate':   np.round(heart_rate, 1),
        'spo2':         np.round(spo2, 1),
        'bmi':          np.round(bmi, 1),
        'steps':        steps,
    })
    df['bp_risk'] = (df['systolic_bp'] >= 140).astype(int)
    df['dm_risk'] = (df['blood_sugar'] >= 7.0).astype(int)
    return df


# ─────────────────────────────────────────────────────────────────
# 2. 模型训练
# ─────────────────────────────────────────────────────────────────
FEATURE_COLS = ['age', 'systolic_bp', 'diastolic_bp',
                'blood_sugar', 'heart_rate', 'spo2', 'bmi', 'steps']


def train_risk_models():
    """
    训练高血压和糖尿病风险预测模型
    使用随机森林分类器 + 5折交叉验证评估
    """
    print('🤖 开始训练慢病风险预测模型...')
    df = prepare_training_data()
    X = df[FEATURE_COLS].values
    y_bp = df['bp_risk'].values
    y_dm = df['dm_risk'].values

    # 数据集划分
    X_train, X_test, y_bp_train, y_bp_test = train_test_split(
        X, y_bp, test_size=0.2, random_state=42, stratify=y_bp)
    _, _, y_dm_train, y_dm_test = train_test_split(
        X, y_dm, test_size=0.2, random_state=42, stratify=y_dm)

    # ── 模型一：高血压风险预测（Random Forest）────────────────────
    bp_pipeline = Pipeline([
        ('scaler', StandardScaler()),
        ('clf', RandomForestClassifier(
            n_estimators=100,
            max_depth=8,
            min_samples_leaf=5,
            class_weight='balanced',
            random_state=42,
            n_jobs=-1
        ))
    ])
    bp_pipeline.fit(X_train, y_bp_train)
    bp_pred = bp_pipeline.predict(X_test)
    bp_proba = bp_pipeline.predict_proba(X_test)[:, 1]
    bp_cv = cross_val_score(bp_pipeline, X, y_bp, cv=5, scoring='f1').mean()

    print(f'\n  📊 高血压风险模型:')
    print(f'     准确率: {accuracy_score(y_bp_test, bp_pred):.4f}')
    print(f'     AUC:    {roc_auc_score(y_bp_test, bp_proba):.4f}')
    print(f'     5折F1:  {bp_cv:.4f}')

    # ── 模型二：糖尿病风险预测（Gradient Boosting）───────────────
    dm_pipeline = Pipeline([
        ('scaler', StandardScaler()),
        ('clf', GradientBoostingClassifier(
            n_estimators=100,
            learning_rate=0.1,
            max_depth=5,
            random_state=42
        ))
    ])
    dm_pipeline.fit(X_train, y_dm_train)
    dm_pred = dm_pipeline.predict(X_test)
    dm_proba = dm_pipeline.predict_proba(X_test)[:, 1]
    dm_cv = cross_val_score(dm_pipeline, X, y_dm, cv=5, scoring='f1').mean()

    print(f'\n  📊 糖尿病风险模型:')
    print(f'     准确率: {accuracy_score(y_dm_test, dm_pred):.4f}')
    print(f'     AUC:    {roc_auc_score(y_dm_test, dm_proba):.4f}')
    print(f'     5折F1:  {dm_cv:.4f}')

    # 特征重要性
    feature_names = ['年龄', '收缩压', '舒张压', '血糖', '心率', '血氧', 'BMI', '步数']
    bp_importances = bp_pipeline.named_steps['clf'].feature_importances_
    print(f'\n  🔍 高血压风险关键特征（Top3）:')
    top3_idx = np.argsort(bp_importances)[::-1][:3]
    for i in top3_idx:
        print(f'     {feature_names[i]}: {bp_importances[i]:.4f}')

    # 保存模型
    joblib.dump(bp_pipeline, BP_MODEL_PATH)
    joblib.dump(dm_pipeline, DM_MODEL_PATH)
    print(f'\n✅ 模型已保存至 {MODEL_DIR}/')
    return bp_pipeline, dm_pipeline


def train_cluster_model(n_clusters: int = 4):
    """
    健康状态聚类分析
    将老人划分为：健康、轻度风险、中度风险、高危 四组
    """
    print('🔍 开始健康状态聚类分析...')
    df = prepare_training_data()
    X = df[['systolic_bp', 'blood_sugar', 'spo2', 'bmi', 'heart_rate']].values

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    labels = kmeans.fit_predict(X_scaled)

    # 分析各簇的均值特征，按均值收缩压排序确定风险级别
    import pandas as pd
    df['cluster'] = labels
    cluster_stats = df.groupby('cluster')[
        ['systolic_bp', 'blood_sugar', 'spo2', 'bmi']].mean()
    # 按收缩压从低到高排序，赋予风险标签
    cluster_stats = cluster_stats.sort_values('systolic_bp')
    risk_labels = ['健康', '轻度风险', '中度风险', '高危']
    cluster_stats['risk_label'] = risk_labels[:len(cluster_stats)]

    cluster_pipeline = {'scaler': scaler, 'kmeans': kmeans,
                        'cluster_stats': cluster_stats}
    joblib.dump(cluster_pipeline, CLUSTER_MODEL_PATH)
    print(f'✅ 聚类模型已保存，各簇统计:')
    print(cluster_stats.to_string())
    return cluster_pipeline


# ─────────────────────────────────────────────────────────────────
# 3. 预测接口（供 Flask API 调用）
# ─────────────────────────────────────────────────────────────────
def predict_risk(input_data: dict) -> dict:
    """
    慢病风险预测接口
    input_data: {
        age, systolic_bp, diastolic_bp, blood_sugar,
        heart_rate, spo2, bmi, steps
    }
    """
    # 加载或训练模型
    if not os.path.exists(BP_MODEL_PATH):
        train_risk_models()

    bp_model = joblib.load(BP_MODEL_PATH)
    dm_model = joblib.load(DM_MODEL_PATH)

    # 构建特征向量
    features = np.array([[
        float(input_data.get('age', 70)),
        float(input_data.get('systolic_bp', 130)),
        float(input_data.get('diastolic_bp', 85)),
        float(input_data.get('blood_sugar', 6.0)),
        float(input_data.get('heart_rate', 75)),
        float(input_data.get('spo2', 97)),
        float(input_data.get('bmi', 24)),
        float(input_data.get('steps', 3000)),
    ]])

    bp_prob = float(bp_model.predict_proba(features)[0][1])
    dm_prob = float(dm_model.predict_proba(features)[0][1])

    # 综合风险评分（加权平均）
    overall_score = round((bp_prob * 0.5 + dm_prob * 0.5) * 100, 1)
    risk_level = ('高危' if overall_score >= 70 else
                  '中危' if overall_score >= 40 else '低危')

    return {
        'bp_risk_prob': round(bp_prob * 100, 1),
        'dm_risk_prob': round(dm_prob * 100, 1),
        'overall_score': overall_score,
        'risk_level': risk_level,
        'recommendations': _get_recommendations(risk_level, input_data),
    }


def _get_recommendations(risk_level: str, data: dict) -> list:
    """根据风险等级生成干预建议"""
    recs = []
    if float(data.get('systolic_bp', 0)) >= 140:
        recs.append('⚠️ 收缩压偏高，建议立即联系责任医生复诊')
    if float(data.get('blood_sugar', 0)) >= 7.0:
        recs.append('⚠️ 血糖偏高，建议控制饮食，增加运动量')
    if float(data.get('spo2', 99)) < 95:
        recs.append('🚨 血氧偏低，建议休息并立即就医评估')
    if float(data.get('bmi', 25)) >= 28:
        recs.append('💡 BMI偏高，建议适当控制体重，低脂饮食')
    if risk_level == '高危':
        recs.append('🏥 综合风险较高，建议安排专科医生定期随访')
    if not recs:
        recs.append('✅ 健康指标良好，保持现有生活方式，定期监测')
    return recs


def get_clustering_data() -> dict:
    """
    获取聚类分析结果（供ECharts散点图使用）
    返回：各老人的收缩压、血糖、聚类标签
    """
    if not os.path.exists(CLUSTER_MODEL_PATH):
        train_cluster_model()

    cluster_pipeline = joblib.load(CLUSTER_MODEL_PATH)
    df = prepare_training_data()

    X = df[['systolic_bp', 'blood_sugar', 'spo2', 'bmi', 'heart_rate']].values
    X_scaled = cluster_pipeline['scaler'].transform(X)
    labels = cluster_pipeline['kmeans'].predict(X_scaled)
    df['cluster'] = labels

    # 获取簇标签映射
    stats = cluster_pipeline['cluster_stats']
    risk_map = stats['risk_label'].to_dict()

    # 随机采样500条用于前端展示（减少数据量）
    sample = df.sample(min(500, len(df)), random_state=42)
    scatter_data = []
    colors = {'健康': '#4CAF50', '轻度风险': '#FFC107', '中度风险': '#FF9800', '高危': '#F44336'}

    for _, row in sample.iterrows():
        risk_label = risk_map.get(row['cluster'], '未知')
        scatter_data.append({
            'systolic_bp': round(row['systolic_bp'], 1),
            'blood_sugar': round(row['blood_sugar'], 1),
            'cluster': risk_label,
            'color': colors.get(risk_label, '#9E9E9E'),
        })
    # 各簇统计
    cluster_summary = []
    for _, row in stats.iterrows():
        label = row['risk_label']
        cnt = int((df['cluster'] == stats.index[stats['risk_label'] == label].tolist()[0]
                   ).sum())
        cluster_summary.append({
            'label': label,
            'count': cnt,
            'avg_bp': round(row['systolic_bp'], 1),
            'avg_sugar': round(row['blood_sugar'], 1),
        })
    return {'scatter': scatter_data, 'summary': cluster_summary}


# ─────────────────────────────────────────────────────────────────
# 4. SHAP 可解释性分析
# ─────────────────────────────────────────────────────────────────
def explain_with_shap(input_data: dict = None,
                       model_type: str = 'bp',
                       save_plot: bool = True) -> dict:
    """
    使用 SHAP 解释模型预测结果
    返回各特征对单次预测的贡献值（force_plot 数据）

    参数:
        input_data: 单条预测输入，None 时使用测试集第一条
        model_type: 'bp' (高血压) 或 'dm' (糖尿病)
        save_plot: 是否保存 force_plot PNG

    返回:
        {
            'base_value': float,           # 模型基线
            'shap_values': {feature: float},  # 各特征贡献
            'prediction': float,            # 预测概率
            'plot_path': str,               # force_plot 图路径
        }
    """
    try:
        import shap
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        return {'error': 'shap 未安装，请运行: pip install shap'}

    # 加载或训练模型
    if not os.path.exists(BP_MODEL_PATH):
        train_risk_models()

    model_path = BP_MODEL_PATH if model_type == 'bp' else DM_MODEL_PATH
    pipeline = joblib.load(model_path)
    classifier = pipeline.named_steps['clf']
    scaler = pipeline.named_steps['scaler']

    # 准备背景数据（用训练集的均值近似）
    df = prepare_training_data()
    X = df[FEATURE_COLS].values
    X_scaled = scaler.transform(X)

    feature_names = ['年龄', '收缩压', '舒张压', '血糖', '心率', '血氧', 'BMI', '步数']

    # 待解释样本
    if input_data is None:
        sample = X_scaled[0:1]
    else:
        feat_vec = np.array([[
            float(input_data.get('age', 70)),
            float(input_data.get('systolic_bp', 130)),
            float(input_data.get('diastolic_bp', 85)),
            float(input_data.get('blood_sugar', 6.0)),
            float(input_data.get('heart_rate', 75)),
            float(input_data.get('spo2', 97)),
            float(input_data.get('bmi', 24)),
            float(input_data.get('steps', 3000)),
        ]])
        sample = scaler.transform(feat_vec)

    # TreeExplainer 适用于 RF/GBDT
    explainer = shap.TreeExplainer(classifier)
    shap_values = explainer.shap_values(sample)

    # 二分类：shap_values 是 list[neg, pos]
    if isinstance(shap_values, list):
        values = shap_values[1][0]  # 正类的贡献
        base_value = float(explainer.expected_value[1])
    else:
        values = shap_values[0]
        base_value = float(explainer.expected_value)

    prediction = float(classifier.predict_proba(sample)[0][1])

    contributions = {feature_names[i]: round(float(values[i]), 4)
                     for i in range(len(feature_names))}

    # 排序：贡献绝对值降序
    contributions_sorted = dict(sorted(contributions.items(),
                                       key=lambda x: abs(x[1]),
                                       reverse=True))

    result = {
        'model_type': model_type,
        'base_value': round(base_value, 4),
        'shap_values': contributions_sorted,
        'prediction': round(prediction, 4),
        'input_features': dict(zip(feature_names, sample[0].tolist())),
    }

    # 保存 force_plot
    if save_plot:
        try:
            plot_path = os.path.join(MODEL_DIR, f'shap_force_{model_type}.png')
            plt.figure(figsize=(12, 3))
            shap.force_plot(base_value, values, sample[0],
                            feature_names=feature_names,
                            matplotlib=True, show=False)
            plt.tight_layout()
            plt.savefig(plot_path, dpi=120, bbox_inches='tight')
            plt.close()
            result['plot_path'] = plot_path
        except Exception as e:
            result['plot_error'] = str(e)

    return result


def global_feature_importance(model_type: str = 'bp',
                                save_plot: bool = True) -> dict:
    """
    全局特征重要性 + SHAP summary plot
    """
    try:
        import shap
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        return {'error': 'shap 未安装'}

    if not os.path.exists(BP_MODEL_PATH):
        train_risk_models()

    model_path = BP_MODEL_PATH if model_type == 'bp' else DM_MODEL_PATH
    pipeline = joblib.load(model_path)
    classifier = pipeline.named_steps['clf']
    scaler = pipeline.named_steps['scaler']

    df = prepare_training_data()
    X = df[FEATURE_COLS].values
    X_scaled = scaler.transform(X)
    feature_names = ['年龄', '收缩压', '舒张压', '血糖', '心率', '血氧', 'BMI', '步数']

    explainer = shap.TreeExplainer(classifier)
    shap_values = explainer.shap_values(X_scaled[:200])  # 用前200条避免太慢

    if save_plot:
        try:
            plt.figure(figsize=(10, 6))
            if isinstance(shap_values, list):
                shap.summary_plot(shap_values[1], X_scaled[:200],
                                  feature_names=feature_names, show=False)
            else:
                shap.summary_plot(shap_values, X_scaled[:200],
                                  feature_names=feature_names, show=False)
            plot_path = os.path.join(MODEL_DIR, f'shap_summary_{model_type}.png')
            plt.tight_layout()
            plt.savefig(plot_path, dpi=120, bbox_inches='tight')
            plt.close()
            return {'plot_path': plot_path}
        except Exception as e:
            return {'error': str(e)}
    return {'shap_values_available': True}


# ─────────────────────────────────────────────────────────────────
# 训练入口
# ─────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    print('=' * 55)
    print('  🤖 智慧医养平台 - 机器学习模型训练')
    print('=' * 55)
    train_risk_models()
    print()
    train_cluster_model()
    print()
    # 测试预测接口
    test_input = {
        'age': 72, 'systolic_bp': 158, 'diastolic_bp': 95,
        'blood_sugar': 8.2, 'heart_rate': 88, 'spo2': 96,
        'bmi': 27.5, 'steps': 1500
    }
    result = predict_risk(test_input)
    print('\n🔮 预测示例结果:')
    print(f'  高血压风险: {result["bp_risk_prob"]}%')
    print(f'  糖尿病风险: {result["dm_risk_prob"]}%')
    print(f'  综合风险评分: {result["overall_score"]}')
    print(f'  风险等级: {result["risk_level"]}')
    print('  干预建议:')
    for rec in result['recommendations']:
        print(f'    {rec}')

    # SHAP 可解释性
    print('\n' + '=' * 55)
    print('  SHAP 可解释性分析')
    print('=' * 55)
    shap_result = explain_with_shap(test_input, model_type='bp')
    if 'shap_values' in shap_result:
        print(f'  预测概率: {shap_result["prediction"]:.4f}')
        print('  特征贡献 (Top 5):')
        for i, (feat, val) in enumerate(list(shap_result['shap_values'].items())[:5]):
            sign = '+' if val > 0 else '-'
            print(f'    {i+1}. {feat}: {sign}{abs(val):.4f}')
