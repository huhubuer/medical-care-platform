"""
清理虚假知识库:删除 48 条手写假数据(ID 1-48) + 2 条编码乱码(ID 67-68)
保留 18 条真爬取(ID 49-66)

判定规则:
  手写假数据 = source == '爬虫采集-健康网' (无 URL) AND content < 200 字
  编码乱码   = 标题含 UTF-8 乱码字节 (å ä¸ æ 等)

执行顺序:
  1. 备份当前完整库(全字段)到 instance/kb_full_backup_<时间戳>.json
  2. 从 knowledge_articles 表删除假数据 + 乱码
  3. 提交,复查库内剩余文章
"""
import os, sys, json, sqlite3, re
from datetime import datetime

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(PROJECT_DIR, 'instance', 'medical_care_dev.db')
INSTANCE_DIR = os.path.join(PROJECT_DIR, 'instance')


def is_fake_article(source: str, content: str) -> bool:
    """手写假数据:source 是 '爬虫采集-健康网'(没具体 URL)+ content < 200 字"""
    return source == '爬虫采集-健康网' and len(content or '') < 200


def is_mangled_title(title: str) -> bool:
    """UTF-8 编码乱码:标题里大量非中文/非 ASCII 字符(从 latin-1 误读 UTF-8 的典型特征)"""
    if not title:
        return False
    try:
        title.encode('ascii')
        return False  # 纯 ASCII 不会乱码
    except UnicodeEncodeError:
        pass
    # 乱码特征:含 å ä¸ æ ç­‰字节
    if re.search(r'å|ä¸|æ|ç­|è´|ä¹|é¢', title):
        return True
    # 兜底:非中文/非 ASCII 的字符占比 > 30%
    weird = [c for c in title if not (0x4e00 <= ord(c) <= 0x9fff) and not c.isascii()]
    return len(weird) > len(title) * 0.3


def main():
    assert os.path.exists(DB_PATH), f'数据库不存在:{DB_PATH}'

    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row

    # 1) 备份
    cur = con.cursor()
    cur.execute("SELECT * FROM knowledge_articles ORDER BY id")
    cols = [d[0] for d in cur.description]
    all_rows = [dict(zip(cols, row)) for row in cur.fetchall()]
    backup_path = os.path.join(INSTANCE_DIR, f'kb_full_backup_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json')
    backup = {
        'backup_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'note': '删除 48 条手写假数据 + 2 条编码乱码前的全量备份',
        'total_before': len(all_rows),
        'articles': all_rows,
    }
    with open(backup_path, 'w', encoding='utf-8') as f:
        json.dump(backup, f, ensure_ascii=False, indent=2)
    print(f'📦 已备份 {len(all_rows)} 条到:{backup_path}\n')

    # 2) 分类
    fake_ids, mangled_ids, keep_ids = [], [], []
    for r in all_rows:
        if is_fake_article(r['source'] or '', r['content'] or ''):
            fake_ids.append(r['id'])
        elif is_mangled_title(r['title'] or ''):
            mangled_ids.append(r['id'])
        else:
            keep_ids.append(r['id'])

    delete_ids = sorted(fake_ids + mangled_ids)
    print(f'🔍 判定结果:')
    print(f'  ❌ 假数据(手写模板):{len(fake_ids)} 条')
    print(f'  ❌ 编码乱码:{len(mangled_ids)} 条')
    print(f'  ❌ 共删:{len(delete_ids)} 条(ID = {delete_ids[:5]}...{delete_ids[-5:] if len(delete_ids)>5 else ""})')
    print(f'  ✅ 保留真爬取:{len(keep_ids)} 条(ID = {keep_ids})')
    print()

    if not delete_ids:
        print('没有需要删除的,退出')
        return

    # 3) 删除
    placeholders = ','.join('?' for _ in delete_ids)
    cur.execute(f"DELETE FROM knowledge_articles WHERE id IN ({placeholders})", delete_ids)
    deleted = cur.rowcount
    con.commit()
    print(f'🗑️  已删除 {deleted} 条\n')

    # 4) 复查
    cur.execute("SELECT count(*) FROM knowledge_articles")
    new_total = cur.fetchone()[0]
    print(f'📊 库内现余:{new_total} 条')

    cur.execute("SELECT id, title, length(content) FROM knowledge_articles ORDER BY id")
    for r in cur.fetchall():
        print(f'  ID={r[0]:3d} | {r[2]:>5}字 | {r[1][:30]}')

    con.close()
    print(f'\n✅ 清理完成!备份在:{backup_path}')


if __name__ == '__main__':
    main()
