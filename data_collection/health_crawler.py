"""
知识点3：Python数据采集 - Requests + BeautifulSoup4 爬虫
===========================================================
功能：采集公开健康资讯网站的老年健康文章，存入知识库
目标：模拟采集健康中国、医学百科等公开平台内容
注意：实际使用请遵守目标网站robots.txt规则
"""
import time
import logging
import random
import requests
from bs4 import BeautifulSoup
from typing import Optional, List, Dict
from datetime import datetime

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)


# ─── 公共配置 ────────────────────────────────────────────────────
DEFAULT_HEADERS = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/125.0.0.0 Safari/537.36'
    ),
    'Accept-Language': 'zh-CN,zh;q=0.9',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
}
REQUEST_TIMEOUT = 10
MAX_RETRY = 3
DELAY_RANGE = (1.0, 3.0)   # 随机延迟范围（礼貌爬取）


# ─────────────────────────────────────────────────────────────────
# 工具函数
# ─────────────────────────────────────────────────────────────────
def safe_get(url: str, headers: dict = None, retry: int = MAX_RETRY,
             timeout: int = REQUEST_TIMEOUT) -> Optional[requests.Response]:
    """
    带重试机制的安全请求函数
    - 自动添加随机延迟，降低被封风险
    - 最多重试 retry 次
    """
    _headers = headers or DEFAULT_HEADERS
    for attempt in range(1, retry + 1):
        try:
            resp = requests.get(url, headers=_headers, timeout=timeout)
            resp.raise_for_status()
            resp.encoding = resp.apparent_encoding   # 自动检测编码
            logger.info(f'GET {url} → {resp.status_code}')
            time.sleep(random.uniform(*DELAY_RANGE))  # 礼貌延迟
            return resp
        except requests.exceptions.HTTPError as e:
            logger.warning(f'HTTP错误 (尝试{attempt}/{retry}): {e}')
        except requests.exceptions.ConnectionError as e:
            logger.warning(f'连接错误 (尝试{attempt}/{retry}): {e}')
        except requests.exceptions.Timeout:
            logger.warning(f'超时 (尝试{attempt}/{retry}): {url}')
        except Exception as e:
            logger.error(f'未知错误: {e}')
            break
        time.sleep(attempt * 2)   # 指数退避
    return None


# ─────────────────────────────────────────────────────────────────
# 健康资讯采集器（模拟真实爬虫结构）
# ─────────────────────────────────────────────────────────────────
class HealthNewsCrawler:
    """
    通用健康资讯爬虫
    用法：
        crawler = HealthNewsCrawler()
        articles = crawler.crawl_list('https://example.com/health')
        for art in articles:
            detail = crawler.crawl_detail(art['url'])
    """

    def __init__(self, base_url: str = ''):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update(DEFAULT_HEADERS)

    def crawl_list(self, list_url: str) -> List[Dict]:
        """
        采集列表页，返回 [{title, url, summary, date}, ...]
        这里用静态样本数据演示爬虫解析逻辑
        """
        logger.info(f'开始采集列表页: {list_url}')
        resp = safe_get(list_url)
        if not resp:
            logger.error('列表页请求失败')
            return []

        soup = BeautifulSoup(resp.text, 'lxml')
        articles = []

        # 通用选择器示例（根据实际目标网站调整）
        for item in soup.select('div.article-item, li.news-item, div.item')[:20]:
            title_tag = item.select_one('h2, h3, a.title, .article-title')
            link_tag = item.select_one('a[href]')
            summary_tag = item.select_one('p.summary, .desc, .intro')
            date_tag = item.select_one('.date, time, .publish-time')

            if title_tag and link_tag:
                href = link_tag.get('href', '')
                if not href.startswith('http'):
                    href = self.base_url + href
                articles.append({
                    'title': title_tag.get_text(strip=True),
                    'url': href,
                    'summary': summary_tag.get_text(strip=True) if summary_tag else '',
                    'date': date_tag.get_text(strip=True) if date_tag else '',
                })
        logger.info(f'采集到 {len(articles)} 篇文章标题')
        return articles

    def crawl_detail(self, article_url: str) -> Optional[Dict]:
        """
        采集文章详情页，返回正文内容
        """
        logger.info(f'采集详情: {article_url}')
        resp = safe_get(article_url)
        if not resp:
            return None

        soup = BeautifulSoup(resp.text, 'lxml')

        # 提取正文：尝试多个常见选择器
        content = ''
        for selector in ['article', 'div.article-content', 'div.content',
                         'div.article-body', '.rich_media_content']:
            tag = soup.select_one(selector)
            if tag:
                # 移除脚本和样式
                for s in tag(['script', 'style', 'nav', 'footer']):
                    s.decompose()
                content = tag.get_text(separator='\n', strip=True)
                break

        # 提取标题
        title = ''
        title_tag = soup.select_one('h1, .article-title, .title')
        if title_tag:
            title = title_tag.get_text(strip=True)

        return {
            'title': title,
            'content': content[:5000],   # 截断，防止过长
            'url': article_url,
            'crawl_time': datetime.now().isoformat()
        }


