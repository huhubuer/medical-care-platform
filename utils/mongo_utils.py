"""
知识点：NoSQL数据库 - MongoDB
===============================
功能：
  - MongoManager：封装 pymongo 的连接、增删改查操作
  - 存储非结构化体检报告、自由文本记录、医疗影像元数据
  - 与 MySQL 互补：MySQL 存结构化字段，MongoDB 存自由文本/嵌套文档

安装：
  pip install pymongo

使用前提：
  本地或远程 MongoDB 服务已启动（默认 mongodb://localhost:27017）
  Windows 一键启动：mongod --dbpath D:/data/db
"""
from datetime import datetime
from typing import Optional, List, Dict, Any


# ── 默认连接配置 ──────────────────────────────────────────────
MONGO_URI = 'mongodb://localhost:27017'
MONGO_DB  = 'medical_care_db'


class MongoManager:
    """
    MongoDB 工具类 - 管理非结构化医疗数据
    主要集合（collection）：
      - health_reports      : 体检报告全文（富文本 / JSON）
      - medical_notes       : 医生自由文本诊断笔记
      - device_logs         : IoT 设备原始上报日志
      - image_metadata      : 医疗影像元数据（图片本体存 HDFS）
      - crawl_articles      : 爬虫采集的健康知识文章
    """

    def __init__(self, uri: str = MONGO_URI, db_name: str = MONGO_DB):
        self._uri = uri
        self._db_name = db_name
        self._client = None
        self._db = None

    # ── 连接管理 ──────────────────────────────────────────────
    def connect(self) -> bool:
        """建立 MongoDB 连接，返回是否成功"""
        try:
            from pymongo import MongoClient
            from pymongo.errors import ConnectionFailure
            self._client = MongoClient(self._uri, serverSelectionTimeoutMS=3000)
            # 验证连接
            self._client.admin.command('ping')
            self._db = self._client[self._db_name]
            print(f'✅ MongoDB 连接成功: {self._uri} / {self._db_name}')
            return True
        except ImportError:
            print('⚠️  pymongo 未安装，请运行：pip install pymongo')
            return False
        except ConnectionFailure as e:
            print(f'⚠️  MongoDB 连接失败（{e}），将使用模拟模式')
            return False
        except Exception as e:
            print(f'⚠️  MongoDB 连接失败（{e}），将使用模拟模式')
            return False

    def close(self):
        """关闭连接"""
        if self._client:
            self._client.close()

    def _col(self, name: str):
        """获取集合对象（自动创建）"""
        if self._db is None:
            raise RuntimeError('MongoDB 未连接，请先调用 connect()')
        return self._db[name]

    # ── 体检报告 CRUD ──────────────────────────────────────────
    def save_health_report(self, elderly_id: int, report: Dict[str, Any]) -> Optional[str]:
        """
        保存老人体检报告（非结构化文档）
        report 示例：
          {
            'report_date': '2025-03-15',
            'doctor': '张医生',
            'chief_complaint': '近期头晕、疲乏...',
            'physical_exam': { 'heart': '心音规律，无杂音', 'lungs': '双肺清...' },
            'lab_results': { 'WBC': 6.5, 'HGB': 130, 'PLT': 220, 'CRP': '阴性' },
            'diagnosis': ['高血压2级', '2型糖尿病'],
            'treatment_plan': '坚持服药，低盐低脂饮食...',
            'follow_up': '1个月后复查'
          }
        """
        doc = {
            'elderly_id': elderly_id,
            'created_at': datetime.now(),
            'updated_at': datetime.now(),
            **report
        }
        result = self._col('health_reports').insert_one(doc)
        return str(result.inserted_id)

    def get_reports_by_elderly(self, elderly_id: int,
                               limit: int = 10) -> List[Dict]:
        """查询某老人的所有体检报告（按时间降序）"""
        cursor = (self._col('health_reports')
                  .find({'elderly_id': elderly_id},
                        {'_id': 0})
                  .sort('created_at', -1)
                  .limit(limit))
        return list(cursor)

    def update_report(self, elderly_id: int, report_date: str,
                      updates: Dict) -> int:
        """更新体检报告"""
        result = self._col('health_reports').update_one(
            {'elderly_id': elderly_id, 'report_date': report_date},
            {'$set': {**updates, 'updated_at': datetime.now()}}
        )
        return result.modified_count

    def delete_report(self, elderly_id: int, report_date: str) -> int:
        """删除体检报告"""
        result = self._col('health_reports').delete_one(
            {'elderly_id': elderly_id, 'report_date': report_date}
        )
        return result.deleted_count

    # ── 医生诊断笔记 ──────────────────────────────────────────
    def save_medical_note(self, elderly_id: int, doctor_name: str,
                          content: str, tags: List[str] = None) -> Optional[str]:
        """保存医生诊断笔记（自由文本）"""
        doc = {
            'elderly_id': elderly_id,
            'doctor': doctor_name,
            'content': content,
            'tags': tags or [],
            'created_at': datetime.now()
        }
        result = self._col('medical_notes').insert_one(doc)
        return str(result.inserted_id)

    def search_notes(self, keyword: str) -> List[Dict]:
        """全文检索诊断笔记（MongoDB 文本索引）"""
        # 确保全文索引存在
        self._col('medical_notes').create_index([('content', 'text'),
                                                 ('tags', 'text')])
        cursor = self._col('medical_notes').find(
            {'$text': {'$search': keyword}},
            {'score': {'$meta': 'textScore'}, '_id': 0}
        ).sort([('score', {'$meta': 'textScore'})]).limit(20)
        return list(cursor)

    # ── IoT 设备日志 ──────────────────────────────────────────
    def save_device_log(self, device_id: str, device_type: str,
                        elderly_id: int, raw_data: Dict) -> Optional[str]:
        """
        保存 IoT 设备原始上报日志
        保留完整原始数据，不做结构化处理（原始记录归档）
        """
        doc = {
            'device_id': device_id,
            'device_type': device_type,  # 'bp_monitor'|'glucose_meter'|'oximeter'
            'elderly_id': elderly_id,
            'raw_data': raw_data,
            'received_at': datetime.now()
        }
        result = self._col('device_logs').insert_one(doc)
        return str(result.inserted_id)

    def get_device_logs(self, elderly_id: int,
                        device_type: str = None, limit: int = 50) -> List[Dict]:
        """查询设备日志"""
        query = {'elderly_id': elderly_id}
        if device_type:
            query['device_type'] = device_type
        cursor = (self._col('device_logs')
                  .find(query, {'_id': 0})
                  .sort('received_at', -1)
                  .limit(limit))
        return list(cursor)

    # ── 医疗影像元数据 ────────────────────────────────────────
    def save_image_metadata(self, elderly_id: int, image_type: str,
                            hdfs_path: str, tags: List[str] = None,
                            ai_report: str = None) -> Optional[str]:
        """
        保存医疗影像元数据（影像本体存储在 HDFS，MongoDB 仅存元数据）
        image_type: 'x-ray' | 'ct' | 'mri' | 'ultrasound' | 'ecg'
        """
        doc = {
            'elderly_id': elderly_id,
            'image_type': image_type,
            'hdfs_path': hdfs_path,          # HDFS 上的存储路径
            'tags': tags or [],
            'ai_report': ai_report,          # AI 辅助阅片结果（文本）
            'upload_time': datetime.now()
        }
        result = self._col('image_metadata').insert_one(doc)
        return str(result.inserted_id)

    def get_images_by_elderly(self, elderly_id: int) -> List[Dict]:
        """获取老人所有影像记录"""
        cursor = (self._col('image_metadata')
                  .find({'elderly_id': elderly_id}, {'_id': 0})
                  .sort('upload_time', -1))
        return list(cursor)

    # ── 爬虫文章存储 ──────────────────────────────────────────
    def save_crawl_article(self, title: str, content: str,
                           source: str, url: str,
                           category: str = None) -> Optional[str]:
        """保存爬虫采集的健康知识文章（全文）"""
        # 去重：同 URL 不重复插入
        existing = self._col('crawl_articles').find_one({'url': url})
        if existing:
            return str(existing['_id'])
        doc = {
            'title': title,
            'content': content,
            'source': source,
            'url': url,
            'category': category,
            'crawled_at': datetime.now()
        }
        result = self._col('crawl_articles').insert_one(doc)
        return str(result.inserted_id)

    def search_articles(self, keyword: str, category: str = None) -> List[Dict]:
        """检索健康知识文章"""
        self._col('crawl_articles').create_index(
            [('title', 'text'), ('content', 'text')])
        query = {'$text': {'$search': keyword}}
        if category:
            query['category'] = category
        cursor = (self._col('crawl_articles')
                  .find(query,
                        {'score': {'$meta': 'textScore'}, 'content': 0, '_id': 0})
                  .sort([('score', {'$meta': 'textScore'})])
                  .limit(20))
        return list(cursor)

    # ── 统计 ──────────────────────────────────────────────────
    def get_collection_stats(self) -> Dict[str, int]:
        """返回各集合的文档数量"""
        if self._db is None:
            return {}
        stats = {}
        for col_name in ['health_reports', 'medical_notes',
                         'device_logs', 'image_metadata', 'crawl_articles']:
            stats[col_name] = self._col(col_name).count_documents({})
        return stats


