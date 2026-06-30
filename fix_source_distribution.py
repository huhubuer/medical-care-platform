r"""
修复健康记录 source 分布 —— 让 hospital / wechat 来源有真实数据

    原来 init_db.py 只生成了 device 和 manual 两种来源，
    导致"数据库存储统计"页中"医院同步"和"小程序"为空。
    此脚本按真实分布重新分配已有记录的 source 字段。

运行方式：
    cd D:\code\实习实践\实践代码\medical-care-platform
    python fix_source_distribution.py
"""

import os
import random
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 生产数据库
db_path = os.path.join(BASE_DIR, 'instance', 'medical_care.db')
if not os.path.exists(db_path):
    # 开发数据库兜底
    db_path = os.path.join(BASE_DIR, 'instance', 'medical_care_dev.db')

if not os.path.exists(db_path):
    print('[ERROR] 找不到数据库文件，请检查 instance/ 目录')
    exit(1)

# 分布权重（总计 100）
DISTRIBUTION = {
    'device':   50,   # 50%
    'manual':   25,   # 25%
    'hospital': 15,   # 15%
    'wechat':   10,   # 10%
}

conn = sqlite3.connect(db_path)
cur = conn.cursor()

# 获取所有记录 ID
cur.execute('SELECT id FROM health_records')
all_ids = [row[0] for row in cur.fetchall()]
total = len(all_ids)
print(f'[INFO] 健康记录总数: {total}')

# 随机打乱
random.shuffle(all_ids)

# 按比例分配
start = 0
for source, pct in DISTRIBUTION.items():
    count = round(total * pct / 100.0)
    ids = all_ids[start:start + count]
    start += count

    if not ids:
        continue

    placeholders = ','.join('?' * len(ids))
    cur.execute(
        f'UPDATE health_records SET source = ? WHERE id IN ({placeholders})',
        [source] + ids
    )
    print(f'[INFO] source="{source}" → 更新了 {len(ids)} 条记录')

conn.commit()

# 验证
print('\n========== 验证结果 ==========')
for source in DISTRIBUTION:
    cur.execute('SELECT COUNT(*) FROM health_records WHERE source = ?', (source,))
    cnt = cur.fetchone()[0]
    pct = round(cnt / total * 100, 1) if total else 0
    print(f'  {source:<10} {cnt:>5} 条  ({pct}%)')

conn.close()
print('\n[DONE] source 分布修复完成，重启 Flask 后刷新即可看到效果')
