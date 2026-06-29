"""批量抓取真实健康文章 - 写入数据库
栏目源（已验证 200 OK）：
  家庭医生：yangsheng/zy/yinshi/tangniaobing/xinli
  39健康：  tnb/oldman/food/care/ys
"""
import requests, time, random, os, sqlite3
from bs4 import BeautifulSoup

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    'Accept-Language': 'zh-CN,zh;q=0.9',
}
TARGET_LISTS = [
    ('https://www.familydoctor.com.cn/yangsheng/', 'https://www.familydoctor.com.cn', '健康科普'),
    ('https://www.familydoctor.com.cn/yangsheng/p2/', 'https://www.familydoctor.com.cn', '健康科普'),
    ('https://www.familydoctor.com.cn/yangsheng/p3/', 'https://www.familydoctor.com.cn', '健康科普'),
    ('https://www.familydoctor.com.cn/zy/', 'https://www.familydoctor.com.cn', '中医养生'),
    ('https://www.familydoctor.com.cn/yinshi/', 'https://www.familydoctor.com.cn', '营养饮食'),
    ('https://www.familydoctor.com.cn/tangniaobing/', 'https://www.familydoctor.com.cn', '糖尿病'),
    ('https://www.familydoctor.com.cn/xinli/', 'https://www.familydoctor.com.cn', '心理健康'),
    ('http://tnb.39.net/', 'http://tnb.39.net', '糖尿病'),
    ('http://care.39.net/ys/dzs', 'http://care.39.net', '中医养生'),
    ('http://food.39.net/', 'http://food.39.net', '营养饮食'),
    ('http://oldman.39.net/', 'http://oldman.39.net', '老年保健'),
]
JUNK_SEL = ['script', 'style', 'nav', 'footer', 'iframe', 'ins', 'form', 'noscript',
    'div.recommend', 'div.related', 'div.sidebar', 'div[class*=ad]', 'div[class*=banner]',
    'aside', 'div.tags', 'div.share', 'div.copyright', 'div[class*=expert]',
    'div[class*=ask]', 'div[class*=zixun]', 'div[class*=recommend]',
    'div[class*=related]', 'div[class*=hot]', 'div[class*=guess]',
    'div[class*=right-]', 'div[class*=append]', 'div[class*=extra]']
JUNK_MARK = ['相关文章', '相关推荐', '推荐阅读', '猜你喜欢', '精彩推荐', '热门文章',
    '为您推荐', '大家在看', '延伸阅读', '你可能喜欢', '更多推荐',
    '医院推荐', '医生推荐', '专家推荐', '专家答疑', '专家在线', '专家咨询',
    '在线咨询', '在线问诊', '在线问答', '在线答疑', '预约挂号', '咨询电话', '免费咨询',
    '上一篇：', '下一篇：', '上一篇', '下一篇', '相关新闻', '热点新闻',
    '声明：', '免责声明', '版权声明', 'Copyright', '版权所有',
    '分享到', '转发', '收藏', '阅读全文', '展开全文', '【推荐】',
    '相关问答', '相关专题', '问：']


def safe_get(url, timeout=10):
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout)
        r.raise_for_status()
        r.encoding = r.apparent_encoding
        time.sleep(random.uniform(0.6, 1.5))
        return r
    except Exception as e:
        print(f'  请求失败 {url[:50]}: {type(e).__name__}: {str(e)[:50]}')
        return None


def clean_text(content):
    lines = content.split('\n')
    cleaned = []
    for line in lines:
        s = line.strip()
        if not s or s.startswith('http') or s.startswith('www.'):
            continue
        if any(m in s for m in JUNK_MARK):
            continue
        if len(s) <= 3 and not any(c in s for c in '，。！？'):
            continue
        cleaned.append(s)
    return '\n'.join(cleaned)


