"""
通用评论提取器 - 从HTML DOM中直接提取评论
不依赖特定评论系统，通过模式匹配提取
"""
import re
from typing import Any


def extract_generic_reviews_from_html(html: str) -> list[dict[str, Any]]:
    """通用方法从HTML中提取评论"""
    reviews = []

    # 策略1: 查找包含评论特征的div块
    # 评论通常包含: author, rating, content, date
    review_patterns = [
        # 常见的评论容器class
        r'<div[^>]*class="[^"]*review[^"]*"[^>]*>(.*?)</div>',
        r'<div[^>]*class="[^"]*comment[^"]*"[^>]*>(.*?)</div>',
        r'<div[^>]*class="[^"]*bewertung[^"]*"[^>]*>(.*?)</div>',
    ]

    # 策略2: 查找JSON-LD中的Review
    jsonld_pattern = r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>'
    jsonld_blocks = re.findall(jsonld_pattern, html, re.DOTALL | re.IGNORECASE)

    for block in jsonld_blocks:
        try:
            import json
            data = json.loads(block)

            # 检查是否是Product with reviews
            if isinstance(data, dict):
                # 可能在aggregateRating下
                if 'review' in data and isinstance(data['review'], list):
                    for item in data['review'][:50]:
                        review = _parse_jsonld_review(item)
                        if review:
                            reviews.append(review)

            elif isinstance(data, list):
                for item in data:
                    if isinstance(item, dict) and item.get('@type') == 'Review':
                        review = _parse_jsonld_review(item)
                        if review:
                            reviews.append(review)
        except:
            continue

    return reviews


def _parse_jsonld_review(item: dict) -> dict[str, Any] | None:
    """解析JSON-LD中的Review对象"""
    if not isinstance(item, dict):
        return None

    try:
        author = item.get('author', {})
        if isinstance(author, dict):
            author_name = author.get('name', 'Anonymous')
        else:
            author_name = str(author)

        rating_obj = item.get('reviewRating', {})
        if isinstance(rating_obj, dict):
            rating = float(rating_obj.get('ratingValue', 0))
        else:
            rating = 0.0

        return {
            "review_id": str(item.get('id', '')),
            "author": author_name,
            "date": item.get('datePublished', ''),
            "rating": rating,
            "title": item.get('name', item.get('headline', '')),
            "content": item.get('reviewBody', item.get('description', '')),
            "verified": False,
            "source": "html",
            "source_api": "generic-jsonld",
        }
    except:
        return None
