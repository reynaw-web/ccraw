"""
Judge.me HTML解析模块
用于从服务器端渲染的HTML中提取评论
"""
import re
import json
from typing import Any
from html import unescape


def extract_judgeme_reviews_from_html(html: str, product_url: str = "") -> list[dict[str, Any]]:
    """
    从Judge.me widget HTML中提取评论

    Judge.me的评论通常在以下结构中:
    <div class='jdgm-rev' data-verified-buyer='true' data-review-id='...' ...>
    """
    reviews = []

    # 尝试多种模式匹配Judge.me评论
    patterns = [
        # 模式1: 标准格式（单引号 + jdgm-divider-top）
        r"<div class='jdgm-rev jdgm-divider-top'[^>]*data-review-id='([^']+)'[^>]*>",
        # 模式2: 双引号格式
        r'<div class="jdgm-rev jdgm-divider-top"[^>]*data-review-id="([^"]+)"[^>]*>',
        # 模式3: 没有jdgm-divider-top的情况
        r"<div class='jdgm-rev'[^>]*data-review-id='([^']+)'[^>]*>",
        r'<div class="jdgm-rev"[^>]*data-review-id="([^"]+)"[^>]*>',
        # 模式4: class顺序不同
        r"<div[^>]*data-review-id='([^']+)'[^>]*class='[^']*jdgm-rev[^']*'[^>]*>",
        r'<div[^>]*data-review-id="([^"]+)"[^>]*class="[^"]*jdgm-rev[^"]*"[^>]*>',
    ]

    matches = []
    for pattern in patterns:
        found = list(re.finditer(pattern, html))
        if found:
            matches = found
            break

    if not matches:
        # 如果都没匹配到，返回空列表
        return []

    for i, match in enumerate(matches):
        review_id = match.group(1)
        div_start = match.start()

        # 找下一个同级review作为结束，如果是最后一个，找到pagination或结束
        if i + 1 < len(matches):
            div_end = matches[i + 1].start()
        else:
            # 最后一个review，找</div> <div class='jdgm-paginate'
            paginate_pos = html.find("<div class='jdgm-paginate'", div_start)
            if paginate_pos < 0:
                paginate_pos = html.find('<div class="jdgm-paginate"', div_start)
            if paginate_pos > 0:
                div_end = paginate_pos
            else:
                div_end = div_start + 5000  # 最多取5000字符

        # 提取整个review的HTML
        review_html = html[div_start:div_end]

        try:
            review_data = _parse_single_review(review_html, review_id, product_url)
            if review_data:
                reviews.append(review_data)
        except Exception as e:
            # 跳过解析失败的评论，但打印调试信息
            print(f"[Judge.me HTML] Failed to parse review {review_id}: {e}")
            continue

    return reviews


