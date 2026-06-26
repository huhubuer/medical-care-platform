"""
知识点9：Spark RDD & Spark DataFrame 分布式计算
=================================================
作业一：health_trend_analysis    - 健康趋势分析（DataFrame API）
作业二：batch_health_report      - 批量健康报告生成（RDD API）
作业三：disease_prediction       - Spark MLlib 聚类分析
作业四：mllib_regression_analysis- Spark MLlib 回归分析（新增）

运行方式：
  # 本地模式（无需集群）
  spark-submit --master local[*] spark_jobs/health_analysis.py

  # YARN集群模式
  spark-submit --master yarn --deploy-mode cluster \
    --num-executors 3 --executor-memory 2g \
    spark_jobs/health_analysis.py

环境要求：
  pip install pyspark
  Java 8/11 已安装并配置 JAVA_HOME
"""
import os
import sys
import json
from datetime import datetime, timedelta

# ─── 本地开发时将父目录加入路径 ──────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


def get_spark_session(app_name: str = 'MedicalCareAnalysis'):
    """
    创建 SparkSession（本地模式）
    生产环境：修改 master 为 yarn 或 spark://master:7077
    """
    try:
        from pyspark.sql import SparkSession
        spark = (SparkSession.builder
                 .appName(app_name)
                 .master('local[*]')
                 .config('spark.sql.shuffle.partitions', '4')
                 .config('spark.driver.memory', '2g')
                 .config('spark.ui.showConsoleProgress', 'false')
                 .getOrCreate())
        spark.sparkContext.setLogLevel('WARN')
        return spark
    except ImportError:
        print('⚠️  PySpark未安装，请运行：pip install pyspark')
        print('   （同时需要安装Java 8/11并配置JAVA_HOME）')
        return None


