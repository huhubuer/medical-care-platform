"""
知识点：Hadoop MapReduce - 年度健康数据批量处理
================================================
架构：Mapper/Reducer 部署在 Linux VM，通过 Hadoop Streaming 提交到 YARN


功能：
  作业一：AnnualHealthReportJob  - 统计每位老人年度健康指标均值
  作业二：DiseaseKeywordCountJob - 慢病关键词词频统计（WordCount 类比）

运行方式：

  # 方式一：直接运行（自动尝试 HDFS，不可用时降级本地模拟）
  python3 mapreduce/annual_health_report.py

  # 方式二：Hadoop Streaming 提交到 YARN（在 VM 终端执行）
  hadoop jar $HADOOP_HOME/share/hadoop/tools/lib/hadoop-streaming-*.jar \
    -input  hdfs://hadoop01:9000/user/medical_care/health_data/input/ \
    -output hdfs://hadoop01:9000/user/medical_care/reports/annual_output/ \
    -mapper "python3 /opt/medical-care-platform/mapreduce/annual_health_report.py --mapper annual" \
    -reducer "python3 /opt/medical-care-platform/mapreduce/annual_health_report.py --reducer annual"

VM 地址：192.168.31.100
HDFS NameNode：hdfs://hadoop01:9000
"""
import sys
import os
import json
import random
from datetime import datetime, date
from collections import defaultdict
from typing import Generator, Tuple, Dict, Any

# 将父目录加入路径
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# 尝试加载配置
try:
    from config import DevelopmentConfig
    cfg = DevelopmentConfig()
except Exception:
    class _FakeCfg:
        VM_HOST = '192.168.31.100'
        HDFS_WEB_URL = 'http://192.168.31.100:9870/webhdfs/v1'
        HDFS_DATA_PATH = '/user/medical_care/health_data'
        HDFS_REPORT_PATH = '/user/medical_care/reports'
        HADOOP_STREAMING_JAR = '/usr/local/hadoop/share/hadoop/tools/lib/hadoop-streaming-3.3.6.jar'
        MR_DEPLOY_PATH = '/opt/medical-care-platform/mapreduce'
    cfg = _FakeCfg()


# =============================================================
# 作业一：年度健康报告 MapReduce
# =============================================================
class AnnualHealthReportMapper:
    """Map 阶段：读取每条健康记录，输出键值对"""

    @staticmethod
    def map(line: str) -> Generator[Tuple[str, str], None, None]:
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
        for line in sys.stdin:
            for key, value in AnnualHealthReportMapper.map(line):
                print(f'{key}\t{value}')


class AnnualHealthReportReducer:
    """Reduce 阶段：聚合同一老人同年所有记录"""

    RISK_THRESHOLDS = {
        'bp_critical': 160, 'bp_high': 140, 'bp_normal': 120,
        'sugar_critical': 11.1, 'sugar_high': 7.0, 'spo2_low': 93
    }

    @classmethod
    def _calc_risk(cls, avg_bp, avg_sugar, avg_spo2):
        score = 0
        if avg_bp >= cls.RISK_THRESHOLDS['bp_critical']: score += 3
        elif avg_bp >= cls.RISK_THRESHOLDS['bp_high']: score += 2
        elif avg_bp >= cls.RISK_THRESHOLDS['bp_normal']: score += 1
        if avg_sugar >= cls.RISK_THRESHOLDS['sugar_critical']: score += 3
        elif avg_sugar >= cls.RISK_THRESHOLDS['sugar_high']: score += 2
        if avg_spo2 < cls.RISK_THRESHOLDS['spo2_low']: score += 2
        if score >= 5: return '高危'
        elif score >= 3: return '中度风险'
        elif score >= 1: return '轻度风险'
        return '健康'

    @classmethod
    def reduce(cls, key, values):
        total_bp = total_sugar = total_spo2 = total_bmi = 0.0
        count = 0
        for v in values:
            parts = v.split('\t')
            if len(parts) < 5: continue
            total_bp += float(parts[0])
            total_sugar += float(parts[1])
            total_spo2 += float(parts[2])
            total_bmi += float(parts[3])
            count += int(parts[4])
        if count == 0: return {}
        elderly_id, year = key.split('|')
        return {
            'elderly_id': elderly_id, 'year': year,
            'avg_systolic_bp': round(total_bp/count, 1),
            'avg_blood_sugar': round(total_sugar/count, 2),
            'avg_spo2': round(total_spo2/count, 1),
            'avg_bmi': round(total_bmi/count, 1),
            'record_count': count,
            'risk_level': cls._calc_risk(total_bp/count, total_sugar/count, total_spo2/count)
        }

    @classmethod
    def run_streaming(cls):
        current_key = None
        values = []
        for line in sys.stdin:
            line = line.strip()
            if not line: continue
            parts = line.split('\t', 1)
            if len(parts) < 2: continue
            key, value = parts[0], parts[1]
            if key != current_key:
                if current_key is not None and values:
                    result = cls.reduce(current_key, values)
                    if result: print(json.dumps(result, ensure_ascii=False))
                current_key = key
                values = [value]
            else:
                values.append(value)
        if current_key and values:
            result = cls.reduce(current_key, values)
            if result: print(json.dumps(result, ensure_ascii=False))