def extract_article_text(html):
    soup = BeautifulSoup(html, 'lxml')
    for s in soup(JUNK_SEL):
        s.decompose()
    content = ''
    for sel in ['div.content', 'div.article-content', 'article',
                'div[class*=content]', 'div[class*=article]',
                'div.main', 'div.detail', 'div.text']:
        tag = soup.select_one(sel)
        if tag:
            text = tag.get_text(separator='\n', strip=True)
            if len(text) > len(content):
                content = text
    if len(content) < 100:
        ps = soup.select('p')
        content = '\n'.join(p.get_text(strip=True) for p in ps
                            if len(p.get_text(strip=True)) > 20)
    return clean_text(content)


def find_articles_in_list(html, base_url, max_n=10):
    soup = BeautifulSoup(html, 'lxml')
    seen = set()
    arts = []
    for a in soup.select('a'):
        t = a.get_text(strip=True)
        href = a.get('href', '')
        if not t or not href or len(t) < 8 or len(t) > 60:
            continue
        if any(kw in href for kw in ['javascript:', '#', 'login', 'register']):
            continue
        if any(kw in t for kw in ['首页', '登录', '注册', '关于', '联系']):
            continue
        if '/a/' not in href and '.html' not in href:
            continue
        if href.startswith('//'):
            full = 'https:' + href
        elif href.startswith('/'):
            full = base_url.rstrip('/') + href
        elif href.startswith('http'):
            full = href
        else:
            full = base_url.rstrip('/') + '/' + href
        if t in seen:
            continue
        seen.add(t)
        arts.append({'title': t, 'url': full})
        if len(arts) >= max_n:
            break
    return arts


def main():
    db_paths = [os.path.join('instance', 'medical_care_dev.db'),
                os.path.join('instance', 'medical_care.db')]
    db_path = None
    for p in db_paths:
        if os.path.exists(p):
            db_path = p
            break
    if not db_path:
        print('找不到数据库文件')
        return
    print(f'数据库: {db_path}')
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    existing = set(r[0] for r in
                   cur.execute('SELECT title FROM knowledge_articles').fetchall())
    print(f'当前已有: {len(existing)} 篇')

    crawled = 0
    target_total = 20

    for list_url, base_url, cat in TARGET_LISTS:
        if crawled >= target_total:
            break
        src_name = list_url.split('//')[1].split('/')[0] + list_url.split('//')[1].split('/')[-1].rstrip('/')
        print(f'\n[{src_name}] {list_url}')
        r = safe_get(list_url)
        if not r:
            continue
        links = find_articles_in_list(r.text, base_url, max_n=8)
        print(f'  找到 {len(links)} 个候选')
        for art in links:
            if crawled >= target_total:
                break
            if art['title'] in existing:
                continue
            dr = safe_get(art['url'])
            if not dr:
                continue
            content = extract_article_text(dr.text)
            if len(content) < 200:
                print(f'  ✗ {art["title"][:30]}  正文太短 ({len(content)})')
                continue
            title = art['title'].strip()
            if title in existing:
                continue
            summary = content[:250].replace('\n', ' ')
            try:
                cur.execute(
                    'INSERT INTO knowledge_articles '
                    '(title, category, summary, content, source, '
                    'is_published, created_at) '
                    'VALUES (?,?,?,?,?,?,datetime("now"))',
                    (title, cat, summary, content[:5000],
                     f'爬虫采集-{art["url"]}', 1)
                )
                existing.add(title)
                crawled += 1
                print(f'  ✓ [{crawled:2d}] [{cat:6s}] {title[:30]}  ({len(content)}字)')
            except Exception as e:
                print(f'  ✗ 插入失败: {e}')

    conn.commit()
    total = cur.execute('SELECT COUNT(*) FROM knowledge_articles').fetchone()[0]
    fake = cur.execute(
        "SELECT COUNT(*) FROM knowledge_articles WHERE source = '爬虫采集-健康网'"
    ).fetchone()[0]
    real = total - fake
    print(f'\n=== 完成 ===')
    print(f'本次新爬: {crawled} 篇')
    print(f'数据库总数: {total} 篇')
    print(f'  真实 (含URL): {real}')
    print(f'  假 (打标签):  {fake}')
    conn.close()


if __name__ == '__main__':
    main()
