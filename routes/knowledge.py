"""
Knowledge blueprint - 健康知识库
"""
from flask import Blueprint, render_template, request
from flask_login import login_required
from sqlalchemy import desc, func

from models.models import KnowledgeArticle, db

knowledge_bp = Blueprint('knowledge', __name__)


@knowledge_bp.route('/knowledge')
@login_required
def index():
    category = request.args.get('category', '')
    page = request.args.get('page', 1, type=int)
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
    total_count = KnowledgeArticle.query.filter(
        KnowledgeArticle.is_published == True,
        KnowledgeArticle.source.like('爬虫采集%')
    ).count()
    return render_template('knowledge/index.html',
                           pagination=pagination,
                           categories=categories,
                           current_category=category,
                           total_count=total_count)
