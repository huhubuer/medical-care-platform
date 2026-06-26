"""
知识点4：Pandas数据处理 & 知识点6：Python数据挖掘
===================================================
功能：
  1. 健康数据清洗（缺失值/异常值处理）
  2. 统计分析（描述性统计、相关性分析）
  3. 慢病趋势分析
  4. 生成月度/年度健康报告数据
  5. 导出Excel报告
"""
import sys
import os
import json
import warnings
from datetime import datetime, timedelta
from typing import Optional, Tuple

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')    # 非GUI后端，避免线程问题
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm

# 尝试设置中文字体
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False
warnings.filterwarnings('ignore')

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


# ─────────────────────────────────────────────────────────────────
# 1. 数据加载与清洗
# ─────────────────────────────────────────────────────────────────
class HealthDataCleaner:
    """
    健康数据清洗器
    处理 IoT 设备、人工录入、医院同步等多来源数据的质量问题
    """

    # 各指标的合理范围（超出视为异常值）
    VALID_RANGES = {
        'systolic_bp':  (70, 220),
        'diastolic_bp': (40, 130),
        'heart_rate':   (30, 200),
        'blood_sugar':  (2.0, 30.0),
        'body_temp':    (35.0, 42.0),
        'spo2':         (70.0, 100.0),
        'bmi':          (10.0, 60.0),
        'weight':       (30.0, 200.0),
    }

    def load_from_db(self) -> pd.DataFrame:
        """从数据库加载健康记录到 DataFrame"""
        from app_factory import create_app
        from models.models import HealthRecord, Elderly
        app = create_app('development')
        with app.app_context():
            records = (
                HealthRecord.query
                .join(Elderly, Elderly.id == HealthRecord.elderly_id)
                .with_entities(
                    HealthRecord.id,
                    HealthRecord.elderly_id,
                    Elderly.name.label('elderly_name'),
                    Elderly.age,
                    Elderly.gender,
                    HealthRecord.record_date,
                    HealthRecord.systolic_bp,
                    HealthRecord.diastolic_bp,
                    HealthRecord.heart_rate,
                    HealthRecord.blood_sugar,
                    HealthRecord.body_temp,
                    HealthRecord.spo2,
                    HealthRecord.weight,
                    HealthRecord.bmi,
                    HealthRecord.steps,
                    HealthRecord.source,
                ).all()
            )
            df = pd.DataFrame(records)
            df.columns = ['id', 'elderly_id', 'name', 'age', 'gender',
                          'record_date', 'systolic_bp', 'diastolic_bp',
                          'heart_rate', 'blood_sugar', 'body_temp', 'spo2',
                          'weight', 'bmi', 'steps', 'source']
        return df

    def load_from_csv(self, filepath: str) -> pd.DataFrame:
        """从CSV文件加载（批量导入场景）"""
        df = pd.read_csv(filepath, parse_dates=['record_date'], encoding='utf-8-sig')
        print(f'✅ 加载数据: {len(df)} 行, {len(df.columns)} 列')
        return df

    def check_quality(self, df: pd.DataFrame) -> dict:
        """数据质量检查报告"""
        report = {
            'total_rows': len(df),
            'missing_stats': {},
            'outlier_stats': {},
        }
        numeric_cols = ['systolic_bp', 'diastolic_bp', 'heart_rate',
                        'blood_sugar', 'body_temp', 'spo2']
        # 缺失值统计
        for col in numeric_cols:
            if col in df.columns:
                miss_cnt = df[col].isna().sum()
                report['missing_stats'][col] = {
                    'count': int(miss_cnt),
                    'percent': round(miss_cnt / len(df) * 100, 2)
                }
        # 异常值统计（超出合理范围）
        for col, (lo, hi) in self.VALID_RANGES.items():
            if col in df.columns:
                mask = (df[col] < lo) | (df[col] > hi)
                cnt = mask.sum()
                if cnt > 0:
                    report['outlier_stats'][col] = {
                        'count': int(cnt),
                        'range': f'[{lo}, {hi}]'
                    }
        return report

    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        执行数据清洗：
        ① 删除重复行
        ② 异常值替换为 NaN
        ③ 缺失值填充（用该老人同期均值填充）
        ④ 类型转换
        """
        original_len = len(df)
        df = df.copy()

        # ① 去重
        df.drop_duplicates(inplace=True)

        # ② 异常值 → NaN
        for col, (lo, hi) in self.VALID_RANGES.items():
            if col in df.columns:
                df.loc[(df[col] < lo) | (df[col] > hi), col] = np.nan

        # ③ 按老人分组，用前向填充+均值填充处理缺失
        numeric_cols = list(self.VALID_RANGES.keys())
        available_cols = [c for c in numeric_cols if c in df.columns]
        df = df.sort_values(['elderly_id', 'record_date'])
        df[available_cols] = (
            df.groupby('elderly_id')[available_cols]
            .transform(lambda x: x.fillna(method='ffill').fillna(x.mean()))
        )

        # ④ 类型修正
        if 'record_date' in df.columns:
            df['record_date'] = pd.to_datetime(df['record_date'])
        if 'steps' in df.columns:
            df['steps'] = df['steps'].fillna(0).astype(int)

        clean_len = len(df)
        print(f'🧹 清洗完成：原始 {original_len} 行 → 清洗后 {clean_len} 行')
        return df


# ─────────────────────────────────────────────────────────────────
# 2. 统计分析器
# ─────────────────────────────────────────────────────────────────
class HealthAnalyzer:
    """
    知识点4：Pandas数据处理
    - 描述性统计
    - 时间序列分析
    - 分组统计
    - 相关性分析
    """

    def describe_stats(self, df: pd.DataFrame) -> pd.DataFrame:
        """描述性统计（均值、标准差、四分位数等）"""
        cols = ['systolic_bp', 'diastolic_bp', 'heart_rate',
                'blood_sugar', 'body_temp', 'spo2', 'bmi']
        available = [c for c in cols if c in df.columns]
        desc = df[available].describe().round(2)
        return desc

    def trend_analysis(self, df: pd.DataFrame,
                       target_col: str = 'systolic_bp',
                       freq: str = 'W') -> pd.DataFrame:
        """
        时间序列聚合分析
        freq: 'D'=日, 'W'=周, 'M'=月
        """
        df = df.copy()
        df['record_date'] = pd.to_datetime(df['record_date'])
        df = df.set_index('record_date')
        trend = (df[target_col]
                 .resample(freq)
                 .agg(['mean', 'std', 'min', 'max'])
                 .round(2)
                 .reset_index())
        trend.columns = ['date', 'mean', 'std', 'min', 'max']
        trend['date'] = trend['date'].dt.strftime('%Y-%m-%d')
        return trend

    def age_group_analysis(self, df: pd.DataFrame) -> pd.DataFrame:
        """按年龄段分组健康指标分析"""
        df = df.copy()
        bins = [60, 65, 70, 75, 80, 85, 100]
        labels = ['60-64', '65-69', '70-74', '75-79', '80-84', '85+']
        df['age_group'] = pd.cut(df['age'], bins=bins, labels=labels, right=False)
        group = df.groupby('age_group', observed=True).agg(
            count=('elderly_id', 'nunique'),
            avg_sys=('systolic_bp', 'mean'),
            avg_sugar=('blood_sugar', 'mean'),
            avg_hr=('heart_rate', 'mean'),
        ).round(2).reset_index()
        return group

    def correlation_analysis(self, df: pd.DataFrame) -> pd.DataFrame:
        """相关性分析（发现健康指标间的相关关系）"""
        cols = ['age', 'systolic_bp', 'diastolic_bp', 'blood_sugar',
                'heart_rate', 'bmi', 'spo2']
        available = [c for c in cols if c in df.columns]
        corr = df[available].corr().round(3)
        return corr

    def gender_comparison(self, df: pd.DataFrame) -> pd.DataFrame:
        """男女健康指标对比"""
        cols = ['systolic_bp', 'diastolic_bp', 'blood_sugar', 'heart_rate', 'bmi']
        available = [c for c in cols if c in df.columns and 'gender' in df.columns]
        result = df.groupby('gender')[available].mean().round(2)
        return result

    def high_risk_screening(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        高危老人筛查
        条件：收缩压≥160 或 血糖≥11.1 或 血氧<90
        """
        latest = df.sort_values('record_date').groupby('elderly_id').last().reset_index()
        mask = (
            (latest['systolic_bp'] >= 160) |
            (latest['blood_sugar'] >= 11.1) |
            (latest['spo2'] < 90)
        )
        high_risk = latest[mask][['elderly_id', 'name', 'age', 'gender',
                                   'systolic_bp', 'blood_sugar', 'spo2']].copy()
        high_risk['risk_level'] = '高危'
        return high_risk.sort_values('systolic_bp', ascending=False)

    def monthly_report(self, df: pd.DataFrame, year: int = None,
                       month: int = None) -> dict:
        """
        月度健康报告生成
        返回当月各指标汇总统计
        """
        df = df.copy()
        df['record_date'] = pd.to_datetime(df['record_date'])
        now = datetime.now()
        y = year or now.year
        m = month or now.month
        monthly_df = df[(df['record_date'].dt.year == y) &
                        (df['record_date'].dt.month == m)]
        if monthly_df.empty:
            return {'error': f'{y}年{m}月无数据'}

        report = {
            'period': f'{y}年{m}月',
            'total_records': len(monthly_df),
            'active_elderly': monthly_df['elderly_id'].nunique(),
            'avg_systolic_bp': round(monthly_df['systolic_bp'].mean(), 1),
            'avg_blood_sugar': round(monthly_df['blood_sugar'].mean(), 1),
            'avg_spo2': round(monthly_df['spo2'].mean(), 1),
            'high_bp_cases': int((monthly_df['systolic_bp'] >= 140).sum()),
            'high_sugar_cases': int((monthly_df['blood_sugar'] >= 7.0).sum()),
            'low_spo2_cases': int((monthly_df['spo2'] < 95).sum()),
        }
        return report