# =============================================================
# 作业二：慢病关键词词频统计（WordCount 类比）
# =============================================================
class DiseaseKeywordMapper:
    KEYWORDS = ['高血压','糖尿病','冠心病','骨质疏松','慢性肾病',
                '帕金森','老年痴呆','心房颤动','慢阻肺','脑卒中']

    @classmethod
    def map(cls, line):
        for kw in cls.KEYWORDS:
            if kw in line:
                yield (kw, line.count(kw))

    @classmethod
    def run_streaming(cls):
        for line in sys.stdin:
            for kw, cnt in cls.map(line):
                print(f'{kw}\t{cnt}')


class DiseaseKeywordReducer:
    @staticmethod
    def reduce(key, values):
        return (key, sum(int(v) for v in values))

    @classmethod
    def run_streaming(cls):
        current_key = None
        total = 0
        for line in sys.stdin:
            line = line.strip()
            if not line: continue
            parts = line.split('\t')
            if len(parts) < 2: continue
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
# 本地 MapReduce 引擎（HDFS 不可用时的降级方案）
# =============================================================
class LocalMapReduceEngine:
    @staticmethod
    def run(input_data, mapper_fn, reducer_fn, job_name='LocalMR'):
        print(f'\n  ▶ [MapReduce] {job_name}')
        print(f'    输入: {len(input_data)} 条')
        mapped = defaultdict(list)
        for item in input_data:
            for key, value in mapper_fn(item):
                mapped[key].append(value)
        print(f'    Map 输出: {sum(len(v) for v in mapped.values())} 条 KV，{len(mapped)} 个唯一 Key')
        results = []
        for key in sorted(mapped.keys()):
            result = reducer_fn(key, mapped[key])
            if result: results.append(result)
        print(f'    Reduce 输出: {len(results)} 条')
        return results


# =============================================================
# HDFS 操作工具（WebHDFS REST API）
# =============================================================
def _check_hdfs_available():
    """检查 HDFS 是否可通过 WebHDFS 访问"""
    import urllib.request
    url = f'{cfg.HDFS_WEB_URL}/?op=LISTSTATUS'
    req = urllib.request.Request(url)
    urllib.request.urlopen(req, timeout=5)
    return True


def _upload_to_hdfs(data_lines, hdfs_dir, filename='health_records.txt'):
    """通过 WebHDFS 上传数据到 HDFS"""
    import urllib.request
    import urllib.error

    # 创建目录
    mkdir_url = f'{cfg.HDFS_WEB_URL}{hdfs_dir}?op=MKDIRS&permission=755'
    try:
        urllib.request.urlopen(urllib.request.Request(mkdir_url, method='PUT'), timeout=10)
        print(f'  ✅ HDFS 目录: {hdfs_dir}')
    except urllib.error.HTTPError:
        pass

    # CREATE 获取 datanode 地址
    create_url = f'{cfg.HDFS_WEB_URL}{hdfs_dir}/{filename}?op=CREATE&overwrite=true'
    resp = urllib.request.urlopen(urllib.request.Request(create_url, method='PUT'), timeout=10)
    redirect_url = resp.geturl()

    # PUT 数据
    content = '\n'.join(data_lines).encode('utf-8')
    req = urllib.request.Request(redirect_url, data=content, method='PUT')
    req.add_header('Content-Type', 'application/octet-stream')
    urllib.request.urlopen(req, timeout=30)
    print(f'  ✅ 上传: {hdfs_dir}/{filename} ({len(content)} 字节)')


# =============================================================
# 本地降级运行
# =============================================================
def _run_local_fallback(engine, records):
    """HDFS 不可用时本地模拟 MapReduce 流程"""
    print('\n  📍 本地模拟 MapReduce 流程...')

    # 作业一
    print('\n【作业一】年度健康报告汇总')
    mapper = AnnualHealthReportMapper()
    reducer = AnnualHealthReportReducer()
    results = engine.run(
        input_data=records,
        mapper_fn=lambda line: list(mapper.map(line)),
        reducer_fn=lambda k, vs: reducer.reduce(k, vs),
        job_name='AnnualHealthReport'
    )

    risk_stats = defaultdict(int)
    for r in results:
        risk_stats[r.get('risk_level', '未知')] += 1

    print(f'\n  共生成 {len(results)} 份年度报告')
    for level in ['高危', '中度风险', '轻度风险', '健康']:
        count = risk_stats.get(level, 0)
        pct = count / len(results) * 100 if results else 0
        bar = '█' * int(pct / 2)
        print(f'    {level:<8}  {bar:<30}  {count:3d} 人 ({pct:.1f}%)')

    print('\n  前5条报告:')
    print(f'  {"ID":>6}{"年份":>8}{"血压":>10}{"血糖":>10}{"条数":>8}{"风险":>10}')
    print('  ' + '-' * 52)
    for r in results[:5]:
        print(f'  {r["elderly_id"]:>6}{r["year"]:>8}'
              f'{r["avg_systolic_bp"]:>10}{r["avg_blood_sugar"]:>10}'
              f'{r["record_count"]:>8}{r["risk_level"]:>10}')

    # 保存
    output_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'spark_output')
    os.makedirs(output_dir, exist_ok=True)
    import pandas as pd
    pd.DataFrame(results).to_csv(
        os.path.join(output_dir, 'annual_health_report_mr.csv'),
        index=False, encoding='utf-8-sig')
    print(f'\n  ✅ 保存至 spark_output/annual_health_report_mr.csv')

    # 作业二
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
    sorted_kw = sorted(kw_results, key=lambda x: -x[1])
    for kw, cnt in sorted_kw:
        bar = '█' * int(cnt / max(c for _, c in sorted_kw) * 30)
        print(f'    {kw:<8}  {bar:<32}  {cnt} 次')

    print('\n' + '=' * 60)
    print('🏁 MapReduce 本地模拟完成！')


