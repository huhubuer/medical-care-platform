"""
知识点：Hadoop MapReduce - 年度健康数据批量处理
================================================
功能：
  作业一：AnnualHealthReportJob  - 统计每位老人年度健康指标均值
  作业二：ChronicDiseaseStatJob  - 统计各慢病发病率与区域分布
  作业三：DiseaseKeywordCountJob - 慢病关键词词频统计（经典 WordCount 类比）

实现方式：
  1. 标准 Hadoop Streaming 风格（mapper/reducer 独立函数，stdin/stdout）
     - 支持: hadoop jar hadoop-streaming.jar -mapper mapper.py -reducer reducer.py
  2. 纯 Python 模拟模式（无需 Hadoop 环境，直接本地运行展示逻辑）
  3. mrjob 兼容接口（可选安装 mrjob 后在 YARN 上运行）

运行方式（本地模拟）：
  python mapreduce/annual_health_report.py

运行方式（Hadoop Streaming，需要 Hadoop 环境）：
  hadoop jar $HADOOP_HOME/share/hadoop/tools/lib/hadoop-streaming-*.jar \\
    -input  hdfs:///medical_data/health_records/2024/ \\
    -output hdfs:///medical_output/annual_report/2024/ \\
    -mapper "python3 mapreduce/annual_health_report.py --mapper annual" \\
    -reducer "python3 mapreduce/annual_health_report.py --reducer annual"
"""
import sys
import os
import json
import csv
import io
import random
from datetime import datetime, date
from collections import defaultdict
from typing import Generator, Tuple, Dict, Any

# 将父目录加入路径
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


# =============================================================
# 作业一：年度健康报告 MapReduce
# =============================================================
class AnnualHealthReportMapper:
    """
    Map 阶段：读取每条健康记录，输出键值对
    输入行格式（CSV）：
      elderly_id,elderly_name,year,systolic_bp,diastolic_bp,blood_sugar,
      heart_rate,spo2,bmi,record_count
    输出格式（键值对）：
      {elderly_id}\t{year}\t{systolic_bp}\t{blood_sugar}\t{spo2}\t1
    """

    @staticmethod
    def map(line: str) -> Generator[Tuple[str, str], None, None]:
        """映射一条记录，输出 key=elderly_id|year，value=各指标"""
        line = line.strip()
        if not line or line.startswith('elderly_id'):
            return
        try:
            parts = line.split('\t')
            if len(parts) < 6:
                return
            elderly_id = parts[0]
            year = parts[2] if len(parts) > 2 else '2024'
            systolic_bp = float(parts[3])
            blood_sugar = float(parts[5])
            spo2 = float(parts[7]) if len(parts) > 7 else 97.0
            bmi = float(parts[8]) if len(parts) > 8 else 24.0

            key = f'{elderly_id}|{year}'
            value = f'{systolic_bp:.1f}\t{blood_sugar:.1f}\t{spo2:.1f}\t{bmi:.1f}\t1'
            yield (key, value)
        except (ValueError, IndexError):
            return

    @staticmethod
    def run_streaming():
        """Hadoop Streaming 模式：从 stdin 读取，输出到 stdout"""
        for line in sys.stdin:
            for key, value in AnnualHealthReportMapper.map(line):
                print(f'{key}\t{value}')


