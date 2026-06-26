#!/bin/bash
# ═══════════════════════════════════════════════════════════════
# Scrapy 爬虫启动脚本
# 用途：采集健康知识文章
# 运行：bash scripts/run_scrapy.sh
# ═══════════════════════════════════════════════════════════════

set -e

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_ROOT"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log()  { echo -e "${GREEN}[$(date +%H:%M:%S)]${NC} $1"; }
warn() { echo -e "${YELLOW}[$(date +%H:%M:%S)]${NC} $1"; }

OUTPUT_DIR="$PROJECT_ROOT/data_collection/crawled"
mkdir -p "$OUTPUT_DIR"

# 检测 scrapy
if ! command -v scrapy &> /dev/null; then
    warn "scrapy 未找到，使用 requests + BeautifulSoup 轻量爬虫"
    log "运行 health_crawler.py 演示模式"
    python data_collection/health_crawler.py --demo
    exit 0
fi

log "启动 Scrapy 爬虫..."
# 这里使用项目自带的爬虫代码
# 如使用独立 Scrapy 项目，scrapy crawl health_news
scrapy runspider data_collection/health_crawler.py \
    -o "$OUTPUT_DIR/health_articles_$(date +%Y%m%d_%H%M%S).json" \
    --set CLOSESPIDER_ITEMCOUNT=50 2>&1 | tee "$OUTPUT_DIR/crawl.log"

log "爬取完成，产物: $OUTPUT_DIR/"