# ═══════════════════════════════════════════════════════
# 作业一：健康趋势分析 - Spark DataFrame API
# ═══════════════════════════════════════════════════════
def run_health_trend_analysis():
    """
    知识点9：Spark DataFrame
    功能：分析全平台近90天健康趋势
    - 按日期统计各指标均值
    - 计算慢病发病率趋势
    - 发现高风险人群特征
    """
    print('=' * 55)
    print('📊 Spark健康趋势分析作业启动...')
    print('=' * 55)

    spark = get_spark_session('HealthTrendAnalysis')
    if not spark:
        _demo_spark_code_explanation()
        return

    from pyspark.sql import functions as F
    from pyspark.sql.types import (StructType, StructField,
                                   IntegerType, FloatType, StringType, TimestampType)

    # ── Step 1: 从数据库读取数据（生产环境可直接读HDFS/Hive）────────
    print('\n▶ Step 1: 加载数据...')
    try:
        from app_factory import create_app
        from models.models import HealthRecord, Elderly
        app = create_app('development')
        with app.app_context():
            import pandas as pd
            records = (HealthRecord.query
                       .join(Elderly, Elderly.id == HealthRecord.elderly_id)
                       .with_entities(
                           HealthRecord.id,
                           HealthRecord.elderly_id,
                           Elderly.age,
                           Elderly.gender,
                           HealthRecord.record_date,
                           HealthRecord.systolic_bp,
                           HealthRecord.diastolic_bp,
                           HealthRecord.blood_sugar,
                           HealthRecord.heart_rate,
                           HealthRecord.spo2,
                           HealthRecord.bmi,
                       ).all())
            pdf = pd.DataFrame(records,
                               columns=['id', 'elderly_id', 'age', 'gender', 'record_date',
                                        'systolic_bp', 'diastolic_bp', 'blood_sugar',
                                        'heart_rate', 'spo2', 'bmi'])
        df = spark.createDataFrame(pdf)
    except Exception:
        # 数据库不可用时用模拟数据
        df = _create_mock_spark_df(spark)

    print(f'   已加载 {df.count()} 条记录，分区数: {df.rdd.getNumPartitions()}')
    df.printSchema()

    # ── Step 2: 数据清洗 ──────────────────────────────────────────
    print('\n▶ Step 2: 数据清洗...')
    df_clean = (df
                .filter(F.col('systolic_bp').between(70, 220))
                .filter(F.col('blood_sugar').between(2.0, 28.0))
                .filter(F.col('spo2').between(70, 100))
                .dropna(subset=['systolic_bp', 'blood_sugar', 'heart_rate']))

    print(f'   清洗后: {df_clean.count()} 条记录')

    # ── Step 3: 按日期聚合分析（DataFrame API）───────────────────
    print('\n▶ Step 3: 日期聚合分析...')
    df_with_date = df_clean.withColumn(
        'date', F.to_date(F.col('record_date'))
    )
    daily_stats = (df_with_date
                   .groupBy('date')
                   .agg(
                       F.count('*').alias('record_count'),
                       F.round(F.avg('systolic_bp'), 1).alias('avg_systolic_bp'),
                       F.round(F.avg('blood_sugar'), 2).alias('avg_blood_sugar'),
                       F.round(F.avg('spo2'), 1).alias('avg_spo2'),
                       F.round(F.avg('heart_rate'), 1).alias('avg_heart_rate'),
                       F.sum(F.when(F.col('systolic_bp') >= 140, 1).otherwise(0))
                        .alias('high_bp_count'),
                       F.sum(F.when(F.col('blood_sugar') >= 7.0, 1).otherwise(0))
                        .alias('high_sugar_count'),
                   )
                   .orderBy('date'))

    print('\n   近7天健康趋势:')
    daily_stats.show(7, truncate=False)

    # ── Step 4: 年龄组分析 ────────────────────────────────────────
    print('\n▶ Step 4: 年龄组健康分析...')
    df_with_age_group = df_clean.withColumn(
        'age_group',
        F.when(F.col('age') < 65, '60-64岁')
         .when(F.col('age') < 70, '65-69岁')
         .when(F.col('age') < 75, '70-74岁')
         .when(F.col('age') < 80, '75-79岁')
         .when(F.col('age') < 85, '80-84岁')
         .otherwise('85岁以上')
    )
    age_group_stats = (df_with_age_group
                       .groupBy('age_group')
                       .agg(
                           F.countDistinct('elderly_id').alias('elderly_count'),
                           F.round(F.avg('systolic_bp'), 1).alias('avg_bp'),
                           F.round(F.avg('blood_sugar'), 2).alias('avg_sugar'),
                       )
                       .orderBy('age_group'))
    age_group_stats.show()

    # ── Step 5: 高风险人群识别 ────────────────────────────────────
    print('\n▶ Step 5: 高风险人群识别...')
    high_risk = (df_clean
                 .filter((F.col('systolic_bp') >= 160) |
                         (F.col('blood_sugar') >= 11.1) |
                         (F.col('spo2') < 90))
                 .select('elderly_id', 'age', 'gender',
                         'systolic_bp', 'blood_sugar', 'spo2')
                 .distinct()
                 .orderBy(F.col('systolic_bp').desc()))
    print(f'   高风险老人: {high_risk.count()} 人')
    high_risk.show(5)

    # ── Step 6: 保存结果（生产环境保存至HDFS/Hive）──────────────
    output_dir = 'spark_output'
    os.makedirs(output_dir, exist_ok=True)
    try:
        daily_stats.toPandas().to_csv(
            f'{output_dir}/daily_health_stats.csv', index=False, encoding='utf-8-sig')
        print(f'\n✅ 分析结果已保存至 {output_dir}/')
    except Exception as e:
        print(f'保存失败: {e}')

    spark.stop()
    print('\n🏁 Spark健康趋势分析作业完成！')


