"""
知识点2：Flask可视化（Pycharm + Jinja2）
=========================================
应用主入口，直接运行：python app.py
"""
import os

from app_factory import create_app

app = create_app(os.getenv('FLASK_ENV', 'development'))


if __name__ == '__main__':
    print('=' * 55)
    print('  智慧医养大数据公共服务平台')
    print('  访问地址: http://127.0.0.1:5000')
    print('  管理员账号: admin / admin123')
    print('  首次运行请先执行: python init_db.py')
    print('=' * 55)

    # 生产环境用 waitress（性能优于 Flask 自带服务器 3-5 倍）
    # Windows 下 waitress 是最佳选择；Linux 可换 gunicorn
    try:
        from waitress import serve
        port = int(os.getenv('PORT', '5000'))
        threads = int(os.getenv('WAITRESS_THREADS', '4'))
        print(f'  使用 waitress 启动（{threads} 线程，Gzip 压缩已启用）')
        serve(app, host='0.0.0.0', port=port, threads=threads,
              ident='medical-care-platform')
    except ImportError:
        # 兜底：用 Flask 自带开发服务器
        app.run(host='0.0.0.0', port=int(os.getenv('PORT', '5000')))
