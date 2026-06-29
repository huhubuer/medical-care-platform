"""
python_analysis.py — 纯 Python 数据分析引擎
替代 Spark 模拟页面，用 pandas / numpy / sklearn 做真实计算。

四大分析模块：
  ① 健康指标月度趋势（pandas）
  ② KMeans 风险聚类（sklearn）
  ③ 血压回归预测 — 三种模型对比（sklearn）
  ④ 综合统计摘要
"""

import json
from collections import defaultdict
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler


# ────────────────────────────────────────────────────
# ① 健康指标月度趋势
# ────────────────────────────────────────────────────
def _monthly_trend(records_df: pd.DataFrame, months: list) -> tuple:
    """按月统计 收缩压 / 血糖 / 血氧 均值"""
    if records_df.empty:
        return {'months': months, 'bp': [], 'sugar': [], 'spo2': []}

    recs = records_df.copy()
    recs['month'] = recs['record_date'].dt.strftime('%Y-%m')

    monthly = recs.groupby('month').agg(
        bp_mean=('systolic_bp', 'mean'),
        sugar_mean=('blood_sugar', 'mean'),
        spo2_mean=('spo2', 'mean'),
    ).reindex(months).round(1)

    return {
        'months': months,
        'bp': [float(x) if pd.notna(x) else None for x in monthly['bp_mean']],
        'sugar': [float(x) if pd.notna(x) else None for x in monthly['sugar_mean']],
        'spo2': [float(x) if pd.notna(x) else None for x in monthly['spo2_mean']],
    }


# ────────────────────────────────────────────────────
# ② KMeans 风险聚类
# ────────────────────────────────────────────────────
def _kmeans_clustering(records_df: pd.DataFrame, elderly_df: pd.DataFrame):
    """
    基于每位老人的最新健康记录做聚类。
    特征：年龄、收缩压、血糖、血氧、BMI（缺失值用均值填充）
    K=3（低风险 / 中风险 / 高风险）
    """
    if records_df.empty or elderly_df.empty:
        return {
            'labels': [], 'centers': [], 'elderly_names': [], 'scatter': [],
            'summary': []
        }

    # 每位老人取最新一条记录
    latest = records_df.sort_values('record_date').groupby('elderly_id').last().reset_index()
    merged = latest.merge(elderly_df[['id', 'name', 'age']],
                          left_on='elderly_id', right_on='id', how='left')

    features = ['age', 'systolic_bp', 'blood_sugar', 'spo2', 'bmi']
    df_feat = merged[features].copy()

    # 缺失值用列均值填充
    for col in features:
        if df_feat[col].isna().any():
            df_feat[col] = df_feat[col].fillna(df_feat[col].mean())

    if df_feat.isna().all().all() or len(df_feat) < 3:
        return {
            'labels': [], 'centers': [], 'elderly_names': [], 'scatter': [],
            'summary': []
        }

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(df_feat)

    k = min(3, len(df_feat))
    km = KMeans(n_clusters=k, random_state=42, n_init='auto')
    km.fit(X_scaled)

    centers_orig = scaler.inverse_transform(km.cluster_centers_)

    # 按收缩压均值给簇排序（类0=最低风险，类推）
    order = np.argsort(centers_orig[:, 1])  # systolic_bp 是第1列
    label_map = {old: new for new, old in enumerate(order)}
    mapped = np.array([label_map[l] for l in km.labels_])

    risk_names = ['低风险', '中风险', '高风险'][:k]
    summary = []
    for i in range(k):
        mask = mapped == i
        summary.append({
            'name': risk_names[i],
            'count': int(mask.sum()),
            'bp_avg': round(float(merged.loc[mask, 'systolic_bp'].mean()), 1),
            'sugar_avg': round(float(merged.loc[mask, 'blood_sugar'].mean()), 1),
            'spo2_avg': round(float(merged.loc[mask, 'spo2'].mean()), 1),
            'age_avg': round(float(merged.loc[mask, 'age'].mean()), 1),
        })

    # 散点数据（收缩压 vs 血糖，颜色=簇）
    scatter = []
    for _, row in merged.iterrows():
        scatter.append({
            'x': float(row['systolic_bp']) if pd.notna(row['systolic_bp']) else 0,
            'y': float(row['blood_sugar']) if pd.notna(row['blood_sugar']) else 0,
            'cluster': int(mapped[_ % len(mapped)]),
            'name': str(row['name']) if pd.notna(row['name']) else f'老人{row["elderly_id"]}',
        })

    return {
        'labels': risk_names,
        'centers': [[round(float(c), 1) for c in center] for center in centers_orig[order]],
        'elderly_names': merged['name'].fillna('未知').tolist(),
        'scatter': scatter,
        'summary': summary,
    }