# ═══════════════════════════════════════════════════════
# 作业二：批量健康报告 - RDD API
# ═══════════════════════════════════════════════════════
def run_batch_health_report():
    """
    知识点9：Spark RDD
    功能：使用低层RDD API处理历史健康数据，生成月度汇总报告
    """
    print('\n' + '=' * 55)
    print('📋 Spark批量健康报告作业启动（RDD API）...')
    print('=' * 55)

    spark = get_spark_session('BatchHealthReport')
    if not spark:
        return
    sc = spark.sparkContext

    # ── 模拟原始数据（JSON格式，实际来自HDFS）────────────────────
    import random
    import numpy as np
    random.seed(42)
    raw_data = []
    for i in range(1000):
        raw_data.append({
            'elderly_id': random.randint(1, 60),
            'name': f'老人{random.randint(1,60)}',
            'month': f'2024-{random.randint(1,12):02d}',
            'systolic_bp': round(random.gauss(135, 20), 1),
            'blood_sugar': round(random.gauss(6.5, 2), 1),
            'spo2': round(random.gauss(97, 2), 1),
        })

    # ── Step 1: 创建RDD ──────────────────────────────────────────
    print('\n▶ Step 1: 创建RDD...')
    rdd = sc.parallelize(raw_data, numSlices=4)
    print(f'   RDD分区数: {rdd.getNumPartitions()}，数据量: {rdd.count()}')

    # ── Step 2: RDD转换操作（map/filter/groupBy）─────────────────
    print('\n▶ Step 2: RDD转换与聚合...')

    # map: 标注高风险标志
    rdd_labeled = rdd.map(lambda r: {
        **r,
        'is_high_bp': r['systolic_bp'] >= 140,
        'is_high_sugar': r['blood_sugar'] >= 7.0,
    })

    # filter: 筛选高风险记录
    high_risk_rdd = rdd_labeled.filter(
        lambda r: r['is_high_bp'] or r['is_high_sugar']
    )
    print(f'   高风险记录数: {high_risk_rdd.count()}')

    # groupBy month: 按月统计
    def map_to_month_kv(record):
        """映射为 (月份, 记录) 键值对"""
        return (record['month'], record)

    monthly_rdd = (rdd_labeled
                   .map(map_to_month_kv)
                   .groupByKey()
                   .mapValues(list))

    # reduce: 聚合每月统计数据
    def aggregate_month(records):
        """聚合月度统计"""
        count = len(records)
        avg_bp = sum(r['systolic_bp'] for r in records) / count
        avg_sugar = sum(r['blood_sugar'] for r in records) / count
        high_bp = sum(1 for r in records if r['is_high_bp'])
        high_sugar = sum(1 for r in records if r['is_high_sugar'])
        return {
            'record_count': count,
            'avg_systolic_bp': round(avg_bp, 1),
            'avg_blood_sugar': round(avg_sugar, 2),
            'high_bp_count': high_bp,
            'high_sugar_count': high_sugar,
            'high_bp_rate': round(high_bp / count * 100, 1),
            'high_sugar_rate': round(high_sugar / count * 100, 1),
        }

    monthly_stats = (monthly_rdd
                     .mapValues(aggregate_month)
                     .sortBy(lambda x: x[0]))

    # ── Step 3: Action 操作（collect/take）───────────────────────
    print('\n▶ Step 3: 收集结果（Action）...')
    results = monthly_stats.collect()
    print(f'\n  月度健康报告（共{len(results)}个月）:')
    print(f'  {"月份":<12}{"记录数":>8}{"均值收缩压":>12}{"均值血糖":>10}{"高血压率":>10}')
    print('  ' + '-' * 55)
    for month, stats in results[:6]:
        print(f'  {month:<12}{stats["record_count"]:>8}'
              f'{stats["avg_systolic_bp"]:>12}{stats["avg_blood_sugar"]:>10}'
              f'{stats["high_bp_rate"]:>9}%')

    # ── Step 4: wordCount 类比（统计慢病关键词）──────────────────
    print('\n▶ Step 4: 慢病关键词词频统计（WordCount类比）...')
    disease_data = sc.parallelize([
        '高血压 糖尿病 高血压', '冠心病 高血压', '糖尿病 骨质疏松',
        '高血压 糖尿病 冠心病', '帕金森 高血压', '糖尿病 慢性肾病'
    ])
    word_count = (disease_data
                  .flatMap(lambda line: line.split())
                  .map(lambda word: (word, 1))
                  .reduceByKey(lambda a, b: a + b)
                  .sortBy(lambda x: x[1], ascending=False))
    print('\n  慢病词频排行:')
    for word, cnt in word_count.collect():
        print(f'    {word}: {cnt}')

    spark.stop()
    print('\n🏁 Spark批量报告作业完成！')