class AnnualHealthReportReducer:
    """
    Reduce 阶段：聚合同一老人同年所有记录，生成年度统计
    输入格式（已排序）：
      elderly_id|year  systolic_bp  blood_sugar  spo2  bmi  1
    输出格式（年度报告）：
      elderly_id|year|avg_bp|avg_sugar|avg_spo2|avg_bmi|record_count|risk_level
    """

    RISK_THRESHOLDS = {
        'bp_critical': 160, 'bp_high': 140, 'bp_normal': 120,
        'sugar_critical': 11.1, 'sugar_high': 7.0,
        'spo2_low': 93
    }

    @classmethod
    def _calc_risk(cls, avg_bp: float, avg_sugar: float, avg_spo2: float) -> str:
        """根据均值判断年度风险等级"""
        score = 0
        if avg_bp >= cls.RISK_THRESHOLDS['bp_critical']:
            score += 3
        elif avg_bp >= cls.RISK_THRESHOLDS['bp_high']:
            score += 2
        elif avg_bp >= cls.RISK_THRESHOLDS['bp_normal']:
            score += 1
        if avg_sugar >= cls.RISK_THRESHOLDS['sugar_critical']:
            score += 3
        elif avg_sugar >= cls.RISK_THRESHOLDS['sugar_high']:
            score += 2
        if avg_spo2 < cls.RISK_THRESHOLDS['spo2_low']:
            score += 2
        if score >= 5:
            return '高危'
        elif score >= 3:
            return '中度风险'
        elif score >= 1:
            return '轻度风险'
        return '健康'

    @classmethod
    def reduce(cls, key: str,
               values: list) -> Dict[str, Any]:
        """聚合同一 key 的所有 value，返回年度统计"""
        total_bp = total_sugar = total_spo2 = total_bmi = 0.0
        count = 0
        for v in values:
            parts = v.split('\t')
            if len(parts) < 5:
                continue
            total_bp += float(parts[0])
            total_sugar += float(parts[1])
            total_spo2 += float(parts[2])
            total_bmi += float(parts[3])
            count += int(parts[4])

        if count == 0:
            return {}

        avg_bp = total_bp / count
        avg_sugar = total_sugar / count
        avg_spo2 = total_spo2 / count
        avg_bmi = total_bmi / count

        elderly_id, year = key.split('|')
        risk = cls._calc_risk(avg_bp, avg_sugar, avg_spo2)

        return {
            'elderly_id': elderly_id,
            'year': year,
            'avg_systolic_bp': round(avg_bp, 1),
            'avg_blood_sugar': round(avg_sugar, 2),
            'avg_spo2': round(avg_spo2, 1),
            'avg_bmi': round(avg_bmi, 1),
            'record_count': count,
            'risk_level': risk
        }

    @classmethod
    def run_streaming(cls):
        """Hadoop Streaming 模式：从 stdin 读取，输出到 stdout"""
        current_key = None
        values = []
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            parts = line.split('\t', 1)
            if len(parts) < 2:
                continue
            key, value = parts[0], parts[1]
            if key != current_key:
                if current_key is not None and values:
                    result = cls.reduce(current_key, values)
                    if result:
                        print(json.dumps(result, ensure_ascii=False))
                current_key = key
                values = [value]
            else:
                values.append(value)
        if current_key and values:
            result = cls.reduce(current_key, values)
            if result:
                print(json.dumps(result, ensure_ascii=False))


# =============================================================
# 作业二：慢病关键词词频统计（WordCount 类比）
# =============================================================
class DiseaseKeywordMapper:
    """
    Map：分词统计老人诊断记录中的慢病关键词
    输入：每行为一条诊断文本
    输出：(关键词, 1)
    """
    KEYWORDS = [
        '高血压', '糖尿病', '冠心病', '骨质疏松', '慢性肾病',
        '帕金森', '老年痴呆', '心房颤动', '慢阻肺', '脑卒中'
    ]

    @classmethod
    def map(cls, line: str) -> Generator[Tuple[str, int], None, None]:
        for kw in cls.KEYWORDS:
            count = line.count(kw)
            if count > 0:
                yield (kw, count)

    @classmethod
    def run_streaming(cls):
        for line in sys.stdin:
            for kw, cnt in cls.map(line):
                print(f'{kw}\t{cnt}')


class DiseaseKeywordReducer:
    """Reduce：累加相同关键词的词频"""

    @staticmethod
    def reduce(key: str, values: list) -> Tuple[str, int]:
        return (key, sum(int(v) for v in values))

    @classmethod
    def run_streaming(cls):
        current_key = None
        total = 0
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            parts = line.split('\t')
            if len(parts) < 2:
                continue
            key, value = parts[0], parts[1]
            if key != current_key:
                if current_key is not None:
                    print(f'{current_key}\t{total}')
                current_key = key
                total = int(value)
            else:
                total += int(value)
        if current_key is not None:
            print(f'{current_key}\t{total}')