# ─────────────────────────────────────────────────────────────────
# 药品/医疗信息采集（模拟）
# ─────────────────────────────────────────────────────────────────
class MedicalInfoCrawler:
    """
    医疗信息采集器
    示例：采集常见老年病药品说明书、用法用量等
    """

    BASE_URL = 'https://www.yaozh.com'  # 示例，实际需遵守robots.txt

    def search_medicine(self, keyword: str) -> List[Dict]:
        """搜索药品信息"""
        search_url = f'{self.BASE_URL}/search?type=1&keyword={keyword}'
        resp = safe_get(search_url)
        if not resp:
            return []
        soup = BeautifulSoup(resp.text, 'lxml')
        results = []
        for row in soup.select('table tr')[1:6]:
            cols = row.select('td')
            if len(cols) >= 3:
                results.append({
                    'name': cols[0].get_text(strip=True),
                    'spec': cols[1].get_text(strip=True),
                    'manufacturer': cols[2].get_text(strip=True),
                })
        return results


# ─────────────────────────────────────────────────────────────────
# IoT 设备数据模拟采集（RESTful API 对接）
# ─────────────────────────────────────────────────────────────────
class IoTDeviceCollector:
    """
    模拟通过 RESTful API 接收 IoT 健康设备上传数据
    实际环境中，心率监测仪、血糖仪等设备通过 HTTP POST 上传数据
    """

    def __init__(self, device_api_url: str = 'http://iot-gateway.local/api/data'):
        self.api_url = device_api_url

    def upload_health_data(self, device_id: str, data: dict) -> bool:
        """
        模拟设备向平台上传健康数据
        POST /api/data
        Body: {"device_id": "DEV10001", "heart_rate": 75, "systolic_bp": 130, ...}
        """
        payload = {
            'device_id': device_id,
            'timestamp': datetime.now().isoformat(),
            **data
        }
        try:
            resp = requests.post(
                self.api_url, json=payload,
                headers={'Content-Type': 'application/json'},
                timeout=REQUEST_TIMEOUT
            )
            if resp.status_code == 200:
                logger.info(f'设备 {device_id} 数据上传成功')
                return True
        except Exception as e:
            logger.error(f'设备数据上传失败: {e}')
        return False

    def fetch_device_status(self, device_id: str) -> Optional[dict]:
        """查询设备状态"""
        url = f'{self.api_url}/status/{device_id}'
        resp = safe_get(url)
        if resp:
            return resp.json()
        return None


