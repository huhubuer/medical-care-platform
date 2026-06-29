"""
清理知识库冗余文章：
删除所有 source='平台编辑' 的占位假文章（24篇编号重复的编撰内容）
保留 source 以 '爬虫采集' 开头的真实爬取文章（20篇）
"""
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), 'instance', 'medical_care_dev.db')

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

# 1. 确认当前状态
cur.execute("SELECT count(*), source FROM knowledge_articles GROUP BY source")
print("当前数据：")
for cnt, src in cur.fetchall():
    print(f"  {src}: {cnt}篇")

# 2. 删除平台编辑的假文章
cur.execute("DELETE FROM knowledge_articles WHERE source = '平台编辑'")
conn.commit()
deleted = cur.rowcount
print(f"\n✅ 已删除 {deleted} 篇编撰占位文章")

# 3. 确认结果
cur.execute("SELECT count(*) FROM knowledge_articles")
remaining = cur.fetchone()[0]
print(f"📊 剩余文章：{remaining} 篇\n")

cur.execute("SELECT category, count(*) FROM knowledge_articles GROUP BY category ORDER BY count(*) DESC")
for cat, cnt in cur.fetchall():
    print(f"  {cat}: {cnt}篇")

conn.close()
print("\n🎉 清理完成！重启 Flask 即可看到效果")
