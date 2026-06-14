"""
Okendo评论提取器
从HTML中解析Okendo内联的评论数据
"""
import json
import re
from typing import Any


def extract_okendo_context(html: str, product_url: str = "") -> dict[str, Any]:
    """从HTML中提取Okendo配置"""

    # Okendo通常在图片URL中有subscriber_id
    subscriber_id = None
    okendo_img = re.search(r'okendo\.io/images/([a-f0-9-]{36})', html, re.IGNORECASE)
    if okendo_img:
        subscriber_id = okendo_img.group(1)

    # 提取product_id
    product_id = None
    # Okendo可能用多种格式
    patterns = [
        r'data-oke-reviews-product-id=["\']([^"\']+)',
        r'productId["\']?\s*:\s*["\']([^"\']+)',
    ]

    for pattern in patterns:
        match = re.search(pattern, html, re.IGNORECASE)
        if match:
            product_id = match.group(1)
            break

    # 如果没找到，用URL slug
    if not product_id and product_url:
        slug = product_url.rstrip('/').split('/')[-1]
        if '?' in slug:
            slug = slug.split('?')[0]
        if slug and len(slug) > 3:
            product_id = slug

    # 提取产品信息
    from scraper_runtime.real_extractor import _extract_product_jsonld
    jsonld = _extract_product_jsonld(html)

    brand = jsonld.get("brand")
    if isinstance(brand, dict):
        brand = brand.get("name")

    return {
        "subscriber_id": subscriber_id,
        "product_id": product_id,
        "title": jsonld.get("name"),
        "brand": brand,
        "jsonld": jsonld,
    }


def okendo_context_ready(context: dict[str, Any]) -> bool:
    """检查是否有足够的信息"""
    return bool(context.get("subscriber_id"))


def extract_okendo_reviews_from_html(html: str) -> list[dict[str, Any]]:
    """从HTML中提取Okendo内联的评论数据"""
    reviews = []

    # Okendo通常把评论数据放在__NEXT_DATA__或类似的JSON中
    next_data = re.search(r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.+?)</script>', html, re.DOTALL)

    if next_data:
        try:
            data = json.loads(next_data.group(1))

            # 递归搜索reviews数组
            def find_reviews(obj):
                if isinstance(obj, dict):
                    if 'reviews' in obj and isinstance(obj['reviews'], list):
                        return obj['reviews']
                    for value in obj.values():
                        result = find_reviews(value)
                        if result:
                            return result
                elif isinstance(obj, list):
                    for item in obj:
                        result = find_reviews(item)
                        if result:
                            return result
                return None

            reviews_data = find_reviews(data)

            if reviews_data:
                for item in reviews_data[:50]:
                    if isinstance(item, dict):
                        review = {
                            "review_id": str(item.get('id', '')),
                            "author": item.get('reviewer', {}).get('displayName', 'Anonymous'),
                            "date": item.get('dateCreated', ''),
                            "rating": float(item.get('rating', 0)),
                            "title": item.get('title', ''),
                            "content": item.get('body', ''),
                            "verified": item.get('reviewerVerified', False),
                            "source": "html",
                            "source_api": "okendo-html",
                        }

                        # 提取图片
                        if 'media' in item and isinstance(item['media'], list):
                            review['medias'] = [m.get('url', '') for m in item['media'] if m.get('url')]

                        reviews.append(review)
        except:
            pass

    return reviews