# =============================================================
# 数据生成
# =============================================================
def _generate_mock_health_records(n=2000):
    records = []
    for i in range(n):
        eid = random.randint(1, 60)
        year = random.choice(['2023', '2024', '2025'])
        sbp = round(random.gauss(135, 22), 1)
        dbp = round(random.gauss(85, 12), 1)
        sugar = round(random.gauss(6.5, 2.2), 1)
        hr = round(random.gauss(75, 10), 1)
        spo2 = round(random.gauss(97, 2), 1)
        bmi = round(random.gauss(24, 4), 1)
        records.append(f'{eid}\t老人{eid}\t{year}\t{sbp}\t{dbp}\t{sugar}\t{hr}\t{spo2}\t{bmi}\t1')
    return records


def _generate_mock_diagnosis_notes(n=500):
    templates = [
        '患者患有{d1}和{d2}，需长期服药监测',
        '本次就诊：{d1}控制不佳，合并{d2}',
        '诊断：{d1}（高危），控制{d2}风险因素',
        '{d1}患者，伴发{d2}，定期复查',
    ]
    diseases = ['高血压','糖尿病','冠心病','骨质疏松','慢性肾病',
                '帕金森','老年痴呆','心房颤动','慢阻肺','脑卒中']
    notes = []
    for _ in range(n):
        d1 = random.choice(diseases)
        d2 = random.choice([d for d in diseases if d != d1])
        notes.append(random.choice(templates).format(d1=d1, d2=d2))
    return notes


# =============================================================
# 主入口
# =============================================================
def run_all_mapreduce_jobs():
    """主函数：先尝试 HDFS，失败则本地模拟"""
    print('=' * 60)
    print('🗺️  Hadoop MapReduce 年度健康数据批处理')
    print(f'    HDFS NameNode: hdfs://hadoop01:9000')
    print(f'    WebHDFS URL:   {cfg.HDFS_WEB_URL}')
    print('=' * 60)

    engine = LocalMapReduceEngine()
    records = _generate_mock_health_records(2000)

    # ── 尝试访问 HDFS ──
    try:
        _check_hdfs_available()
        print('\n  ✅ HDFS 连接成功！')

        # 上传输入数据
        print('\n【上传数据到 HDFS】')
        hdfs_input = f'{cfg.HDFS_DATA_PATH}/input'
        _upload_to_hdfs(records, hdfs_input)

        # 输出 Hadoop Streaming 命令
        print('\n【在 VM 终端执行以下命令提交 MapReduce 作业】')
        print(f'\n  hadoop jar {cfg.HADOOP_STREAMING_JAR} \\')
        print(f'    -D mapreduce.job.name="AnnualHealthReport" \\')
        print(f'    -D mapreduce.map.memory.mb=1024 \\')
        print(f'    -D mapreduce.reduce.memory.mb=2048 \\')
        print(f'    -input  {cfg.HDFS_DATA_PATH}/input/ \\')
        print(f'    -output {cfg.HDFS_REPORT_PATH}/annual_output/ \\')
        print(f'    -mapper  "python3 {cfg.MR_DEPLOY_PATH}/annual_health_report.py --mapper annual" \\')
        print(f'    -reducer "python3 {cfg.MR_DEPLOY_PATH}/annual_health_report.py --reducer annual"')
        print(f'\n  ⚠️  重要：mapper/reducer 路径是 VM 上的路径！')

        # 查看结果命令
        print(f'\n【查看 HDFS 上的结果】')
        print(f'  hdfs dfs -cat {cfg.HDFS_REPORT_PATH}/annual_output/part-00000 | head -20')

    except Exception as e:
        print(f'\n  ⚠️  HDFS 不可用 ({type(e).__name__}: {e})')
        print(f'  ℹ️  自动切换本地模拟模式...')
        _run_local_fallback(engine, records)


# =============================================================
# Hadoop Streaming CLI 入口
# =============================================================
if __name__ == '__main__':
    if len(sys.argv) >= 3:
        mode = sys.argv[1]
        job  = sys.argv[2]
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
        run_all_mapreduce_jobs()
