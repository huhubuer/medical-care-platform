#!/usr/bin/env python3
"""
独立测试脚本：验证真实爬虫能爬取文章并存入SQLite数据库
不依赖完整Flask环境，直接操作数据库
"""
import sys
import os
import sqlite3

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data_collection.real_crawler import run_real_crawl

# 运行真实爬虫（不存数据库，先看爬到什么）
print('=== 开始爬取真实健康文章 ===\n')
articles = run_real_crawl(max_articles=6, save_to_db=False)

print(f'\n=== 爬取完成，共获取 {len(articles)} 篇文章 ===\n')

if not articles:
    print('未爬取到文章，请检查网络连接和目标网站可访问性。')
    sys.exit(1)

# 手动存入SQLite数据库（不依赖Flask）
db_path = os.path.join(os.path.dirname(__file__), 'instance', 'medical_care_dev.db')
os.makedirs(os.path.dirname(db_path), exist_ok=True)

print(f'正在存入数据库: {db_path}')
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# 创建表（如果不存在）
cursor.execute('''
CREATE TABLE IF NOT EXISTS knowledge_article (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    category TEXT,
    summary TEXT,
    content TEXT,
    source TEXT,
    is_published BOOLEAN DEFAULT 1,
    view_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
''')

# 存入文章
new_count = 0
for art in articles:
    # 检查是否已存在
    cursor.execute('SELECT id FROM knowledge_article WHERE title = ?', (art['title'],))
    if cursor.fetchone():
        print(f'  跳过（已存在）: {art["title"][:40]}')
        continue

    cursor.execute('''
    INSERT INTO knowledge_article (title, category, summary, content, source, is_published)
    VALUES (?, ?, ?, ?, ?, 1)
    ''', (
        art['title'],
        art['category'],
        art.get('summary', ''),
        art['content'],
        art['source']
    ))
    new_count += 1
    print(f'  ✓ 已存入: [{art["category"]}] {art["title"][:40]}')

conn.commit()

# 统计
cursor.execute('SELECT COUNT(*) FROM knowledge_article')
total = cursor.fetchone()[0]
cursor.execute('SELECT COUNT(*) FROM knowledge_article WHERE source LIKE "爬虫采集%"')
crawled = cursor.fetchone()[0]
conn.close()

print(f'\n=== 数据库统计 ===')
print(f'知识库总文章数: {total}')
print(f'爬虫采集文章数: {crawled}')
print(f'本次新增: {new_count} 篇')
print(f'\n数据库位置: {db_path}')
print('启动Flask应用后访问 /knowledge 即可查看！')
