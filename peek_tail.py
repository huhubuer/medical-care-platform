"""
看 3 篇文章的尾部冗余长啥样（人眼确认）
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from app_factory import create_app
from models.models import KnowledgeArticle

app = create_app()
with app.app_context():
    for aid in [25, 35, 31]:
        a = KnowledgeArticle.query.get(aid)
        print(f"\n{'='*70}")
        print(f"ID={a.id} | {a.category} | {a.title}")
        print(f"{'='*70}")
        lines = a.content.split('\n')
        # 打印最后 20 行
        for i, line in enumerate(lines[-20:], start=len(lines)-19):
            marker = "🔴" if any(k in line for k in ['相关文章', '相关推荐', '猜你喜欢', '延伸阅读']) else "  "
            print(f"  {marker} L{i:3d}: {line[:80]}")
