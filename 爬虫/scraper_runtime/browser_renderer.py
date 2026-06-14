"""
Playwright浏览器渲染模块
用于处理JavaScript动态加载的评论内容
"""

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
from typing import Optional
import time


def render_page_with_playwright(
    url: str,
    wait_for_selector: Optional[str] = None,
    wait_time: int = 3000,
    timeout: int = 30000,
    click_reviews: bool = True
) -> str:
    """
    使用Playwright渲染页面并返回完整HTML

    Args:
        url: 要渲染的URL
        wait_for_selector: 等待特定选择器出现（可选）
        wait_time: 等待时间（毫秒）
        timeout: 超时时间（毫秒）
        click_reviews: 是否尝试点击评论标签

    Returns:
        渲染后的完整HTML内容
    """
    try:
        with sync_playwright() as p:
            # 启动浏览器（无头模式）
            browser = p.chromium.launch(
                headless=True,
                args=['--disable-blink-features=AutomationControlled']
            )

            # 创建新页面
            context = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            page = context.new_page()

            # 访问URL（改用domcontentloaded而不是networkidle，更快）
            page.goto(url, timeout=timeout, wait_until="domcontentloaded")

            # 如果指定了选择器，等待其出现
            if wait_for_selector:
                try:
                    page.wait_for_selector(wait_for_selector, timeout=wait_time)
                except PlaywrightTimeout:
                    # 选择器未出现，继续
                    pass
            else:
                # 默认等待一段时间让JS执行
                page.wait_for_timeout(wait_time)

            # 尝试点击评论标签
            if click_reviews:
                review_selectors = [
                    'text=/bewertung/i',
                    'text=/review/i',
                    'text=/rezension/i',
                    'text=/avis/i',
                ]
                for selector in review_selectors:
                    try:
                        if page.locator(selector).count() > 0:
                            page.locator(selector).first.click(timeout=3000)
                            page.wait_for_timeout(3000)
                            break
                    except:
                        continue

            # 获取渲染后的HTML
            html = page.content()

            # 关闭浏览器
            browser.close()

            return html

    except Exception as e:
        print(f"[Playwright] Render failed: {e}")
        return ""


def render_judgeme_page(url: str) -> str:
    """
    专门为Judge.me渲染页面
    等待评论容器加载并滚动页面触发懒加载
    """
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=['--disable-blink-features=AutomationControlled']
            )

            context = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            )
            page = context.new_page()

            # 访问页面
            page.goto(url, timeout=30000, wait_until="domcontentloaded")

            # 等待一下让初始JS执行
            page.wait_for_timeout(2000)

            # 滚动到页面底部（可能触发评论懒加载）
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")

            # 等待评论可能加载
            page.wait_for_timeout(3000)

            # 再滚动一次
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")

            # 最终等待
            page.wait_for_timeout(2000)

            # 尝试等待Judge.me评论widget
            try:
                page.wait_for_selector("#judgeme_product_reviews", timeout=5000)
            except:
                pass

            html = page.content()
            browser.close()

            return html

    except Exception as e:
        print(f"[Playwright] Render failed: {e}")
        return ""


def should_use_browser_render(review_system: str, has_reviews_in_html: bool) -> bool:
    """
    判断是否需要使用浏览器渲染

    Args:
        review_system: 识别到的评论系统
        has_reviews_in_html: 静态HTML中是否有评论

    Returns:
        True表示需要浏览器渲染
    """
    # Judge.me被识别但HTML中无评论 -> 可能是动态加载
    if review_system == "Judge.me" and not has_reviews_in_html:
        return True

    return False
