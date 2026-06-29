"""
Knowledge blueprint - 健康知识库
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required
from sqlalchemy import desc, func

from models.models import KnowledgeArticle, db

knowledge_bp = Blueprint('knowledge', __name__)


@knowledge_bp.route('/knowledge')
@login_required
def index():
    category = request.args.get('category', '')
    page = request.args.get('page', 1, type=int)
    # 只展示真实爬取的文章（来源含"爬虫采集"）
    query = KnowledgeArticle.query.filter(
        KnowledgeArticle.is_published == True,
        KnowledgeArticle.source.like('爬虫采集%')
    )
    if category:
        query = query.filter_by(category=category)
    pagination = query.order_by(desc(KnowledgeArticle.view_count)).paginate(
        page=page, per_page=12, error_out=False
    )
    categories = db.session.query(KnowledgeArticle.category,
                                  func.count(KnowledgeArticle.id).label('cnt')
                                  ).filter(
        KnowledgeArticle.is_published == True,
        KnowledgeArticle.source.like('爬虫采集%')
    ).group_by(KnowledgeArticle.category).having(func.count(KnowledgeArticle.id) > 0
                                                  ).all()
    return render_template('knowledge/index.html',
                           pagination=pagination,
                           categories=categories,
                           current_category=category)


@knowledge_bp.route('/knowledge/crawl', methods=['POST'])
@login_required
def crawl():
    """触发真实爬虫，从健康网站爬取最新文章并存入数据库"""
    try:
        from data_collection.health_crawler import run_knowledge_crawl
        articles = run_knowledge_crawl(save_to_db=True, use_real=True)
        flash(f'爬取完成！共获取 {len(articles)} 篇健康文章，已存入知识库。', 'success')
    except Exception as e:
        flash(f'爬取失败：{str(e)}', 'error')
    return redirect(url_for('knowledge.index'))
