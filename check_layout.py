"""截图脚本:验证 dashboard 排版修复"""
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(viewport={'width': 1440, 'height': 900})
    page = ctx.new_page()
    page.goto('http://localhost:5000/login', timeout=15000)
    page.fill('#username', 'admin')
    page.fill('#password', 'admin123')
    page.click('button[type=submit]')
    page.wait_for_url('**/dashboard**', timeout=15000)
    page.wait_for_timeout(2500)
    page.screenshot(path='dashboard_fixed.png', full_page=True)
    print('OK: full_page')
    page.screenshot(path='dashboard_viewport.png', full_page=False)
    print('OK: viewport')
    browser.close()