# ── 全局单例 ──────────────────────────────────────────────────
_mongo_manager: Optional[MongoManager] = None


def get_mongo() -> MongoManager:
    """获取 MongoManager 全局单例（懒加载）"""
    global _mongo_manager
    if _mongo_manager is None:
        _mongo_manager = MongoManager()
        _mongo_manager.connect()
    return _mongo_manager


def get_mongo_stats() -> Dict[str, Any]:
    """
    供 Flask API 调用的统计接口
    返回各集合的文档数量 + 连接状态
    """
    try:
        mongo = get_mongo()
        if mongo._db is None:
            return {'connected': False, 'collections': {}}
        return {
            'connected': True,
            'collections': mongo.get_collection_stats(),
        }
    except Exception as e:
        return {'connected': False, 'error': str(e), 'collections': {}}


# ─────────────────────────────────────────────────────────────────
# 演示入口（可直接运行此文件测试）
# ─────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    print('=' * 55)
    print('📦 MongoDB 非结构化数据存储演示')
    print('=' * 55)

    mongo = MongoManager()
    if not mongo.connect():
        print('\n💡 演示：MongoDB 连接失败，展示代码结构说明...')
        print("""
  ── 使用方式 ──────────────────────────────────────────
  from utils.mongo_utils import get_mongo

  mongo = get_mongo()

  # 保存体检报告
  doc_id = mongo.save_health_report(
      elderly_id=1,
      report={
          'report_date': '2025-06-01',
          'doctor': '李医生',
          'chief_complaint': '头晕、乏力3天',
          'lab_results': {'WBC': 6.5, 'HGB': 120},
          'diagnosis': ['高血压2级', '2型糖尿病'],
          'treatment_plan': '坚持服药，低盐低脂饮食'
      }
  )
  print('已保存体检报告 ID:', doc_id)

  # 查询某老人的报告
  reports = mongo.get_reports_by_elderly(elderly_id=1)

  # 全文检索笔记
  notes = mongo.search_notes('头晕 高血压')

  # IoT 日志归档
  mongo.save_device_log(
      device_id='BP-001',
      device_type='bp_monitor',
      elderly_id=1,
      raw_data={'systolic': 158, 'diastolic': 92, 'pulse': 76,
                'raw_hex': '0x9E 0x5C 0x4C', 'firmware': 'v2.1.3'}
  )
        """)
    else:
        # ── 测试体检报告 ──
        print('\n▶ 测试：保存体检报告...')
        rid = mongo.save_health_report(elderly_id=1, report={
            'report_date': '2025-06-01',
            'doctor': '李医生',
            'chief_complaint': '头晕、乏力3天，夜间睡眠差',
            'physical_exam': {
                'bp': '158/94 mmHg',
                'heart': '心音规律，律齐，无明显杂音',
                'lungs': '双肺呼吸音清，未闻及干湿啰音'
            },
            'lab_results': {
                'WBC': 6.5, 'HGB': 120, 'PLT': 198,
                'FBS': 8.2, 'HbA1c': 7.8
            },
            'diagnosis': ['高血压2级（高危）', '2型糖尿病'],
            'treatment_plan': '继续坚持服降压药，加强血糖监测，低盐低脂饮食',
            'follow_up': '2周后复查血压，1个月后复查血糖'
        })
        print(f'   体检报告 ID: {rid}')

        # ── 测试诊断笔记 ──
        print('\n▶ 测试：保存医生诊断笔记...')
        nid = mongo.save_medical_note(
            elderly_id=1,
            doctor_name='李医生',
            content='患者高血压控制不佳，建议调整氨氯地平剂量至10mg/d，'
                    '同时加强饮食管理，减少高盐高脂摄入。',
            tags=['高血压', '用药调整', '饮食干预']
        )
        print(f'   诊断笔记 ID: {nid}')

        # ── 测试IoT日志 ──
        print('\n▶ 测试：归档 IoT 设备日志...')
        lid = mongo.save_device_log(
            device_id='BP-001', device_type='bp_monitor',
            elderly_id=1,
            raw_data={
                'systolic': 158, 'diastolic': 92, 'pulse': 76,
                'irregular': False, 'battery': 85,
                'raw_hex': '0x9E 0x5C 0x4C',
                'firmware': 'v2.1.3', 'signal': 'stable'
            }
        )
        print(f'   IoT日志 ID: {lid}')

        # ── 统计 ──
        print('\n▶ 集合统计:')
        for col, cnt in mongo.get_collection_stats().items():
            print(f'   {col:<20}: {cnt} 条')

        mongo.close()
        print('\n🏁 MongoDB 演示完成！')
