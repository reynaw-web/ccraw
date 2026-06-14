"""
Yotpo评论提取器
用于从Yotpo平台提取评论
"""
import json
import re
from typing import Any
from urllib import request as urllib_request


def extract_yotpo_context(html: str, product_url: str = "") -> dict[str, Any]:
    """从HTML中提取Yotpo配置"""

    # 提取app_key（从loader URL中）
    app_key = None
    loader_match = re.search(r'yotpo\.com/v1/loader/([a-zA-Z0-9]+)', html, re.IGNORECASE)
    if loader_match:
        app_key = loader_match.group(1)

    # 提取product_id - 多种方法
    product_id = None

    # 方法1: data-yotpo-product-id
    product_id_match = re.search(r'data-yotpo-product-id["\']?\s*=\s*["\']([^"\']+)', html)
    if product_id_match:
        product_id = product_id_match.group(1)

    # 方法2: 标准product-id
    if not product_id:
        product_id_match = re.search(r'data-product-id["\']?\s*=\s*["\']?(\d+)', html)
        if product_id_match:
            product_id = product_id_match.group(1)

    # 方法3: 从URL slug提取作为fallback
    if not product_id and product_url:
        # 提取URL的最后部分作为product_id
        slug = product_url.rstrip('/').split('/')[-1]
        # 移除查询参数
        if '?' in slug:
            slug = slug.split('?')[0]
        # 移除锚点
        if '#' in slug:
            slug = slug.split('#')[0]
        if slug and len(slug) > 3:  # 确保不是太短
            product_id = slug

    # 提取产品信息
    from scraper_runtime.real_extractor import _extract_product_jsonld
    jsonld = _extract_product_jsonld(html)

    brand = jsonld.get("brand")
    if isinstance(brand, dict):
        brand = brand.get("name")

    return {
        "app_key": app_key,
        "product_id": product_id,
        "title": jsonld.get("name"),
        "brand": brand,
        "jsonld": jsonld,
    }


def yotpo_context_ready(context: dict[str, Any]) -> bool:
    """检查是否有足够的信息调用Yotpo API"""
    return bool(context.get("app_key") and context.get("product_id"))


def fetch_yotpo_reviews(app_key: str, product_id: str, limit: int = 50) -> tuple[list[dict[str, Any]], int | None]:
    """从Yotpo API获取评论"""

    url = f"https://api.yotpo.com/v1/widget/{app_key}/products/{product_id}/reviews.json?per_page={min(limit, 100)}"

    try:
        req = urllib_request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib_request.urlopen(req, timeout=30) as response:
            data = response.read().decode('utf-8')
            json_data = json.loads(data)

            response_data = json_data.get('response', {})
            reviews_data = response_data.get('reviews', [])

            # 总评论数
            bottomline = response_data.get('bottomline', {})
            total_count = bottomline.get('total_review', 0)

            reviews = []
            for item in reviews_data[:limit]:
                user = item.get('user', {})

                review = {
                    "review_id": str(item.get('id', '')),
                    "raw_review_id": f"yotpo-{item.get('id', '')}",
                    "author": user.get('display_name', ''),
                    "date": item.get('created_at', ''),
                    "rating": float(item.get('score', 0)),
                    "title": item.get('title', ''),
                    "content": item.get('content', ''),
                    "verified": item.get('verified_buyer', False),
                    "source": "api",
                    "source_api": "yotpo-api",
                    "source_url": url,
                    "is_product_review": True,
                    "medias": [],
                }

                # 提取图片
                images = item.get('images_data', [])
                if images:
                    review['medias'] = [img.get('original_url', '') for img in images if img.get('original_url')]

                reviews.append(review)

            return reviews, total_count

    except Exception as e:
        print(f"Yotpo API error: {e}")
        import traceback
        traceback.print_exc()
        return [], None


def normalize_yotpo_review(review: dict[str, Any]) -> dict[str, Any]:
    """标准化Yotpo评论格式"""
    return review  # 已经是标准格式