# ═══════════════════════════════════════════════════════
# 作业三：Spark MLlib 聚类
# ═══════════════════════════════════════════════════════
def run_spark_mllib_clustering():
    """
    知识点9：Spark MLlib
    使用 Spark MLlib KMeans 对老人健康数据进行聚类
    """
    print('\n' + '=' * 55)
    print('🔍 Spark MLlib 健康聚类分析...')
    print('=' * 55)

    spark = get_spark_session('HealthClustering')
    if not spark:
        return

    from pyspark.ml.clustering import KMeans
    from pyspark.ml.feature import VectorAssembler, StandardScaler as SparkScaler
    from pyspark.ml import Pipeline as SparkPipeline
    from pyspark.sql import functions as F

    # 创建模拟数据
    df = _create_mock_spark_df(spark)

    # 特征工程
    feature_cols = ['systolic_bp', 'blood_sugar', 'spo2', 'bmi', 'heart_rate']
    assembler = VectorAssembler(inputCols=feature_cols, outputCol='features_raw')
    scaler = SparkScaler(inputCol='features_raw', outputCol='features')
    kmeans = KMeans(featuresCol='features', predictionCol='cluster',
                    k=4, seed=42, maxIter=20)

    pipeline = SparkPipeline(stages=[assembler, scaler, kmeans])
    model = pipeline.fit(df)

    df_clustered = model.transform(df)
    print('\n  聚类结果统计:')
    (df_clustered
     .groupBy('cluster')
     .agg(
         F.count('*').alias('count'),
         F.round(F.avg('systolic_bp'), 1).alias('avg_bp'),
         F.round(F.avg('blood_sugar'), 2).alias('avg_sugar'),
         F.round(F.avg('spo2'), 1).alias('avg_spo2'),
     )
     .orderBy('cluster')
     .show())

    spark.stop()
    print('✅ Spark MLlib聚类完成！')


