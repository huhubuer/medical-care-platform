"""验证 /analysis 页面所有图表是否正常渲染"""
from playwright.sync_api import sync_playwright
import time

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()

    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda msg: errors.append(f"[{msg.type}] {msg.text}") if msg.type == "error" else None)

    # 1. 登录
    page.goto("http://127.0.0.1:5000/login", wait_until="networkidle")
    page.fill("input[name=username]", "admin")
    page.fill("input[name=password]", "admin123")
    page.click("button[type=submit]")
    page.wait_for_url("**/dashboard", timeout=10000)
    print("✅ 登录成功")

    # 2. 访问 analysis 页
    page.goto("http://127.0.0.1:5000/analysis", wait_until="networkidle")
    time.sleep(4)
    print("✅ /analysis 页面加载完成")

    # 3. 检查所有 chart div
    charts = page.evaluate("""() => {
        const ids = ['chart-cluster-scatter'];
        const result = {};
        for (const id of ids) {
            const el = document.getElementById(id);
            if (!el) {
                result[id] = {exists: false};
                continue;
            }
            const bb = el.getBoundingClientRect();
            // ECharts zrender 在容器内插入 canvas/svg 子节点
            const inner = el.querySelectorAll('canvas, svg');
            const innerCanvas = el.querySelectorAll('canvas');
            const innerSvg = el.querySelectorAll('svg');
            result[id] = {
                exists: true,
                width: bb.width,
                height: bb.height,
                innerElements: inner.length,
                innerCanvas: innerCanvas.length,
                innerSvg: innerSvg.length,
                html: el.innerHTML.length > 200 ? 'has content' : 'empty'
            };
        }
        return result;
    }""")
    print(f"\n📊 图表检查结果:")
    for cid, info in charts.items():
        print(f"   {cid}: {info}")

    # 4. 检查聚类统计卡片
    cluster_summary_text = page.evaluate("""() => {
        const el = document.getElementById('cluster-summary');
        if (!el) return 'no summary';
        return el.innerText;
    }""")
    print(f"\n📋 聚类统计卡片内容:\n{cluster_summary_text}")

    # 5. 滚动到聚类区域并截图
    page.evaluate("document.getElementById('chart-cluster-scatter').scrollIntoView()")
    time.sleep(1)
    cluster_box = page.locator("#chart-cluster-scatter").bounding_box()
    if cluster_box:
        page.screenshot(
            path="C:/Users/23080/Desktop/xiangmu/medical-care-platform/screenshots/cluster_scatter.png",
            clip={
                "x": cluster_box["x"] - 20,
                "y": cluster_box["y"] - 20,
                "width": cluster_box["width"] + 40,
                "height": cluster_box["height"] + 100
            }
        )
        print(f"\n📷 聚类图区域截图已保存")

    # 6. 全页截图
    page.screenshot(
        path="C:/Users/23080/Desktop/xiangmu/medical-care-platform/screenshots/analysis_full.png",
        full_page=True
    )
    print(f"📷 整页截图已保存")

    # 7. 错误汇总
    print(f"\n🚨 JS 错误数: {len(errors)}")
    for e in errors[:10]:
        print(f"   - {e[:200]}")

    browser.close()
    print("\n✅ 验证完成")
