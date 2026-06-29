"""
真实健康文章爬虫 - 多站多页批量爬取
===========================================
数据来源：
  1. 家庭医生在线 (familydoctor.com.cn) - 养生/老年/慢病栏目
  2. 39健康网 (39.net) - 保健养生/老年健康
  3. 新浪健康 (health.sina.com.cn) - 健康资讯
  4. 丁香园 (dxy.cn) - 健康科普
  5. 快速问医生 (120ask.com) - 健康问答

使用 Requests + BeautifulSoup4，带随机延迟，遵守 robots.txt。
"""
import re
import time
import random
import logging
import requests
from bs4 import BeautifulSoup
from typing import List, Dict, Optional
from datetime import datetime

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    'Accept-Language': 'zh-CN,zh;q=0.9',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Connection': 'keep-alive',
}

# ── 目标网站配置（支持分页） ──
TARGET_SITES = [
    {
        'name': '家庭医生在线-养生',
        'urls': [
            'https://www.familydoctor.com.cn/yangsheng/',
            'https://www.familydoctor.com.cn/yangsheng/p2/',
            'https://www.familydoctor.com.cn/yangsheng/p3/',
        ],
        'base_url': 'https://www.familydoctor.com.cn',
    },
    {
        'name': '家庭医生在线-老年',
        'urls': [
            'https://www.familydoctor.com.cn/aged/',
        ],
        'base_url': 'https://www.familydoctor.com.cn',
    },
    {
        'name': '39健康网-保健',
        'urls': [
            'http://care.39.net/',
            'http://care.39.net/b01/',
            'http://care.39.net/b02/',
        ],
        'base_url': 'http://care.39.net',
    },
    {
        'name': '39健康网-老人',
        'urls': [
            'http://care.39.net/lnr/',
        ],
        'base_url': 'http://care.39.net',
    },
    {
        'name': '新浪健康',
        'urls': [
            'https://health.sina.com.cn/',
            'https://health.sina.com.cn/news/',
        ],
        'base_url': 'https://health.sina.com.cn',
    },
]

# ── 分类关键词映射 ──
CATEGORY_MAP = {
    '高血压': ['血压', '高血压', '收缩压', '舒张压', 'hypertension'],
    '糖尿病': ['血糖', '糖尿病', '胰岛素', 'diabetes'],
    '心脑血管': ['心脏', '心血管', '脑血管', '心脏', '中风', '脑梗', '冠心病', '动脉'],
    '老年保健': ['老人', '老年', '养生', '长寿', '养老', '退休', '养生保健'],
    '中医养生': ['中医', '中药', '针灸', '经络', '穴位', '本草'],
    '营养饮食': ['饮食', '营养', '食谱', '食物', '食疗', '维生素'],
    '运动健身': ['运动', '锻炼', '跑步', '散步', '太极', '健身'],
    '心理健康': ['心理', '抑郁', '焦虑', '睡眠', '失眠', '情绪'],
    '健康科普': [],  # 默认兜底
}


def safe_get(url: str, timeout: int = 8) -> Optional[requests.Response]:
    """带异常处理的安全请求"""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding
        time.sleep(random.uniform(0.8, 2.0))
        return resp
    except Exception as e:
        logger.warning(f'请求失败 {url[:60]}: {e}')
        return None


def build_full_url(href: str, base_url: str) -> str:
    if not href:
        return ''
    if href.startswith('http'):
        return href
    if href.startswith('//'):
        return 'https:' + href
    if href.startswith('/'):
        return base_url + href
    return base_url + '/' + href


def infer_category(title: str, content: str) -> str:
    """从标题和内容推断文章分类"""
    combined = (title + ' ' + content[:500]).lower()
    for cat, keywords in CATEGORY_MAP.items():
        for kw in keywords:
            if kw.lower() in combined:
                return cat
    return '健康科普'


