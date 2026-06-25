"""
知识点2：Flask可视化（Pycharm + Jinja2）
=========================================
应用主入口，直接运行：python app.py
"""
from app_factory import create_app

app = create_app('development')

if __name__ == '__main__':
    print('=' * 55)
    print('  🏥 智慧医养大数据公共服务平台')
    print('  📌 访问地址：http://127.0.0.1:5000')
    print('  🔑 管理员：admin / admin123')
    print('  💡 首次运行请先执行：python init_db.py')
    print('=' * 55)
    app.run(debug=True, host='0.0.0.0', port=5000)