# ────────────────────────────────────────────────────
# ③ 血压回归预测（三种模型对比）
# ────────────────────────────────────────────────────
def _regression_models(records_df: pd.DataFrame):
    """
    用 年龄、BMI、心率、血糖、血氧 预测收缩压。
    对比 线性回归 / 随机森林 / 梯度提升树。
    """
    if records_df.empty:
        return {
            'models': [], 'features_used': [],
            'note': '数据不足，无法构建回归模型'
        }

    df = records_df.copy()
    feature_cols = ['age', 'bmi', 'heart_rate', 'blood_sugar', 'spo2']
    # 只取记录日期在同一天的分析单元（不再 join elderly 的 age）
    # 简单起见，用 elderly_id 的 record 聚合
    # 实际上 HealthRecord 没有 age，那就用 bmi, heart_rate, blood_sugar, spo2
    feat_cols = ['bmi', 'heart_rate', 'blood_sugar', 'spo2']

    df_feat = df[feat_cols + ['systolic_bp']].dropna()
    if len(df_feat) < 30:
        return {
            'models': [],
            'features_used': feat_cols,
            'note': f'有效样本仅 {len(df_feat)} 条，需 ≥30 条才能建模'
        }

    X = df_feat[feat_cols].values
    y = df_feat['systolic_bp'].values

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=42)

    models = [
        ('线性回归', LinearRegression()),
        ('随机森林', RandomForestRegressor(n_estimators=100, random_state=42)),
        ('梯度提升树', GradientBoostingRegressor(n_estimators=100, random_state=42)),
    ]

    results = []
    for name, model in models:
        model.fit(X_train, y_train)
        y_pred = model.predict(X_test)
        rmse = round(float(np.sqrt(mean_squared_error(y_test, y_pred))), 2)
        r2 = round(float(r2_score(y_test, y_pred)), 4)
        star = '⭐⭐⭐' if r2 > 0.8 else ('⭐⭐' if r2 > 0.5 else '⭐')
        results.append({'name': name, 'rmse': rmse, 'r2': r2, 'rating': star})

    # 特征重要性（随机森林）
    importances = None
    rf_model = models[1][1]
    if hasattr(rf_model, 'feature_importances_'):
        imps = rf_model.feature_importances_
        importances = [{'feature': feat_cols[i], 'value': round(float(imps[i]), 3)}
                       for i in np.argsort(imps)[::-1]]

    return {
        'models': results,
        'features_used': feat_cols,
        'importances': importances,
        'sample_size': len(df_feat),
        'note': f'训练集 {len(X_train)} 条 / 测试集 {len(X_test)} 条'
    }


# ────────────────────────────────────────────────────
# ④ 综合统计
# ────────────────────────────────────────────────────
def _summary_stats(records_df: pd.DataFrame, warnings_df: pd.DataFrame,
                   elderly_df: pd.DataFrame):
    """汇总页级数据"""
    recs = records_df.copy()
    recs['month'] = recs['record_date'].dt.strftime('%Y-%m')

    # 各指标异常率
    total = len(recs)
    stats = {'total_records': total, 'total_elderly': len(elderly_df),
             'total_warnings': len(warnings_df)}

    if total > 0:
        stats['bp_high_rate'] = round((recs['systolic_bp'] > 140).sum() / total * 100, 1)
        stats['sugar_high_rate'] = round((recs['blood_sugar'] > 7.0).sum() / total * 100, 1)
        stats['spo2_low_rate'] = round((recs['spo2'] < 95).sum() / total * 100, 1)
    else:
        stats['bp_high_rate'] = stats['sugar_high_rate'] = stats['spo2_low_rate'] = 0

    # 本月 vs 上月记录数变化
    months_sorted = sorted(recs['month'].dropna().unique())
    if len(months_sorted) >= 2:
        this_month = months_sorted[-1]
        last_month = months_sorted[-2]
        this_cnt = (recs['month'] == this_month).sum()
        last_cnt = (recs['month'] == last_month).sum()
        if last_cnt > 0:
            change = round((this_cnt - last_cnt) / last_cnt * 100, 1)
        else:
            change = 0
        stats['monthly_change'] = change
        stats['current_month'] = this_month
    else:
        stats['monthly_change'] = 0
        stats['current_month'] = months_sorted[0] if len(months_sorted) > 0 else ''

    return stats


# ────────────────────────────────────────────────────
# 主入口
# ────────────────────────────────────────────────────
def run_analysis(elderly_df, records_df, warnings_df):
    """
    接收三个 DataFrame，返回完整分析结果 dict。

    参数（均为 pandas DataFrame）：
      elderly_df   — Elderly 全表（至少含 id, name, age 列）
      records_df   — HealthRecord 全表
      warnings_df  — HealthWarning 全表

    返回：
      { trend, cluster, regression, summary, error }
    """
    result = {'error': None}

    try:
        # 近6个月月份
        today = datetime.now()
        months = []
        for i in range(5, -1, -1):
            y, m = today.year, today.month - i
            while m <= 0:
                m += 12
                y -= 1
            months.append(f'{y}-{m:02d}')

        if records_df.empty:
            result['error'] = '数据库尚无健康记录，请先运行 init_db.py 生成数据'
            return result

        # 统一类型转换
        if 'record_date' in records_df.columns:
            records_df['record_date'] = pd.to_datetime(records_df['record_date'],
                                                       errors='coerce')

        result['trend'] = _monthly_trend(records_df, months)
        result['cluster'] = _kmeans_clustering(records_df, elderly_df)
        result['regression'] = _regression_models(records_df)
        result['summary'] = _summary_stats(records_df, warnings_df, elderly_df)

    except Exception as e:
        import traceback
        traceback.print_exc()
        result['error'] = str(e)

    return result