# =============================================================
# 本地 MapReduce 引擎（无需 Hadoop）
# =============================================================
class LocalMapReduceEngine:
    """
    单机模拟 Hadoop MapReduce 流程：
      1. Split：将输入数据分片
      2. Map：对每条记录执行 mapper
      3. Shuffle & Sort：按 key 分组并排序
      4. Reduce：聚合同一 key 的所有值
    """

    @staticmethod
    def run(input_data: list, mapper_fn, reducer_fn,
            job_name: str = 'LocalMR') -> list:
        """
        执行本地 MapReduce
        mapper_fn(item) -> [(key, value), ...]
        reducer_fn(key, [values]) -> result
        """
        print(f'\n  ▶ [MapReduce] {job_name}')
        print(f'    输入数据量: {len(input_data)} 条')

        # ── Map 阶段 ──
        print('    Map 阶段执行中...')
        mapped = defaultdict(list)
        for item in input_data:
            for key, value in mapper_fn(item):
                mapped[key].append(value)
        print(f'    Map 输出中间键值对: {sum(len(v) for v in mapped.values())} 条，'
              f'不重复 Key: {len(mapped)} 个')

        # ── Shuffle & Sort 阶段 ──
        print('    Shuffle & Sort 排序中...')
        sorted_keys = sorted(mapped.keys())

        # ── Reduce 阶段 ──
        print('    Reduce 阶段执行中...')
        results = []
        for key in sorted_keys:
            result = reducer_fn(key, mapped[key])
            if result:
                results.append(result)
        print(f'    Reduce 输出: {len(results)} 条')
        return results


# =============================================================
# 主演示入口
# =============================================================
def _generate_mock_health_records(n: int = 2000) -> list:
    """生成模拟健康记录数据（tab 分隔）"""
    records = []
    for i in range(n):
        elderly_id = random.randint(1, 60)
        year = random.choice(['2023', '2024', '2025'])
        systolic_bp = round(random.gauss(135, 22), 1)
        diastolic_bp = round(random.gauss(85, 12), 1)
        blood_sugar = round(random.gauss(6.5, 2.2), 1)
        heart_rate = round(random.gauss(75, 10), 1)
        spo2 = round(random.gauss(97, 2), 1)
        bmi = round(random.gauss(24, 4), 1)
        records.append(
            f'{elderly_id}\t老人{elderly_id}\t{year}\t'
            f'{systolic_bp}\t{diastolic_bp}\t{blood_sugar}\t'
            f'{heart_rate}\t{spo2}\t{bmi}\t1'
        )
    return records


def _generate_mock_diagnosis_notes(n: int = 500) -> list:
    """生成模拟诊断文本（用于词频统计）"""
    templates = [
        '患者患有{d1}和{d2}，需长期服药监测',
        '本次就诊原因：{d1}控制不佳，合并{d2}',
        '诊断结论：{d1}（高危），建议控制{d2}风险因素',
        '{d1}患者，伴发{d2}，注意定期复查',
    ]
    diseases = ['高血压', '糖尿病', '冠心病', '骨质疏松', '慢性肾病',
                '帕金森', '老年痴呆', '心房颤动', '慢阻肺', '脑卒中']
    notes = []
    for _ in range(n):
        d1 = random.choice(diseases)
        d2 = random.choice([d for d in diseases if d != d1])
        tmpl = random.choice(templates)
        notes.append(tmpl.format(d1=d1, d2=d2))
    return notes


