"""
dry-run 模式：只看不写,打印每篇的清洗前后对比
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from app_factory import create_app
from models.models import KnowledgeArticle

# 直接复用 clean_tail_now 里的 clean_one
from clean_tail_now import clean_one, BOUNDARY_KEYWORDS

app = create_app()
with app.app_context():
    articles = KnowledgeArticle.query.order_by(KnowledgeArticle.id).all()
    print(f"Dry-run: 看 {len(articles)} 篇清洗后的对比\n")
    print(f"{'='*70}\n")

    change_count = 0
    for a in articles:
        new_content, changed = clean_one(a.content)
        if changed:
            change_count += 1
            old_lines = a.content.count('\n') + 1
            new_lines = new_content.count('\n') + 1
            print(f"🔧 ID={a.id:3d} | {a.category:6s} | {a.title[:30]}")
            print(f"   行数: {old_lines} → {new_lines}")
            print(f"   字数: {len(a.content)} → {len(new_content)} (-{len(a.content)-len(new_content)})\n")

    print(f"{'='*70}")
    print(f"将清洗: {change_count} 篇")