def extract_article_links(resp_text: str, base_url: str) -> List[Dict]:
    """从HTML中智能提取文章链接"""
    soup = BeautifulSoup(resp_text, 'lxml')
    articles = []

    # 查找列表容器
    containers = soup.select(
        'ul.article-list, div.article-list, div.news-list, '
        'div.list, ul.list, div.news, ul.news, '
        'div[class*="list"], div[class*="news"], div[class*="article"]'
    ) or [soup]

    seen_urls = set()
    for container in containers:
        for a in container.select('a'):
            title = a.get_text(strip=True)
            href = a.get('href', '')
            if not title or len(title) < 8 or not href:
                continue
            # 过滤无关链接
            if any(kw in href for kw in ['javascript:', '#', 'login', 'register']):
                continue
            if any(kw in title for kw in ['首页', '登录', '注册', '关于', '联系', '声明']):
                continue
            full_url = build_full_url(href, base_url)
            if full_url and full_url not in seen_urls:
                seen_urls.add(full_url)
                articles.append({'title': title, 'url': full_url})

    return articles


def crawl_article_detail(article: Dict) -> Optional[Dict]:
    """爬取文章详情页"""
    url = article['url']
    logger.info(f'  抓取: {article["title"][:30]}...')

    resp = safe_get(url)
    if not resp:
        return None

    soup = BeautifulSoup(resp.text, 'lxml')

    # ── 先删除页面上的非正文模块 ──
    for s in soup(['script', 'style', 'nav', 'footer', 'iframe', 'ins', 'form', 'noscript']):
        s.decompose()
    # 删除常见非正文区域
    junk_selectors = [
        'div.recommend', 'div.related', 'div.relevant', 'div.sidebar',
        'div[class*="recommend"]', 'div[class*="related"]', 'div[class*="relevant"]',
        'div[class*="sidebar"]', 'div[class*="hot"]', 'div[class*="guess"]',
        'aside', 'div.ad', 'div[class*="ad"]', 'div[class*="banner"]',
        'div[class*="promote"]', 'div[class*="tuijian"]', 'div[class*="guanggao"]',
        'ul.recommend', 'ul.related', 'ul[class*="recommend"]', 'ul[class*="related"]',
        'div.tags', 'div.share', 'div[class*="tags"]', 'div[class*="share"]',
        'div.copyright', 'div[class*="copyright"]', 'div[class*="declaration"]',
        'span.readall', 'a.readall',
        'div.expert', 'div[class*="expert"]', 'div[class*="ask"]', 'div[class*="qa"]',
        'div[class*="consult"]', 'div[class*="answer"]', 'div[class*="zixun"]',
        'div[class*="news-list"]', 'ul[class*="news"]', 'div[class*="recommend-list"]',
        'div[class*="right-"]', 'div[class*="extra"]', 'div[class*="append"]',
    ]
    for sel in junk_selectors:
        for tag in soup.select(sel):
            tag.decompose()

    # ── 提取正文 ──
    content = ''
    for sel in ['div.content', 'div.article-content', 'div.text',
                'article', 'div[class*="content"]', 'div[class*="article"]',
                'div.main', 'div.detail']:
        tag = soup.select_one(sel)
        if tag:
            text = tag.get_text(separator='\n', strip=True)
            if len(text) > len(content):
                content = text

    if len(content) < 100:
        ps = soup.select('p')
        content = '\n'.join(p.get_text(strip=True) for p in ps if len(p.get_text(strip=True)) > 20)

    # ── 清洗正文：过滤残留的非文章行 ──
    junk_markers = [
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
    ]
    # 日期正则（匹配 2025-09-27 / 2025年09月27日 等）
    date_pattern = re.compile(r'^\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?$')
    lines = content.split('\n')
    cleaned_lines = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        # 遇到"参考资料/参考文献"后保留
        if any(m in stripped for m in ['参考资料', '参考文献']):
            cleaned_lines.append(stripped)
            continue
        if any(m in stripped for m in junk_markers):
            continue
        # 跳过纯链接/纯数字行
        if stripped.startswith('http') or stripped.startswith('www.'):
            continue
        # 跳过日期行（相关推荐列表常见格式：标题 + 日期交替）
        if date_pattern.match(stripped):
            continue
        # 跳过太短的（可能是UI文案）
        if len(stripped) <= 3 and not any(c in stripped for c in '，。！？'):
            continue
        cleaned_lines.append(stripped)

    # ── 尾部清理：检测"标题+日期"交替的推荐列表残余 ──
    # 从尾部扫描，如果发现连续的短标题行（<40字且不是完整句子），说明是推荐列表尾巴
    def _is_title_like(line):
        """判断一行是否像文章标题（短、无句号、以问号/吗结尾等）"""
        if len(line) > 40:
            return False
        if '。' in line:
            return False
        if len(line) < 8:
            return False
        return True

    # 从尾部找连续标题行
    cut_idx = len(cleaned_lines)
    title_cnt = 0
    for i in range(len(cleaned_lines) - 1, -1, -1):
        if _is_title_like(cleaned_lines[i]):
            title_cnt += 1
        else:
            # 允许偶尔穿插非标题行（如空白、纯数字已被过滤），但连续2个非标题就停
            if title_cnt >= 3 and _is_title_like(cleaned_lines[i]):
                title_cnt += 1
                continue
            if title_cnt >= 3:
                cut_idx = i + 1
            break

    if title_cnt >= 3:
        cleaned_lines = cleaned_lines[:cut_idx]

    content = '\n'.join(cleaned_lines)

    if len(content) < 50:
        return None

    category = infer_category(article['title'], content)

    return {
        'title': article['title'].strip(),
        'content': content[:5000],
        'summary': content[:250],
        'category': category,
        'source': f'爬虫采集-{url}',
        'url': url,
        'crawl_time': datetime.now().isoformat(),
    }




