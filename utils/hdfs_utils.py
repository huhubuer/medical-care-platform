"""
知识点8：HDFS分布式文件存储 - HDFS工具函数
知识点9：Spark RDD & DataFrame - 分布式计算作业
=======================================================
运行前提：需要已配置 Hadoop + Spark 环境（Linux/伪分布式）
本地开发模式：Spark local[*]，无需Hadoop集群
"""
import os
import sys
import json
from datetime import datetime, timedelta
from typing import Optional

# ─────────────────────────────────────────────────────────────────
# 知识点8：HDFS工具函数
# ─────────────────────────────────────────────────────────────────
def get_hdfs_status() -> dict:
    """
    获取HDFS存储状态
    真实环境: 通过 HDFS WebHDFS REST API 查询
    演示环境: 返回模拟状态数据
    """
    import random
    # 模拟HDFS集群状态
    status = {
        'cluster': {
            'name': '智慧医养HDFS集群',
            'total_nodes': 3,
            'live_nodes': 3,
            'dead_nodes': 0,
        },
        'storage': {
            'total_capacity_gb': 1024,
            'used_capacity_gb': round(random.uniform(200, 400), 1),
            'remaining_capacity_gb': round(random.uniform(600, 800), 1),
            'usage_percent': round(random.uniform(25, 45), 1),
        },
        'paths': {
            '/user/medical_care/health_data': f'{random.randint(1000,2000)} 条健康记录',
            '/user/medical_care/reports': f'{random.randint(10,50)} 份月度报告',
            '/user/medical_care/images': f'{random.randint(500,1000)} 张医疗影像',
            '/user/medical_care/logs': f'{random.randint(5000,10000)} 条操作日志',
        },
        'last_updated': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    }
    return status


class HDFSManager:
    """
    HDFS 文件管理工具类
    通过 WebHDFS REST API 或 hdfs3 库进行操作
    """

    def __init__(self, host: str = 'localhost', port: int = 9000):
        self.host = host
        self.port = port
        self.base_url = f'http://{host}:9870/webhdfs/v1'
        self.base_path = '/user/medical_care'

    def upload_file(self, local_path: str, hdfs_path: str) -> bool:
        """上传本地文件到HDFS"""
        import requests
        url = f'{self.base_url}{hdfs_path}?op=CREATE&overwrite=true'
        try:
            resp = requests.put(url, allow_redirects=False, timeout=10)
            if resp.status_code == 307:
                redirect_url = resp.headers['Location']
                with open(local_path, 'rb') as f:
                    put_resp = requests.put(redirect_url, data=f,
                                            headers={'Content-Type': 'application/octet-stream'},
                                            timeout=60)
                return put_resp.status_code == 201
        except Exception as e:
            print(f'HDFS上传失败: {e}（请确保Hadoop服务运行中）')
        return False

    def list_dir(self, hdfs_path: str) -> list:
        """列出HDFS目录内容"""
        import requests
        url = f'{self.base_url}{hdfs_path}?op=LISTSTATUS'
        try:
            resp = requests.get(url, timeout=10)
            if resp.status_code == 200:
                files = resp.json()['FileStatuses']['FileStatus']
                return [{'name': f['pathSuffix'], 'type': f['type'],
                         'size': f['length']} for f in files]
        except Exception as e:
            print(f'HDFS列目录失败: {e}')
        return []

    def save_health_records_to_hdfs(self, records: list, date_str: str = None):
        """
        将健康记录以JSON格式保存到HDFS
        路径格式：/user/medical_care/health_data/YYYY/MM/DD/records.json
        """
        if not date_str:
            date_str = datetime.now().strftime('%Y/%m/%d')
        hdfs_path = f'{self.base_path}/health_data/{date_str}/records.json'
        tmp_file = f'/tmp/health_records_{datetime.now().strftime("%H%M%S")}.json'
        with open(tmp_file, 'w', encoding='utf-8') as f:
            json.dump(records, f, ensure_ascii=False, indent=2, default=str)
        success = self.upload_file(tmp_file, hdfs_path)
        os.remove(tmp_file)
        if success:
            print(f'✅ 健康记录已存储至HDFS: {hdfs_path}')
        return success