# ─────────────────────────────────────────────────────────────────
# 3. 报告导出器
# ─────────────────────────────────────────────────────────────────
class ReportExporter:
    """导出Excel报告和可视化图表"""

    def export_excel(self, df: pd.DataFrame, filepath: str = 'health_report.xlsx'):
        """
        导出健康分析报告到Excel
        包含：原始数据、描述统计、年龄分组分析、高危名单
        """
        analyzer = HealthAnalyzer()
        with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
            # Sheet1: 清洗后的健康记录
            df.to_excel(writer, sheet_name='健康记录', index=False)
            # Sheet2: 描述性统计
            analyzer.describe_stats(df).to_excel(writer, sheet_name='描述统计')
            # Sheet3: 年龄组分析
            analyzer.age_group_analysis(df).to_excel(
                writer, sheet_name='年龄组分析', index=False)
            # Sheet4: 高危老人名单
            analyzer.high_risk_screening(df).to_excel(
                writer, sheet_name='高危名单', index=False)
        print(f'✅ Excel报告已保存：{filepath}')
        return filepath

    def plot_trend(self, df: pd.DataFrame, output_dir: str = 'static/charts') -> list:
        """
        生成健康趋势图（供后端使用，ECharts在前端生成）
        这里演示 Matplotlib 后端生成图片的方式
        """
        os.makedirs(output_dir, exist_ok=True)
        saved_files = []

        # ── 血压趋势图 ──────────────────────────────────────────
        analyzer = HealthAnalyzer()
        trend = analyzer.trend_analysis(df, 'systolic_bp', freq='W')

        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        fig.suptitle('健康指标趋势分析报告', fontsize=16, fontweight='bold', y=1.02)

        # 子图1: 血压周均值趋势
        ax1 = axes[0, 0]
        ax1.plot(trend['date'], trend['mean'], 'b-o', markersize=4, label='收缩压均值')
        ax1.axhline(y=140, color='r', linestyle='--', alpha=0.7, label='警戒线(140)')
        ax1.fill_between(range(len(trend)), trend['mean'] - trend['std'],
                         trend['mean'] + trend['std'], alpha=0.2)
        ax1.set_title('收缩压周均值趋势')
        ax1.set_xlabel('日期')
        ax1.set_ylabel('收缩压 (mmHg)')
        ax1.tick_params(axis='x', rotation=45)
        ax1.legend()
        ax1.grid(True, alpha=0.3)

        # 子图2: 年龄分组健康对比
        age_group = analyzer.age_group_analysis(df)
        ax2 = axes[0, 1]
        bars = ax2.bar(age_group['age_group'].astype(str), age_group['avg_sys'],
                       color=['#4CAF50', '#8BC34A', '#FFC107', '#FF9800', '#F44336', '#9C27B0'])
        ax2.set_title('各年龄组平均收缩压')
        ax2.set_xlabel('年龄段')
        ax2.set_ylabel('平均收缩压 (mmHg)')
        ax2.axhline(y=140, color='r', linestyle='--', alpha=0.7)
        for bar, val in zip(bars, age_group['avg_sys']):
            ax2.text(bar.get_x() + bar.get_width() / 2., bar.get_height() + 0.5,
                     f'{val:.1f}', ha='center', va='bottom', fontsize=9)

        # 子图3: 血糖分布直方图
        ax3 = axes[1, 0]
        ax3.hist(df['blood_sugar'].dropna(), bins=30,
                 color='#2196F3', alpha=0.7, edgecolor='white')
        ax3.axvline(x=7.0, color='orange', linestyle='--', label='警戒线(7.0)')
        ax3.axvline(x=11.1, color='red', linestyle='--', label='危险线(11.1)')
        ax3.set_title('血糖值分布')
        ax3.set_xlabel('血糖 (mmol/L)')
        ax3.set_ylabel('频次')
        ax3.legend()
        ax3.grid(True, alpha=0.3)

        # 子图4: 相关性热力图
        ax4 = axes[1, 1]
        corr_cols = ['age', 'systolic_bp', 'blood_sugar', 'heart_rate', 'bmi']
        avail = [c for c in corr_cols if c in df.columns]
        corr = df[avail].corr()
        im = ax4.imshow(corr, cmap='RdYlGn', vmin=-1, vmax=1)
        ax4.set_xticks(range(len(avail)))
        ax4.set_yticks(range(len(avail)))
        labels_cn = {'age': '年龄', 'systolic_bp': '收缩压',
                     'blood_sugar': '血糖', 'heart_rate': '心率', 'bmi': 'BMI'}
        ax4.set_xticklabels([labels_cn.get(c, c) for c in avail], rotation=45)
        ax4.set_yticklabels([labels_cn.get(c, c) for c in avail])
        plt.colorbar(im, ax=ax4)
        for ii in range(len(avail)):
            for jj in range(len(avail)):
                ax4.text(jj, ii, f'{corr.iloc[ii, jj]:.2f}',
                         ha='center', va='center', fontsize=8)
        ax4.set_title('健康指标相关性矩阵')

        plt.tight_layout()
        chart_path = os.path.join(output_dir, 'health_analysis.png')
        plt.savefig(chart_path, dpi=150, bbox_inches='tight')
        plt.close()
        saved_files.append(chart_path)
        print(f'📊 图表已保存: {chart_path}')
        return saved_files

    def export_pdf(self, elderly_data: dict, output_path: str = None) -> str:
        """
        导出个人健康报告 PDF
        参数:
            elderly_data: {
                'name': '张大爷', 'age': 72, 'gender': '男',
                'id': 1, 'chronic_diseases': '["高血压","糖尿病"]',
                'records': DataFrame  # 近期健康记录
                'risk_assessment': dict  # 可选，慢病风险评估结果
            }
        返回: 生成的 PDF 路径
        """
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import cm
            from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer,
                                              Table, TableStyle, PageBreak,
                                              Image as RLImage)
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
        except ImportError:
            raise ImportError('请先安装 reportlab: pip install reportlab')

        # 中文字体注册（尝试找系统中文字体）
        chinese_font = None
        for font_path in [
            'C:/Windows/Fonts/msyh.ttc',
            'C:/Windows/Fonts/simhei.ttf',
            '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
            '/System/Library/Fonts/PingFang.ttc',
        ]:
            if os.path.exists(font_path):
                try:
                    pdfmetrics.registerFont(TTFont('ChineseFont', font_path))
                    chinese_font = 'ChineseFont'
                    break
                except Exception:
                    continue
        if chinese_font is None:
            chinese_font = 'Helvetica'  # 兜底用英文字体

        if output_path is None:
            output_path = f'static/reports/{elderly_data["name"]}_健康报告.pdf'
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        doc = SimpleDocTemplate(
            output_path, pagesize=A4,
            topMargin=2 * cm, bottomMargin=2 * cm,
            leftMargin=2 * cm, rightMargin=2 * cm,
        )
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'CustomTitle', parent=styles['Title'],
            fontName=chinese_font, fontSize=22, textColor=colors.HexColor('#1976D2'),
            spaceAfter=20, alignment=1,
        )
        h2_style = ParagraphStyle(
            'CustomH2', parent=styles['Heading2'],
            fontName=chinese_font, fontSize=14, textColor=colors.HexColor('#1976D2'),
            spaceAfter=10, spaceBefore=15,
        )
        body_style = ParagraphStyle(
            'CustomBody', parent=styles['BodyText'],
            fontName=chinese_font, fontSize=10, leading=14,
        )

        story = []
        # 标题
        story.append(Paragraph(f'{elderly_data["name"]} 个人健康报告', title_style))
        story.append(Paragraph(
            f'生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M")}',
            body_style
        ))
        story.append(Spacer(1, 0.5 * cm))

        # 基本信息
        story.append(Paragraph('一、基本信息', h2_style))
        basic_info = [
            ['姓名', elderly_data['name'], '年龄', f"{elderly_data['age']} 岁"],
            ['性别', elderly_data['gender'], '档案 ID', str(elderly_data.get('id', '-'))],
            ['慢病', elderly_data.get('chronic_diseases', '无'),
             '生成方式', '智慧医养大数据平台'],
        ]
        t = Table(basic_info, colWidths=[3 * cm, 5 * cm, 3 * cm, 5 * cm])
        t.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), chinese_font),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#E3F2FD')),
            ('BACKGROUND', (2, 0), (2, -1), colors.HexColor('#E3F2FD')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ]))
        story.append(t)

        # 近期健康数据
        story.append(Paragraph('二、近期健康指标', h2_style))
        if 'records' in elderly_data and len(elderly_data['records']) > 0:
            records = elderly_data['records'].head(10)
            data = [['日期', '收缩压', '舒张压', '心率', '血糖', '血氧']]
            for _, r in records.iterrows():
                data.append([
                    str(r.get('record_date', ''))[:10],
                    f"{r.get('systolic_bp', '-'):.0f}" if pd.notna(r.get('systolic_bp')) else '-',
                    f"{r.get('diastolic_bp', '-'):.0f}" if pd.notna(r.get('diastolic_bp')) else '-',
                    f"{r.get('heart_rate', '-'):.0f}" if pd.notna(r.get('heart_rate')) else '-',
                    f"{r.get('blood_sugar', '-'):.1f}" if pd.notna(r.get('blood_sugar')) else '-',
                    f"{r.get('spo2', '-'):.0f}" if pd.notna(r.get('spo2')) else '-',
                ])
            t = Table(data, colWidths=[3 * cm, 2.5 * cm, 2.5 * cm, 2 * cm, 2 * cm, 2 * cm])
            t.setStyle(TableStyle([
                ('FONTNAME', (0, 0), (-1, -1), chinese_font),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('GRID', (0, 0), (-1, -1), 0.3, colors.grey),
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1976D2')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ]))
            story.append(t)
        else:
            story.append(Paragraph('暂无近期健康记录。', body_style))

        # 风险评估
        if 'risk_assessment' in elderly_data:
            story.append(Paragraph('三、慢病风险评估', h2_style))
            risk = elderly_data['risk_assessment']
            risk_text = f"""
            综合风险评分: <b>{risk.get('overall_score', 0)}</b><br/>
            风险等级: <b>{risk.get('risk_level', '未评估')}</b><br/>
            高血压风险概率: {risk.get('bp_risk_prob', 0)}%<br/>
            糖尿病风险概率: {risk.get('dm_risk_prob', 0)}%
            """
            story.append(Paragraph(risk_text, body_style))

            if 'recommendations' in risk:
                story.append(Paragraph('健康建议:', body_style))
                for rec in risk['recommendations']:
                    story.append(Paragraph(f'• {rec}', body_style))

        # 数据来源说明
        story.append(Spacer(1, 1 * cm))
        story.append(Paragraph(
            '本报告由智慧医养大数据公共服务平台自动生成，'
            '数据来源包括 IoT 设备、医院同步、人工录入等多渠道。',
            body_style
        ))
        story.append(Paragraph(
            '机器学习模型: RandomForest + GBDT + PyTorch MLP',
            body_style
        ))

        doc.build(story)
        print(f'✅ PDF 报告已生成: {output_path}')
        return output_path


# ─────────────────────────────────────────────────────────────────
# 演示入口
# ─────────────────────────────────────────────────────────────────
def demo_analysis():
    """演示数据分析流程（使用模拟数据）"""
    print('=' * 55)
    print('📊 智慧医养平台 - Pandas数据分析演示')
    print('=' * 55)

    # 生成模拟数据集
    np.random.seed(42)
    n = 500
    df = pd.DataFrame({
        'elderly_id': np.random.randint(1, 61, n),
        'name': [f'测试老人{i}' for i in np.random.randint(1, 61, n)],
        'age': np.random.randint(60, 95, n),
        'gender': np.random.choice(['男', '女'], n),
        'record_date': pd.date_range('2024-01-01', periods=n, freq='4H'),
        'systolic_bp': np.random.normal(135, 20, n).clip(80, 200),
        'diastolic_bp': np.random.normal(85, 12, n).clip(50, 120),
        'heart_rate': np.random.normal(75, 10, n).clip(40, 140),
        'blood_sugar': np.random.normal(6.5, 2.0, n).clip(2.5, 25.0),
        'body_temp': np.random.normal(36.5, 0.5, n).clip(35.5, 40.0),
        'spo2': np.random.normal(97, 2, n).clip(85, 100),
        'bmi': np.random.normal(24, 3, n).clip(15, 45),
        'steps': np.random.randint(500, 8000, n),
        'source': np.random.choice(['device', 'manual', 'hospital'], n),
    })
    # 注入少量异常值（测试清洗）
    df.loc[df.index[:10], 'systolic_bp'] = 999
    df.loc[df.index[10:15], 'blood_sugar'] = None

    # 数据质量检查
    cleaner = HealthDataCleaner()
    quality = cleaner.check_quality(df)
    print(f'\n📋 数据质量报告:')
    print(f'  总行数: {quality["total_rows"]}')
    print(f'  异常值字段: {list(quality["outlier_stats"].keys())}')
    print(f'  缺失值字段: {list(quality["missing_stats"].keys())}')

    # 清洗
    df_clean = cleaner.clean(df)

    # 分析
    analyzer = HealthAnalyzer()
    print('\n📈 描述性统计:')
    print(analyzer.describe_stats(df_clean).to_string())
    print('\n👥 年龄组分析:')
    print(analyzer.age_group_analysis(df_clean).to_string())
    print('\n🚨 高危老人筛查:')
    high_risk = analyzer.high_risk_screening(df_clean)
    print(f'  高危人数: {len(high_risk)}')
    print('\n📅 月度报告:')
    print(analyzer.monthly_report(df_clean, 2024, 1))

    # 导出报告
    exporter = ReportExporter()
    exporter.export_excel(df_clean, 'health_report_demo.xlsx')
    print('\n✅ 分析完成！')


if __name__ == '__main__':
    demo_analysis()