# ═══════════════════════════════════════════════════════
# 作业四：Spark MLlib 回归分析（新增）
# ═══════════════════════════════════════════════════════
def run_spark_mllib_regression():
    """
    知识点9：Spark MLlib 回归分析
    功能：
      - 线性回归：预测老人收缩压（连续值）
      - 随机森林回归：预测血糖水平
    展示 MLlib Pipeline 中 Regression 模块的完整流程
    """
    print('\n' + '=' * 55)
    print('📈 Spark MLlib 回归分析作业启动...')
    print('=' * 55)

    spark = get_spark_session('HealthRegressionAnalysis')
    if not spark:
        _demo_regression_explanation()
        return

    from pyspark.ml.regression import (LinearRegression,
                                       RandomForestRegressor,
                                       GBTRegressor)
    from pyspark.ml.feature import VectorAssembler, StandardScaler as SparkScaler
    from pyspark.ml.evaluation import RegressionEvaluator
    from pyspark.ml import Pipeline as SparkPipeline
    from pyspark.ml.tuning import CrossValidator, ParamGridBuilder
    from pyspark.sql import functions as F

    # ── Step 1: 准备数据 ──────────────────────────────────────────
    print('\n▶ Step 1: 准备训练数据...')
    df = _create_mock_spark_df(spark)
    print(f'   样本总量: {df.count()} 条')

    # ── Step 2: 特征工程 ──────────────────────────────────────────
    print('\n▶ Step 2: 特征工程（VectorAssembler）...')
    # 目标一：用年龄、BMI、心率、血糖 预测 收缩压（LinearRegression）
    bp_feature_cols = ['age', 'bmi', 'heart_rate', 'blood_sugar', 'diastolic_bp']
    assembler_bp = VectorAssembler(
        inputCols=bp_feature_cols,
        outputCol='features_raw',
        handleInvalid='skip'
    )
    scaler_bp = SparkScaler(
        inputCol='features_raw',
        outputCol='features',
        withStd=True, withMean=True
    )
    print(f'   收缩压预测特征: {bp_feature_cols}')

    # ── Step 3: 划分训练集 / 测试集 ──────────────────────────────
    print('\n▶ Step 3: 划分训练集/测试集（8:2）...')
    df_bp = df.select(
        F.col('systolic_bp').alias('label'),
        *bp_feature_cols
    ).dropna()
    train_bp, test_bp = df_bp.randomSplit([0.8, 0.2], seed=42)
    print(f'   训练集: {train_bp.count()} 条，测试集: {test_bp.count()} 条')

    # ── Step 4: 线性回归模型 ─────────────────────────────────────
    print('\n▶ Step 4: 线性回归（LinearRegression）...')
    lr = LinearRegression(
        featuresCol='features',
        labelCol='label',
        maxIter=100,
        regParam=0.1,      # L2正则化
        elasticNetParam=0.0
    )
    pipeline_lr = SparkPipeline(stages=[assembler_bp, scaler_bp, lr])
    model_lr = pipeline_lr.fit(train_bp)

    pred_lr = model_lr.transform(test_bp)
    evaluator = RegressionEvaluator(
        labelCol='label',
        predictionCol='prediction',
        metricName='rmse'
    )
    rmse_lr = evaluator.evaluate(pred_lr)
    evaluator.setMetricName('r2')
    r2_lr = evaluator.evaluate(pred_lr)

    print(f'   线性回归结果:')
    print(f'     RMSE (均方根误差): {rmse_lr:.4f} mmHg')
    print(f'     R²  (决定系数):   {r2_lr:.4f}')

    # 查看线性回归系数
    lr_model = model_lr.stages[-1]
    print(f'     回归系数: {[round(c, 4) for c in lr_model.coefficients.toArray()]}')
    print(f'     截距:     {lr_model.intercept:.4f}')

    # 展示部分预测结果
    print('\n   预测 vs 实际（前5条）:')
    pred_lr.select(
        F.round('label', 1).alias('实际收缩压'),
        F.round('prediction', 1).alias('预测收缩压'),
        F.round(F.abs(F.col('prediction') - F.col('label')), 1).alias('偏差')
    ).show(5)

    # ── Step 5: 随机森林回归（预测血糖）────────────────────────
    print('\n▶ Step 5: 随机森林回归（RandomForestRegressor）预测血糖...')
    sugar_feature_cols = ['age', 'bmi', 'systolic_bp', 'diastolic_bp', 'heart_rate']
    assembler_sugar = VectorAssembler(
        inputCols=sugar_feature_cols,
        outputCol='features_raw',
        handleInvalid='skip'
    )
    df_sugar = df.select(
        F.col('blood_sugar').alias('label'),
        *sugar_feature_cols
    ).dropna()
    train_sugar, test_sugar = df_sugar.randomSplit([0.8, 0.2], seed=42)

    rf = RandomForestRegressor(
        featuresCol='features_raw',
        labelCol='label',
        numTrees=50,
        maxDepth=5,
        seed=42
    )
    pipeline_rf = SparkPipeline(stages=[assembler_sugar, rf])
    model_rf = pipeline_rf.fit(train_sugar)
    pred_rf = model_rf.transform(test_sugar)

    evaluator_rf = RegressionEvaluator(
        labelCol='label', predictionCol='prediction', metricName='rmse')
    rmse_rf = evaluator_rf.evaluate(pred_rf)
    evaluator_rf.setMetricName('r2')
    r2_rf = evaluator_rf.evaluate(pred_rf)

    print(f'   随机森林回归结果:')
    print(f'     RMSE (均方根误差): {rmse_rf:.4f} mmol/L')
    print(f'     R²  (决定系数):   {r2_rf:.4f}')

    # 特征重要性
    rf_model = model_rf.stages[-1]
    importances = rf_model.featureImportances.toArray()
    feat_imp = sorted(zip(sugar_feature_cols, importances),
                      key=lambda x: -x[1])
    print('   特征重要性排名:')
    for feat, imp in feat_imp:
        bar = '█' * int(imp * 40)
        print(f'     {feat:<20} {bar} {imp:.4f}')

    # ── Step 6: GBT 梯度提升树回归（预测收缩压）────────────────
    print('\n▶ Step 6: GBT梯度提升树回归（GBTRegressor）...')
    gbt = GBTRegressor(
        featuresCol='features_raw',
        labelCol='label',
        maxIter=30,
        maxDepth=4,
        stepSize=0.1,
        seed=42
    )
    # 使用 df_sugar 特征结构，换目标为收缩压
    assembler_gbt = VectorAssembler(
        inputCols=sugar_feature_cols,
        outputCol='features_raw',
        handleInvalid='skip'
    )
    df_gbt = df.select(
        F.col('systolic_bp').alias('label'),
        *sugar_feature_cols
    ).dropna()
    train_gbt, test_gbt = df_gbt.randomSplit([0.8, 0.2], seed=42)
    pipeline_gbt = SparkPipeline(stages=[assembler_gbt, gbt])
    model_gbt = pipeline_gbt.fit(train_gbt)
    pred_gbt = model_gbt.transform(test_gbt)

    evaluator_gbt = RegressionEvaluator(
        labelCol='label', predictionCol='prediction', metricName='rmse')
    rmse_gbt = evaluator_gbt.evaluate(pred_gbt)
    evaluator_gbt.setMetricName('r2')
    r2_gbt = evaluator_gbt.evaluate(pred_gbt)
    print(f'   GBT梯度提升树结果:')
    print(f'     RMSE: {rmse_gbt:.4f} mmHg    R²: {r2_gbt:.4f}')

    # ── Step 7: 模型对比 ──────────────────────────────────────────
    print('\n▶ Step 7: 三种回归模型对比（收缩压预测）...')
    print(f'  {"模型":<25}{"RMSE":>10}{"R²":>10}')
    print('  ' + '-' * 47)
    print(f'  {"线性回归(LinearRegression)":<25}{rmse_lr:>10.4f}{r2_lr:>10.4f}')
    print(f'  {"梯度提升树(GBTRegressor)":<25}{rmse_gbt:>10.4f}{r2_gbt:>10.4f}')

    # ── Step 8: 保存预测结果 ──────────────────────────────────────
    output_dir = 'spark_output'
    os.makedirs(output_dir, exist_ok=True)
    try:
        pred_rf.select(
            F.round('label', 2).alias('actual_blood_sugar'),
            F.round('prediction', 2).alias('predicted_blood_sugar')
        ).toPandas().to_csv(
            f'{output_dir}/blood_sugar_regression_result.csv',
            index=False, encoding='utf-8-sig'
        )
        print(f'\n✅ 回归预测结果已保存至 {output_dir}/blood_sugar_regression_result.csv')
    except Exception as e:
        print(f'   保存提示: {e}')

    spark.stop()
    print('\n🏁 Spark MLlib 回归分析作业完成！')


