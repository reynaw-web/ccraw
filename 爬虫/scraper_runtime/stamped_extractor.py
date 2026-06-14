"""
Stamped.io评论提取器
用于从Stamped.io平台提取评论
"""
import json
import re
from typing import Any


def extract_stamped_context(html: str, product_url: str = "") -> dict[str, Any]:
    """从HTML中提取Stamped配置"""

    # 提取product_id
    product_id = None
    product_id_match = re.search(r'data-product-id=["\']([^"\']+)', html)
    if product_id_match:
        product_id = product_id_match.group(1)

    # 提取store URL
    store_url = None
    store_match = re.search(r'stamped.*?storeUrl[^\'"]*[\'"]([^\'"]+)', html, re.IGNORECASE)
    if store_match:
        store_url = store_match.group(1)
    elif product_url:
        # 从product_url提取domain
        domain = product_url.split('/')[2]
        store_url = domain

    # 提取产品信息
    from scraper_runtime.real_extractor import _extract_product_jsonld
    jsonld = _extract_product_jsonld(html)

    brand = jsonld.get("brand")
    if isinstance(brand, dict):
        brand = brand.get("name")

    return {
        "product_id": product_id,
        "store_url": store_url,
        "title": jsonld.get("name"),
        "brand": brand,
        "jsonld": jsonld,
    }


def stamped_context_ready(context: dict[str, Any]) -> bool:
    """检查是否有足够的信息"""
    return bool(context.get("product_id") and context.get("store_url"))


def extract_stamped_reviews_from_html(html: str) -> list[dict[str, Any]]:
    """从HTML中直接提取Stamped内联的评论数据"""
    reviews = []

    # Stamped通常把评论数据放在JSON中
    # 查找stamped相关的JSON数据块
    json_patterns = [
        r'stamped.*?reviews["\']?\s*:\s*(\[.+?\])',
        r'"reviews"\s*:\s*(\[.+?\])',
    ]

    for pattern in json_patterns:
        matches = re.findall(pattern, html, re.IGNORECASE | re.DOTALL)
        for match in matches:
            try:
                review_data = json.loads(match)
                if isinstance(review_data, list) and len(review_data) > 0:
                    # 简单转换
                    for item in review_data[:50]:  # 限制50条
                        if isinstance(item, dict) and 'rating' in item:
                            review = {
                                "review_id": str(item.get('id', '')),
                                "author": item.get('author', item.get('name', 'Anonymous')),
                                "date": item.get('created', item.get('date', '')),
                                "rating": float(item.get('rating', 0)),
                                "title": item.get('title', ''),
                                "content": item.get('review', item.get('body', '')),
                                "verified": item.get('verified', False),
                                "source": "html",
                                "source_api": "stamped-html",
                            }
                            reviews.append(review)

                    if reviews:
                        return reviews
            except:
                continue

    return reviews
