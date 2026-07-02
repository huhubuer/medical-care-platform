"""
Auth blueprint - 登录/登出
"""
from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import login_user, logout_user, login_required

from models.models import User, db

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/', methods=['GET', 'POST'])
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        # 登录前彻底清除旧状态，防止切换用户时残留
        logout_user()
        session.clear()
        
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password) and user.is_active:
            login_user(user, remember=True)
            user.last_login = datetime.now()
            db.session.commit()
            print(f'[LOGIN] 用户: {user.username}, 角色: {user.role}, ID: {user.id}')
            return redirect(url_for('dashboard.index'))
        flash('用户名或密码错误', 'danger')
    return render_template('index.html')


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    session.clear()
    resp = redirect(url_for('auth.login'))
    resp.delete_cookie('remember_token')
    resp.delete_cookie('session')
    resp.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    resp.headers['Pragma'] = 'no-cache'
    resp.headers['Expires'] = '0'
    return resp
