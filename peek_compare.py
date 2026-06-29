"""
抽样对比：1 篇文章清洗前 vs 清洗后 的尾部 30 行
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from app_factory import create_app
from models.models import KnowledgeArticle
from clean_tail_now import clean_one

app = create_app()
with app.app_context():
    for aid in [25, 35, 50]:
        a = KnowledgeArticle.query.get(aid)
        new_content, changed = clean_one(a.content)
        if not changed:
            continue
        print(f"\n{'='*70}")
        print(f"ID={a.id} | {a.title}")
        print(f"{'='*70}")
        print(f"\n--- 清洗前 尾部 15 行 ---")
        for i, line in enumerate(a.content.split('\n')[-15:], start=len(a.content.split('\n'))-14):
            marker = "🔴" if any(k in line for k in ['相关文章','相关推荐','猜你喜欢','延伸阅读']) else "  "
            print(f"  {marker} L{i:3d}: {line[:60]}")
        print(f"\n--- 清洗后 尾部 15 行 ---")
        for i, line in enumerate(new_content.split('\n')[-15:], start=len(new_content.split('\n'))-14):
            print(f"     L{i:3d}: {line[:60]}")