def _demo_regression_explanation():
    """无Spark环境时打印回归作业核心代码说明"""
    print("""
  ⚠️  PySpark未安装，以下是MLlib回归作业的核心代码说明：

  【线性回归示例】
  from pyspark.ml.regression import LinearRegression
  from pyspark.ml.feature import VectorAssembler, StandardScaler
  from pyspark.ml import Pipeline

  assembler = VectorAssembler(inputCols=['age','bmi','heart_rate','blood_sugar'],
                               outputCol='features_raw')
  scaler    = StandardScaler(inputCol='features_raw', outputCol='features')
  lr        = LinearRegression(featuresCol='features', labelCol='systolic_bp',
                                maxIter=100, regParam=0.1)
  pipeline  = Pipeline(stages=[assembler, scaler, lr])
  model     = pipeline.fit(train_df)
  pred      = model.transform(test_df)

  【随机森林回归示例】
  from pyspark.ml.regression import RandomForestRegressor
  rf = RandomForestRegressor(featuresCol='features', labelCol='blood_sugar',
                              numTrees=50, maxDepth=5)

  【模型评估】
  from pyspark.ml.evaluation import RegressionEvaluator
  evaluator = RegressionEvaluator(labelCol='label', metricName='rmse')
  rmse = evaluator.evaluate(predictions)     # 均方根误差
  evaluator.setMetricName('r2')
  r2   = evaluator.evaluate(predictions)     # 决定系数

  【安装命令】
  pip install pyspark
    """)


