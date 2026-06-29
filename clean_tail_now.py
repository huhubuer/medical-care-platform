"""
清理知识库冗余：复用同伴 1c6fc77 的爬虫清洗策略，对存量文章做一次性 in-place 清洗

策略：逐行复用 data_collection/real_crawler.py 的 junk_markers + 日期正则 + 尾部配对扫描
"""
import sys, os, json, re
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))

from app_factory import create_app
from models.models import KnowledgeArticle, db

app = create_app()

# 复用同伴 real_crawler.py 的 junk_markers + 我们观察到的额外分界
JUNK_MARKERS = [
    '相关文章', '相关推荐', '推荐阅读', '猜你喜欢', '精彩推荐',
    '热门文章', '热门推荐', '最新文章', '最新资讯', '为您推荐', '大家在看',
    '延伸阅读', '你可能喜欢', '更多推荐', '广告', '推广',
    '医院推荐', '医生推荐', '专家推荐', '专家答疑', '专家在线', '专家咨询',
    '在线咨询', '在线问诊', '在线问答', '在线答疑',
    '预约挂号', '咨询电话', '免费咨询', '立即咨询',
    '上一篇：', '下一篇：', '下一篇', '上一篇',
    '相关新闻', '热点新闻', '今日热文',
    '声明：', '免责声明', '版权声明',
    'Copyright', '版权所有',
    '分享到', '转发', '收藏',
    '阅读全文', '展开全文',
    '【推荐】', '（推荐）',
    '相关问答', '相关专题',
    '问：',  # 问答残留开头
    # 额外补充分界
    '合作医生', '为您推荐文章', '猜你感兴趣', '本类热门', '本类推荐',
    '同类推荐', '猜你在找', '相关医院', '相关标签', '精彩阅读', '看完点个赞',
    '热门医院', '推荐文章', '热门问答', '相关机构', '推荐医院',
    '相关医生', '推荐医生', '互联网医院', '互联网', '相关品牌',
    '相关疾病', '医药资讯', '健康科普', '相关症状', '相关检查', '相关治疗',
    '相关药品', '相关用药', '相关保健', '相关养生', '相关营养',
]

DATE_PATTERN = re.compile(r'^\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?$')


def is_title_like(line: str) -> bool:
    if len(line) > 50:
        return False
    if '。' in line:
        return False
    if len(line) < 6:
        return False
    return True


def clean_one(content: str) -> tuple:
    """复用同伴的爬虫清洗策略:逐行过滤 + 尾部短标题配对扫描"""
    if not content:
        return content, False
    original = content
    lines = content.split('\n')

    # ── 阶段 1: 逐行过滤(与同伴策略完全一致) ──
    cleaned_lines = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if any(m in stripped for m in ['参考资料', '参考文献']):
            cleaned_lines.append(stripped)
            continue
        if any(m in stripped for m in JUNK_MARKERS):
            continue
        if stripped.startswith('http') or stripped.startswith('www.'):
            continue
        if DATE_PATTERN.match(stripped):
            continue
        if len(stripped) <= 3 and not any(c in stripped for c in '，。！？'):
            continue
        cleaned_lines.append(stripped)

    # ── 阶段 2: 尾部「短标题+日期」配对扫描(同伴策略) ──
    cut_idx = len(cleaned_lines)
    title_cnt = 0
    for i in range(len(cleaned_lines) - 1, -1, -1):
        if is_title_like(cleaned_lines[i]):
            title_cnt += 1
        else:
            if title_cnt >= 3 and is_title_like(cleaned_lines[i]):
                title_cnt += 1
                continue
            if title_cnt >= 3:
                cut_idx = i + 1
            break

    if title_cnt >= 3:
        cleaned_lines = cleaned_lines[:cut_idx]

    # ── 阶段 3: 整段「短标题连续堆」扫描(无日期要求) ──
    # 一些医院广告堆/排行堆/榜单堆,无日期伴随,但 5+ 短标题连排
    # 在文末 50 行(非空)中,从尾部找连续 5+ 短标题行,整组砍
    nonempty = [(i, l.strip()) for i, l in enumerate(cleaned_lines) if l.strip()]
    if len(nonempty) >= 5:
        tail_n = 50
        start = max(0, len(nonempty) - tail_n)
        tail = nonempty[start:]
        # 从尾找连续短标题
        cnt = 0
        first_idx = None
        for j in range(len(tail) - 1, -1, -1):
            line = tail[j][1]
            if is_title_like(line):
                cnt += 1
                first_idx = tail[j][0]
            else:
                break
        if cnt >= 5:
            cleaned_lines = cleaned_lines[:first_idx]
        else:
            # 如果阶段 2 砍过一次,这里再尝试:把整段短标题找出来
            # 在 cleaned_lines 全文里找"短标题+非短标题"的分界
            # 从尾部找连续 5+ 短标题
            cnt2 = 0
            first_idx2 = None
            for j in range(len(nonempty) - 1, -1, -1):
                line = nonempty[j][1]
                if is_title_like(line):
                    cnt2 += 1
                    first_idx2 = nonempty[j][0]
                else:
                    break
            if cnt2 >= 5:
                cleaned_lines = cleaned_lines[:first_idx2]

    cleaned = '\n'.join(cleaned_lines)
    return cleaned, (cleaned != original)


def main():
    with app.app_context():
        articles = KnowledgeArticle.query.order_by(KnowledgeArticle.id).all()
        print(f"{'='*70}")
        print(f"开始清洗 {len(articles)} 篇文章（复用同伴爬虫清洗策略）")
        print(f"{'='*70}\n")

        # ── 备份 ──
        instance_dir = os.path.join(os.path.dirname(__file__), 'instance')
        os.makedirs(instance_dir, exist_ok=True)
        backup_path = os.path.join(
            instance_dir,
            f'kb_backup_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
        )
        backup = []
        for a in articles:
            backup.append({
                'id': a.id,
                'title': a.title,
                'content': a.content,
                'category': a.category,
            })
        with open(backup_path, 'w', encoding='utf-8') as f:
            json.dump(backup, f, ensure_ascii=False, indent=2)
        print(f"📦 原文已备份到: {backup_path}\n")

        # ── 清洗 ──
        cleaned_count = 0
        for a in articles:
            new_content, changed = clean_one(a.content)
            if changed:
                old_len = len(a.content) if a.content else 0
                new_len = len(new_content)
                a.content = new_content
                cleaned_count += 1
                print(f"  ✅ ID={a.id:3d} | {a.category:6s} | {a.title[:30]:30s} | {old_len:5d}→{new_len:5d} (-{old_len-new_len}字)")

        # ── 提交 ──
        if cleaned_count > 0:
            db.session.commit()
            print(f"\n💾 已写入数据库（{cleaned_count} 篇已清洗）\n")
        else:
            print("\n✅ 没有需要清洗的文章\n")

        # ── 复查 ──
        print(f"{'='*70}")
        print("复查清洗结果：")
        print(f"{'='*70}\n")
        still_bad = 0
        for a in articles:
            if not a.content:
                continue
            if any(m in a.content for m in JUNK_MARKERS[:15]):
                still_bad += 1
                print(f"  ⚠️  ID={a.id} 仍含 junk: {a.title}")
        if still_bad == 0:
            print("  ✅ 全部文章正文已干净")
        else:
            print(f"  ⚠️  仍有 {still_bad} 篇文章未完全清洗干净")


if __name__ == '__main__':
    main()
