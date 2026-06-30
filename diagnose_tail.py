"""
诊断知识库冗余：扫描每篇文章正文尾部，找出含有「推荐列表特征」的文章
特征：尾部连续多行短标题（<40字，无句号，8字以上）
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from app_factory import create_app
from models.models import KnowledgeArticle

app = create_app()
with app.app_context():
    articles = KnowledgeArticle.query.order_by(KnowledgeArticle.id).all()
    print(f"\n{'='*70}")
    print(f"扫描 {len(articles)} 篇文章的正文尾部")
    print(f"{'='*70}\n")

    def is_title_like(line):
        if len(line) > 40: return False
        if '。' in line: return False
        if len(line) < 8: return False
        return True

    RED_FLAGS = ['相关推荐', '延伸阅读', '猜你喜欢', '精彩推荐',
                 '相关文章', '推荐阅读', '看过本文的人还看过',
                 '特别推荐', '为您推荐', '热门推荐', '友情链接']

    problem_count = 0
    for a in articles:
        if not a.content:
            continue
        lines = a.content.split('\n')
        # 取尾部 30 行
        tail = [l.strip() for l in lines[-30:] if l.strip()]

        # 检测 1: 尾部是否有"相关文章"等关键字
        has_kw = any(kw in a.content for kw in RED_FLAGS)
        # 检测 2: 尾部连续标题行
        title_run = 0
        for line in reversed(tail):
            if is_title_like(line):
                title_run += 1
            else:
                break
        tail_has_titles = title_run >= 3

        if has_kw or tail_has_titles:
            problem_count += 1
            print(f"🔴 ID={a.id} | {a.category} | {a.title[:40]}")
            if has_kw:
                print(f"   包含关键字: {[k for k in RED_FLAGS if k in a.content]}")
            if tail_has_titles:
                print(f"   尾部 {title_run} 行标题行:")
                for t in tail[:title_run]:
                    print(f"      • {t[:50]}")
            print()

    if problem_count == 0:
        print("✅ 所有文章正文都干净，没有发现冗余")
    else:
        print(f"{'='*70}")
        print(f"⚠️  共 {problem_count}/{len(articles)} 篇文章有尾部冗余")
        print(f"{'='*70}")