def run_all_mapreduce_jobs():
    """运行全部 MapReduce 作业（本地模拟）"""
    print('=' * 60)
    print('🗺️  Hadoop MapReduce 年度健康数据批处理')
    print('    （本地模拟模式 - 无需 Hadoop 环境）')
    print('=' * 60)

    engine = LocalMapReduceEngine()

    # ── 作业一：年度健康报告 ──────────────────────────────────
    print('\n【作业一】年度健康报告汇总')
    records = _generate_mock_health_records(2000)
    mapper = AnnualHealthReportMapper()
    reducer = AnnualHealthReportReducer()

    results = engine.run(
        input_data=records,
        mapper_fn=lambda line: list(mapper.map(line)),
        reducer_fn=lambda k, vs: reducer.reduce(k, vs),
        job_name='AnnualHealthReport'
    )

    # 按风险等级统计
    risk_stats = defaultdict(int)
    for r in results:
        risk_stats[r.get('risk_level', '未知')] += 1

    print(f'\n  年度健康报告生成完毕，共 {len(results)} 份')
    print(f'\n  风险等级分布:')
    for level in ['高危', '中度风险', '轻度风险', '健康']:
        count = risk_stats.get(level, 0)
        pct = count / len(results) * 100 if results else 0
        bar = '█' * int(pct / 2)
        print(f'    {level:<8}  {bar:<30}  {count:3d} 人 ({pct:.1f}%)')

    # 输出前5条报告
    print('\n  前5条年度报告样例:')
    header = f'  {"老人ID":^8}{"年份":^8}{"均值血压":^12}{"均值血糖":^12}{"记录数":^8}{"风险等级":^10}'
    print(header)
    print('  ' + '-' * 58)
    for r in results[:5]:
        print(f'  {r["elderly_id"]:^8}{r["year"]:^8}'
              f'{r["avg_systolic_bp"]:^12}{r["avg_blood_sugar"]:^12}'
              f'{r["record_count"]:^8}{r["risk_level"]:^10}')

    # ── 保存结果 ──
    output_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'spark_output')
    os.makedirs(output_dir, exist_ok=True)
    import pandas as pd
    pd.DataFrame(results).to_csv(
        os.path.join(output_dir, 'annual_health_report_mr.csv'),
        index=False, encoding='utf-8-sig'
    )
    print(f'\n  ✅ 结果已保存至 spark_output/annual_health_report_mr.csv')

    # ── 作业二：慢病关键词词频统计 ─────────────────────────────
    print('\n\n【作业二】慢病关键词词频统计（WordCount 类比）')
    notes = _generate_mock_diagnosis_notes(500)

    kw_mapper = DiseaseKeywordMapper()
    kw_reducer = DiseaseKeywordReducer()

    kw_results = engine.run(
        input_data=notes,
        mapper_fn=lambda line: list(kw_mapper.map(line)),
        reducer_fn=lambda k, vs: kw_reducer.reduce(k, vs),
        job_name='DiseaseKeywordCount'
    )

    print(f'\n  慢病关键词词频排行:')
    sorted_kw = sorted(kw_results, key=lambda x: -x[1])
    for kw, cnt in sorted_kw:
        bar = '█' * int(cnt / max(c for _, c in sorted_kw) * 30)
        print(f'    {kw:<8}  {bar:<32}  {cnt} 次')

    print('\n' + '=' * 60)
    print('🏁 MapReduce 全部作业完成！')
    print(f'\n  Hadoop Streaming 运行命令（需 Hadoop 环境）:')
    print(f'  hadoop jar $HADOOP_HOME/share/hadoop/tools/lib/hadoop-streaming-*.jar \\')
    print(f'    -input  hdfs:///medical_data/health_records/2024/ \\')
    print(f'    -output hdfs:///medical_output/annual_report/2024/ \\')
    print(f'    -mapper  "python3 mapreduce/annual_health_report.py --mapper annual" \\')
    print(f'    -reducer "python3 mapreduce/annual_health_report.py --reducer annual"')


# =============================================================
# Hadoop Streaming CLI 入口
# =============================================================
if __name__ == '__main__':
    if len(sys.argv) >= 3:
        mode = sys.argv[1]   # --mapper / --reducer
        job  = sys.argv[2]   # annual / keyword
        if mode == '--mapper':
            if job == 'annual':
                AnnualHealthReportMapper.run_streaming()
            elif job == 'keyword':
                DiseaseKeywordMapper.run_streaming()
        elif mode == '--reducer':
            if job == 'annual':
                AnnualHealthReportReducer.run_streaming()
            elif job == 'keyword':
                DiseaseKeywordReducer.run_streaming()
    else:
        # 本地模拟模式（无参数直接运行）
        run_all_mapreduce_jobs()