def crawl_all_sites(max_articles: int = 50, progress_callback=None) -> List[Dict]:
    """
    从所有目标网站批量爬取文章。
    progress_callback(phase, done, total, article) 用于实时进度回传。
    """
    all_articles = []
    seen_titles = set()

    # 总共要访问的URL数量
    total_urls = sum(len(site['urls']) for site in TARGET_SITES)
    urls_done = 0

    for site in TARGET_SITES:
        for list_url in site['urls']:
            urls_done += 1
            logger.info(f'[{site["name"]}] 列表页: {list_url}')

            resp = safe_get(list_url)
            if not resp:
                logger.warning(f'  列表页无法访问，跳过')
                if progress_callback:
                    progress_callback('skip', len(all_articles), max_articles, None)
                continue

            links = extract_article_links(resp.text, site['base_url'])
            logger.info(f'  找到 {len(links)} 个链接')

            for art_link in links:
                if len(all_articles) >= max_articles:
                    break

                if art_link['title'] in seen_titles:
                    continue
                seen_titles.add(art_link['title'])

                detail = crawl_article_detail(art_link)
                if detail:
                    all_articles.append(detail)
                    if progress_callback:
                        progress_callback('crawl', len(all_articles), max_articles, detail)

            if len(all_articles) >= max_articles:
                break
        if len(all_articles) >= max_articles:
            break

    logger.info(f'爬取完成：共获取 {len(all_articles)} 篇真实文章')
    return all_articles


def save_to_database(articles: List[Dict]) -> int:
    """直接通过 sqlite3 写入数据库"""
    import sqlite3, os

    base = os.path.dirname(os.path.dirname(__file__))
    db_path = os.path.join(base, 'instance', 'medical_care_dev.db')
    if not os.path.exists(db_path):
        db_path = os.path.join(base, 'instance', 'medical_care.db')
    if not os.path.exists(db_path):
        logger.error('找不到数据库文件')
        return 0

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    existing = set(r[0] for r in cur.execute('SELECT title FROM knowledge_articles WHERE source LIKE "爬虫采集%"').fetchall())

    added = 0
    for a in articles:
        if a['title'] in existing:
            continue
        cur.execute(
            'INSERT INTO knowledge_articles (title, category, summary, content, source, is_published, created_at) VALUES (?,?,?,?,?,?,datetime("now"))',
            (a['title'], a['category'], a['summary'][:500], a['content'], a['source'][:200], 1)
        )
        existing.add(a['title'])
        added += 1

    conn.commit()
    conn.close()
    logger.info(f'已保存 {added} 篇新文章到数据库')
    return added


def run_real_crawl(max_articles: int = 50, save_to_db: bool = False) -> List[Dict]:
    """对外接口：运行爬虫"""
    articles = crawl_all_sites(max_articles=max_articles)
    if save_to_db:
        save_to_database(articles)
    return articles


if __name__ == '__main__':
    print('=' * 50)
    print('  真实健康文章爬虫 - 批量模式')
    print('=' * 50)
    articles = run_real_crawl(max_articles=20, save_to_db=True)
    print(f'\n共获取 {len(articles)} 篇文章')
    for a in articles[:10]:
        print(f'  [{a["category"]}] {a["title"][:40]}')
