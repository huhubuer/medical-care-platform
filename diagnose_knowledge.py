"""
诊断脚本：查看知识库中所有文章的分类和标题
输出到控制台，帮助定位冗余数据来源
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from app_factory import create_app
from models.models import KnowledgeArticle

app = create_app()
with app.app_context():
    articles = KnowledgeArticle.query.all()
    print(f"\n{'='*70}")
    print(f"知识库总文章数：{len(articles)}")
    print(f"{'='*70}")

    # 按分类统计
    from collections import Counter
    cat_counter = Counter(a.category for a in articles)
    source_counter = Counter(a.source for a in articles)

    print("\n📂 按分类统计：")
    for cat, cnt in cat_counter.most_common():
        print(f"  {cat}: {cnt}篇")

    print("\n📡 按来源统计：")
    for src, cnt in source_counter.most_common():
        print(f"  {src}: {cnt}篇")

    # 列出非正规分类的文章
    LEGIT = {'高血压', '糖尿病', '心脑血管', '老年保健', '中医养生', '营养饮食', '运动健身', '心理健康'}
    suspicious = [a for a in articles if a.category not in LEGIT]

    if suspicious:
        print(f"\n⚠️  非正规分类文章（{len(suspicious)}篇）：")
        for a in suspicious:
            print(f"  ID={a.id} | cat={a.category} | title={a.title[:50]} | source={a.source}")
    else:
        print("\n✅ 所有文章分类均为正规分类")

    # 列出所有文章详情
    print(f"\n{'='*70}")
    print("全部文章列表：")
    print(f"{'='*70}")
    for a in articles:
        print(f"  [{a.id}] {a.category:8s} | {a.title[:55]:55s} | {a.source}")
