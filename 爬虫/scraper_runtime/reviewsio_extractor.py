"""
Reviews.io提取器
用于从Reviews.io平台提取评论
"""
import json
import re
from typing import Any
from urllib import request as urllib_request
from urllib.parse import urlencode, unquote, urlparse


def _title_from_product_url(product_url: str) -> str | None:
    if not product_url:
        return None
    parsed = urlparse(product_url)
    parts = [part for part in parsed.path.split("/") if part]
    if not parts:
        return None
    slug = parts[-1]
    if not slug:
        return None
    title = unquote(slug).replace("-", " ").replace("_", " ")
    title = re.sub(r"\s+", " ", title).strip()
    return title.title() if title else None


def extract_reviewsio_context(html: str, product_url: str = "") -> dict[str, Any]:
    """从HTML中提取Reviews.io配置"""

    # 提取store ID和SKU - 从Reviews.io的URL中提取
    store = None
    sku = None

    # 查找Reviews.io URL（可能是Unicode转义的）
    # 格式: reviews.io/product-reviews/store/www.ergotopia.de/RGOPRO-160-B-S-X
    reviewsio_url_pattern = r'reviews\.io\\u002Fproduct-reviews\\u002Fstore\\u002F([a-z0-9.-]+)\\u002F([A-Z][A-Z0-9-]+)'
    match = re.search(reviewsio_url_pattern, html, re.IGNORECASE)

    if match:
        store = match.group(1)
        sku = match.group(2)
    else:
        # 尝试非转义版本
        normal_pattern = r'reviews\.io/product-reviews/store/([a-z0-9.-]+)/([A-Z][A-Z0-9-]+)'
        match = re.search(normal_pattern, html, re.IGNORECASE)
        if match:
            store = match.group(1)
            sku = match.group(2)

    # 如果还没找到store，尝试其他模式
    if not store:
        store_patterns = [
            r'reviews\.io[^"\']*store[^"\']*[=:]\s*["\']([^"\']+)',
            r'REVI[^{]*\{[^}]*store[^:]*:\s*["\']([^"\']+)',
        ]

        for pattern in store_patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if match:
                store = match.group(1)
                break

    # 如果还没找到SKU，尝试标准属性
    if not sku:
        sku_match = re.search(r'sku["\']?\s*:\s*["\']([^"\']+)', html, re.IGNORECASE)
        if sku_match:
            sku = sku_match.group(1)

    # 提取产品信息
    from scraper_runtime.real_extractor import _extract_product_jsonld
    jsonld = _extract_product_jsonld(html)

    brand = jsonld.get("brand")
    if isinstance(brand, dict):
        brand = brand.get("name")
    title = jsonld.get("name") or _title_from_product_url(product_url)
    title_source = "jsonld" if jsonld.get("name") else "url_slug" if title else None

    return {
        "store": store,
        "sku": sku,
        "title": title,
        "title_source": title_source,
        "brand": brand,
        "jsonld": jsonld,
    }


def reviewsio_context_ready(context: dict[str, Any]) -> bool:
    """检查是否有足够的信息调用Reviews.io API"""
    return bool(context.get("store") and context.get("sku"))


def fetch_reviewsio_reviews(store: str, sku: str, limit: int = 50) -> tuple[list[dict[str, Any]], int | None]:
    """从Reviews.io API获取评论"""

    safe_limit = max(1, int(limit or 50))
    page_size = min(safe_limit, 100)

    try:
        reviews = []
        total_count = None
        page = 1

        while len(reviews) < safe_limit:
            params = urlencode({"store": store, "sku": sku, "per_page": page_size, "page": page})
            url = f"https://api.reviews.io/product/review?{params}"
            req = urllib_request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib_request.urlopen(req, timeout=30) as response:
                data = response.read().decode('utf-8')
                json_data = json.loads(data)

                # Reviews.io返回分页结构：reviews是dict，实际数据在reviews.data
                reviews_obj = json_data.get('reviews', {})
                if isinstance(reviews_obj, dict):
                    reviews_data = reviews_obj.get('data', [])
                else:
                    reviews_data = reviews_obj

                stats = json_data.get('stats', {})
                if total_count is None:
                    total_count = int(stats.get('count', 0))

            if not reviews_data:
                break

            for item in reviews_data:
                if len(reviews) >= safe_limit:
                    break
                review_identifier = item.get('review_id') or item.get('product_review_id') or item.get('id') or item.get('id_review') or ""
                raw_review_id = f"reviewsio-{review_identifier}" if review_identifier not in (None, "") else ""
                reviewer = item.get('reviewer') if isinstance(item.get('reviewer'), dict) else {}
                verified_value = item.get('verified_buyer') or reviewer.get('verified_buyer') or False
                verified = str(verified_value).lower() in {"yes", "true", "1"}

                review = {
                    "review_id": str(review_identifier),
                    "raw_review_id": raw_review_id,
                    "author": reviewer.get('first_name', ''),
                    "date": item.get('date_created', ''),
                    "rating": float(item.get('rating', 0)),
                    "title": item.get('title', ''),
                    "content": item.get('comments') or item.get('review') or '',
                    "verified": verified,
                    "source": "api",
                    "source_api": "reviewsio-api",
                    "source_url": url,
                    "is_product_review": True,
                    "medias": [],
                }

                # 提取图片
                if 'images' in item and item['images']:
                    review['medias'] = [img.get('url', img) if isinstance(img, dict) else img for img in item['images']]

                reviews.append(review)

            if total_count is not None and total_count <= len(reviews):
                break
            if len(reviews_data) < page_size:
                break
            page += 1

        return reviews, total_count

    except Exception as e:
        import traceback
        print(f"Reviews.io API error: {e}")
        traceback.print_exc()
        return [], None


def normalize_reviewsio_review(review: dict[str, Any]) -> dict[str, Any]:
    """标准化Reviews.io评论格式"""
    return review  # 已经是标准格式