# ─────────────────────────────────────────────────────────────────
# 批量采集入口
# ─────────────────────────────────────────────────────────────────
def run_knowledge_crawl(save_to_db: bool = False, use_real: bool = True):
    """
    运行知识库采集任务
    use_real=True:  调用真实爬虫，从健康网站爬取真实文章
    use_real=False: 使用内置模拟数据（用于离线演示）
    save_to_db=True: 将结果存入数据库
    """
    import sys, os
    sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

    if use_real:
        # ── 真实爬取模式 ──
        # 导入同目录下的真实爬虫模块
        try:
            from data_collection.real_crawler import run_real_crawl
            logger.info('启用真实爬虫模式，正在从健康网站采集数据...')
            articles = run_real_crawl(max_articles=6, save_to_db=save_to_db)
            if articles:
                logger.info(f'真实爬取完成，共获取 {len(articles)} 篇文章')
                return articles
            else:
                logger.warning('真实爬取未获取到数据，降级为模拟数据')
        except Exception as e:
            logger.warning(f'真实爬虫加载失败({e})，降级为模拟数据')

    # ── 模拟数据模式（真实爬取失败时的降级方案）──
    mock_articles = [
        {
            'title': '老年高血压的自我管理策略',
            'category': '高血压',
            'summary': '高血压是老年人最常见慢性病，科学管理可有效降低并发症风险',
            'content': '老年高血压管理需注意：1.每日定时测量血压并记录；2.低盐饮食每日<6g；'
                       '3.坚持规律服药，不擅自停药；4.保持心情愉快，避免激动；'
                       '5.适度运动，推荐太极拳、散步。',
            'source': '爬虫采集-健康资讯',
        },
        {
            'title': '糖尿病足的预防与护理',
            'category': '糖尿病',
            'summary': '糖尿病足是糖尿病严重并发症，正确护理可避免截肢',
            'content': '糖尿病足护理要点：1.每天检查双足，特别是趾间；'
                       '2.温水泡脚时间不超过5分钟；3.穿合适的鞋袜；'
                       '4.出现水泡、破溃及时就医；5.控制血糖是根本。',
            'source': '爬虫采集-医学百科',
        },
    ]

    logger.info(f'采集完成，共获取 {len(mock_articles)} 篇文章（模拟数据）')

    if save_to_db:
        from app_factory import create_app
        from models.models import db, KnowledgeArticle
        app = create_app('development')
        with app.app_context():
            for art in mock_articles:
                article = KnowledgeArticle(**art)
                db.session.add(article)
            db.session.commit()
            logger.info('文章已保存至数据库')

    return mock_articles


# ─────────────────────────────────────────────────────────────────
# Scrapy Spider 示例（独立运行）
# ─────────────────────────────────────────────────────────────────
SCRAPY_SPIDER_CODE = '''
# data_collection/health_spider.py
# 运行方式：scrapy runspider health_spider.py -o output.json
import scrapy

class HealthSpider(scrapy.Spider):
    name = "health_spider"
    start_urls = [
        "https://www.jiankang.com/",   # 示例URL，实际使用合法来源
    ]
    custom_settings = {
        "DOWNLOAD_DELAY": 2,          # 下载延迟（礼貌爬取）
        "ROBOTSTXT_OBEY": True,       # 遵守robots.txt
        "LOG_LEVEL": "WARNING",
    }

    def parse(self, response):
        """解析列表页"""
        for article in response.css("div.article-item"):
            yield {
                "title": article.css("h3::text").get("").strip(),
                "url": response.urljoin(article.css("a::attr(href)").get("")),
                "summary": article.css("p.summary::text").get("").strip(),
            }
        # 翻页
        next_page = response.css("a.next-page::attr(href)").get()
        if next_page:
            yield response.follow(next_page, callback=self.parse)

    def parse_detail(self, response):
        """解析详情页"""
        yield {
            "title": response.css("h1::text").get("").strip(),
            "content": "\\n".join(response.css("div.article-body p::text").getall()),
            "category": response.css("span.category::text").get(""),
            "pub_date": response.css("time::text").get(""),
        }
'''

if __name__ == '__main__':
    print('=== 数据采集模块测试 ===')
    print('Requests + BeautifulSoup4 爬虫运行中...')
    articles = run_knowledge_crawl(save_to_db=False)
    for i, art in enumerate(articles, 1):
        print(f'\n[{i}] {art["title"]}')
        print(f'    来源: {art["source"]}')
        print(f'    摘要: {art["summary"][:50]}...')
    print('\nScrapy Spider代码（见 SCRAPY_SPIDER_CODE 变量）')