def _parse_single_review(review_html: str, review_id: str, product_url: str) -> dict[str, Any] | None:
    """解析单个评论的HTML"""

    # 提取评分 - 尝试多种格式
    rating = None
    rating_patterns = [
        r"data-score='(\d+)'",
        r'data-score="(\d+)"',
        r"data-rating='(\d+)'",
        r'data-rating="(\d+)"',
    ]
    for pattern in rating_patterns:
        rating_match = re.search(pattern, review_html)
        if rating_match:
            rating = int(rating_match.group(1))
            break

    # 提取时间戳 - 尝试多种格式
    date = ""
    date_patterns = [
        r"jdgm-rev__timestamp[^>]*data-content='([^']+)'",
        r'jdgm-rev__timestamp[^>]*data-content="([^"]+)"',
        r"<span class='jdgm-rev__timestamp'>([^<]+)</span>",
        r'<span class="jdgm-rev__timestamp">([^<]+)</span>',
    ]
    for pattern in date_patterns:
        timestamp_match = re.search(pattern, review_html)
        if timestamp_match:
            date = timestamp_match.group(1)
            break

    # 提取作者名 - 尝试多种格式
    author = ""
    author_patterns = [
        r"<span class='jdgm-rev__author'>([^<]+)</span>",
        r'<span class="jdgm-rev__author">([^<]+)</span>',
        r"jdgm-rev__author[^>]*>([^<]+)<",
    ]
    for pattern in author_patterns:
        author_match = re.search(pattern, review_html)
        if author_match:
            author = unescape(author_match.group(1).strip())
            break

    # 提取标题 - 尝试多种格式
    title = ""
    title_patterns = [
        r"<b class='jdgm-rev__title'>([^<]*)</b>",
        r'<b class="jdgm-rev__title">([^<]*)</b>',
        r"jdgm-rev__title[^>]*>([^<]*)<",
    ]
    for pattern in title_patterns:
        title_match = re.search(pattern, review_html)
        if title_match:
            title = unescape(title_match.group(1).strip())
            break

    # 提取内容 - 尝试多种格式
    content = ""
    body_patterns = [
        r"<div class='jdgm-rev__body'><p>(.*?)</p></div>",
        r'<div class="jdgm-rev__body"><p>(.*?)</p></div>',
        r"<div class='jdgm-rev__body'>(.*?)</div>",
        r'<div class="jdgm-rev__body">(.*?)</div>',
        r"jdgm-rev__body[^>]*>(.*?)</div>",
    ]
    for pattern in body_patterns:
        body_match = re.search(pattern, review_html, re.DOTALL)
        if body_match:
            content = unescape(body_match.group(1).strip())
            # 移除HTML标签
            content = re.sub(r'<[^>]+>', '', content)
            content = re.sub(r'\s+', ' ', content).strip()
            break

    # 提取verified buyer状态 - 尝试多种格式
    verified = False
    verified_patterns = [
        r"data-verified-buyer='(true|false)'",
        r'data-verified-buyer="(true|false)"',
    ]
    for pattern in verified_patterns:
        verified_match = re.search(pattern, review_html)
        if verified_match:
            verified = verified_match.group(1) == 'true'
            break

    # 提取图片 - 尝试多种格式
    pic_patterns = [
        r"<a class='jdgm-rev__pic-link[^']*'[^>]*href='([^']+)'",
        r'<a class="jdgm-rev__pic-link[^"]*"[^>]*href="([^"]+)"',
    ]
    medias = []
    for pattern in pic_patterns:
        pic_matches = re.findall(pattern, review_html)
        if pic_matches:
            medias = [url for url in pic_matches if url]
            break

    # 提取店铺回复 - 尝试多种格式
    shop_reply = None
    reply_patterns = [
        r"<div class='jdgm-rev__reply'>\s*<div[^>]*>(.*?)</div>",
        r'<div class="jdgm-rev__reply">\s*<div[^>]*>(.*?)</div>',
    ]
    for pattern in reply_patterns:
        reply_match = re.search(pattern, review_html, re.DOTALL)
        if reply_match:
            reply_html = reply_match.group(1)
            if reply_html.strip():
                shop_reply = unescape(re.sub(r'<[^>]+>', '', reply_html).strip())
            break

    return {
        "review_id": review_id,
        "raw_review_id": f"judgeme-html-{review_id}",
        "author": author,
        "date": date,
        "rating": rating,
        "title": title,
        "content": content,
        "verified": verified,
        "source": "html",
        "source_api": "judgeme-html-parsed",
        "source_url": product_url,
        "is_product_review": True,
        "medias": medias,
        "shop_reply": shop_reply,
    }


def extract_total_review_count_from_html(html: str) -> int | None:
    """从HTML中提取评论总数"""

    # 方法1: 从分页信息中提取
    # <a class='jdgm-paginate__last-page' data-page='357' ...>
    last_page_match = re.search(r"jdgm-paginate__last-page[^>]*data-page='(\d+)'", html)
    if last_page_match:
        last_page = int(last_page_match.group(1))
        # 从pagination设置中获取每页数量
        per_page_match = re.search(r'"pagination"\s*:\s*(\d+)', html)
        per_page = int(per_page_match.group(1)) if per_page_match else 5
        return last_page * per_page

    # 方法2: 从widget设置中提取
    # {{ number_of_reviews }}
    summary_match = re.search(r'Basierend auf (\d+) Bewertung', html)
    if summary_match:
        return int(summary_match.group(1))

    # 方法3: 从metafield中提取
    metafield_match = re.search(r'all_reviews_count["\']?\s*:\s*(\d+)', html)
    if metafield_match:
        return int(metafield_match.group(1))

    return None
