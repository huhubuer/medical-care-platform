"""
Knowledge blueprint - 健康知识库
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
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


@knowledge_bp.route('/knowledge/create', methods=['GET', 'POST'])
@login_required
def create():
    """新增知识文章(管理员/工作人员)"""
    if request.method == 'POST':
        title = (request.form.get('title') or '').strip()
        category = (request.form.get('category') or '').strip()
        summary = (request.form.get('summary') or '').strip()
        content = (request.form.get('content') or '').strip()
        tags = (request.form.get('tags') or '').strip()
        source = (request.form.get('source') or '管理员录入').strip()

        if not title or not category or not content:
            flash('标题、分类、内容为必填项', 'danger')
            return render_template('knowledge/edit.html',
                                   article=None,
                                   form=request.form)

        article = KnowledgeArticle(
            title=title,
            category=category,
            summary=summary or content[:120],
            content=content,
            tags=tags,
            source=source,
            view_count=0,
            is_published=True,
        )
        db.session.add(article)
        db.session.commit()
        flash(f'文章《{title}》已发布', 'success')
        return redirect(url_for('knowledge.index'))

    return render_template('knowledge/edit.html', article=None, form={})


@knowledge_bp.route('/knowledge/<int:aid>/delete', methods=['POST'])
@login_required
def delete(aid):
    """删除知识文章"""
    article = KnowledgeArticle.query.get_or_404(aid)
    title = article.title
    db.session.delete(article)
    db.session.commit()
    flash(f'文章《{title}》已删除', 'success')
    return redirect(url_for('knowledge.index', **request.args))