# ─────────────────────────────────────────────────────────────────
# 辅助函数
# ─────────────────────────────────────────────────────────────────
def _create_mock_spark_df(spark):
    """创建模拟数据 DataFrame（不依赖数据库）"""
    import random
    data = []
    for i in range(500):
        data.append((
            i + 1,
            random.randint(60, 95),
            random.choice(['男', '女']),
            round(random.gauss(135, 22), 1),
            round(random.gauss(85, 12), 1),
            round(random.gauss(6.5, 2.2), 1),
            round(random.gauss(75, 10), 1),
            round(random.gauss(97, 2), 1),
            round(random.gauss(24, 4), 1),
        ))
    columns = ['elderly_id', 'age', 'gender', 'systolic_bp', 'diastolic_bp',
               'blood_sugar', 'heart_rate', 'spo2', 'bmi']
    return spark.createDataFrame(data, columns)


def _demo_spark_code_explanation():
    """在无Spark环境时打印代码说明"""
    print("""
  ⚠️ PySpark未安装，以下是Spark作业的核心代码说明：

  【RDD操作示例】
  rdd = sc.parallelize(health_records)
  rdd.map(lambda r: (r['month'], r))          # 转换
     .groupByKey()                            # 分组
     .mapValues(lambda v: aggregate(list(v))) # 聚合
     .sortBy(lambda x: x[0])                 # 排序
     .collect()                               # 行动

  【DataFrame操作示例】
  df.filter(col('systolic_bp') >= 140)
    .groupBy('age_group')
    .agg(avg('systolic_bp'), count('*'))
    .orderBy('age_group')
    .show()

  【安装命令】
  pip install pyspark
  （需要 Java 8/11，配置 JAVA_HOME 环境变量）
    """)


# ─────────────────────────────────────────────────────────────────
# 作业主入口
# ─────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    print('选择要运行的 Spark 作业:')
    print('  1. 健康趋势分析（DataFrame API）')
    print('  2. 批量健康报告（RDD API）')
    print('  3. MLlib 聚类分析')
    print('  4. MLlib 回归分析（线性回归 / 随机森林回归 / GBT）')
    choice = input('请输入编号 (1/2/3/4，回车默认全部运行): ').strip()

    if choice == '1':
        run_health_trend_analysis()
    elif choice == '2':
        run_batch_health_report()
    elif choice == '3':
        run_spark_mllib_clustering()
    elif choice == '4':
        run_spark_mllib_regression()
    else:
        run_health_trend_analysis()
        run_batch_health_report()
        run_spark_mllib_clustering()
        run_spark_mllib_regression()
