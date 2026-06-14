"""
Ikea评论提取器
Ikea使用自建评论系统，评论需要通过点击才能显示
"""
import re
import json
from typing import Any
from html import unescape


def extract_ikea_context(html: str, product_url: str = "") -> dict[str, Any]:
    """从Ikea页面提取上下文信息"""

    # Ikea的评论数据通常在页面的JSON-LD中或者特定的script标签中
    jsonld = _extract_product_jsonld(html)

    # 检查是否是Ikea网站
    is_ikea = 'ikea.com' in product_url.lower()

    # 提取产品ID
    product_id = None
    # Ikea的产品ID通常在URL中，格式如 p/product-name-s12345678/
    pid_match = re.search(r'/p/[^/]+-([sp]\d{8})', product_url)
    if pid_match:
        product_id = pid_match.group(1)

    # 也可能在HTML中
    if not product_id:
        pid_patterns = [
            r'"productId"\s*:\s*"([^"]+)"',
            r"'productId'\s*:\s*'([^']+)'",
            r'data-product-id="([^"]+)"',
        ]
        for pattern in pid_patterns:
            match = re.search(pattern, html)
            if match:
                product_id = match.group(1)
                break

    # 检查是否有评论相关的标记
    has_reviews = bool(
        re.search(r'bewertung|review|ugc-rating', html, re.IGNORECASE) or
        re.search(r'"reviewCount"\s*:\s*(\d+)', html) or
        re.search(r'"ratingValue"\s*:\s*([0-9.]+)', html)
    )

    return {
        "is_ikea": is_ikea,
        "product_id": product_id,
        "has_reviews_marker": has_reviews,
        "jsonld": jsonld,
        "title": jsonld.get("name") if jsonld else None,
    }


def ikea_context_ready(context: dict[str, Any]) -> bool:
    """检查是否准备好提取Ikea评论"""
    return bool(
        context.get("is_ikea") and
        context.get("has_reviews_marker")
    )


def extract_ikea_reviews_from_html(html: str, product_url: str = "") -> list[dict[str, Any]]:
    """
    从Ikea页面HTML中提取评论

    Ikea的评论系统使用UGC (User Generated Content)组件
    """
    reviews = []

    # 方法1: 从JSON数据中提取
    # Ikea可能在script标签中嵌入评论数据
    script_patterns = [
        r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>',
        r'window\.__INITIAL_STATE__\s*=\s*(\{.*?\});',
        r'window\.retailItemData\s*=\s*(\{.*?\});',
    ]

    for pattern in script_patterns:
        matches = re.findall(pattern, html, re.DOTALL)
        for match in matches:
            try:
                data = json.loads(match)
                # 尝试从JSON中提取评论
                extracted = _extract_reviews_from_json(data, product_url)
                if extracted:
                    reviews.extend(extracted)
                    if reviews:
                        return reviews
            except:
                continue

    # 方法2: 从HTML结构中提取
    # Ikea的评论可能在特定的容器中
    review_patterns = [
        # UGC评论容器
        r'<div[^>]*class="[^"]*ugc-rr-review[^"]*"[^>]*>(.*?)</div>\s*</div>\s*</div>',
        # 或其他评论容器
        r'<article[^>]*class="[^"]*review[^"]*"[^>]*>(.*?)</article>',
    ]

    for pattern in review_patterns:
        matches = re.findall(pattern, html, re.DOTALL | re.IGNORECASE)
        for i, review_html in enumerate(matches):
            try:
                review_data = _parse_ikea_review_html(review_html, i, product_url)
                if review_data:
                    reviews.append(review_data)
            except Exception as e:
                print(f"[Ikea] Failed to parse review {i}: {e}")
                continue

    return reviews


def extract_ikea_review_count(html: str) -> int | None:
    """从HTML中提取Ikea的评论总数"""

    # 尝试从多个地方提取评论数
    count_patterns = [
        r'"reviewCount"\s*:\s*(\d+)',
        r'"numberOfReviews"\s*:\s*(\d+)',
        r'(\d+)\s+Bewertung',
        r'(\d+)\s+Review',
        r'reviewCount["\']?\s*:\s*(\d+)',
    ]

    for pattern in count_patterns:
        match = re.search(pattern, html)
        if match:
            try:
                return int(match.group(1))
            except:
                continue

    return None


def _extract_product_jsonld(html: str) -> dict[str, Any]:
    """提取JSON-LD结构化数据"""
    blocks = re.findall(
        r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    for block in blocks:
        try:
            candidate = json.loads(block.strip())
            if isinstance(candidate, list):
                for item in candidate:
                    if _looks_like_product(item):
                        return item
            if _looks_like_product(candidate):
                return candidate
        except:
            continue
    return {}


def _looks_like_product(candidate: Any) -> bool:
    """检查是否看起来像产品数据"""
    if not isinstance(candidate, dict):
        return False
    type_field = candidate.get("@type", "")
    if isinstance(type_field, list):
        return any(str(item).lower() == "product" for item in type_field)
    return str(type_field).lower() == "product"


def _extract_reviews_from_json(data: Any, product_url: str) -> list[dict[str, Any]]:
    """从JSON数据中递归提取评论"""
    reviews = []

    if isinstance(data, dict):
        # 检查是否是评论对象
        if _looks_like_review(data):
            review = _normalize_ikea_review(data, product_url)
            if review:
                reviews.append(review)

        # 递归检查所有值
        for value in data.values():
            reviews.extend(_extract_reviews_from_json(value, product_url))

    elif isinstance(data, list):
        for item in data:
            reviews.extend(_extract_reviews_from_json(item, product_url))

    return reviews


def _looks_like_review(obj: dict) -> bool:
    """检查字典是否看起来像评论对象"""
    # 评论对象通常有这些字段
    review_fields = {'rating', 'author', 'text', 'reviewBody', 'comment'}
    obj_keys = set(obj.keys())
    return bool(review_fields & obj_keys) and 'author' in obj_keys


def _normalize_ikea_review(data: dict, product_url: str) -> dict[str, Any] | None:
    """标准化Ikea评论数据格式"""

    # 提取作者
    author = ""
    if isinstance(data.get("author"), dict):
        author = data["author"].get("name", "")
    elif isinstance(data.get("author"), str):
        author = data["author"]

    # 提取评分
    rating = None
    if "ratingValue" in data:
        rating = float(data["ratingValue"])
    elif "rating" in data:
        if isinstance(data["rating"], dict):
            rating = float(data["rating"].get("ratingValue", 0))
        else:
            rating = float(data["rating"])

    # 提取内容
    content = data.get("reviewBody") or data.get("text") or data.get("comment") or ""

    # 提取日期
    date = data.get("datePublished") or data.get("date") or ""

    # 提取ID
    review_id = data.get("id") or data.get("reviewId") or ""

    if not review_id:
        # 生成一个基于内容的ID
        import hashlib
        review_id = hashlib.md5(f"{author}{content}{date}".encode()).hexdigest()[:16]

    return {
        "review_id": review_id,
        "raw_review_id": f"ikea-{review_id}",
        "author": author,
        "date": date,
        "rating": rating,
        "title": data.get("headline") or data.get("title") or "",
        "content": content,
        "verified": data.get("verified", False),
        "source": "html",
        "source_api": "ikea-html-parsed",
        "source_url": product_url,
        "is_product_review": True,
        "medias": [],
    }


def _parse_ikea_review_html(review_html: str, index: int, product_url: str) -> dict[str, Any] | None:
    """从HTML片段解析Ikea评论"""

    # 提取评分
    rating = None
    rating_match = re.search(r'data-rating="([0-9.]+)"', review_html)
    if not rating_match:
        # 计算星星数量
        stars = len(re.findall(r'star--filled|rating-star--active', review_html))
        if stars > 0:
            rating = float(stars)
    else:
        rating = float(rating_match.group(1))

    # 提取作者
    author = ""
    author_patterns = [
        r'class="[^"]*review-author[^"]*"[^>]*>([^<]+)<',
        r'class="[^"]*author[^"]*"[^>]*>([^<]+)<',
    ]
    for pattern in author_patterns:
        match = re.search(pattern, review_html)
        if match:
            author = unescape(match.group(1).strip())
            break

    # 提取标题
    title = ""
    title_patterns = [
        r'class="[^"]*review-title[^"]*"[^>]*>([^<]+)<',
        r'class="[^"]*headline[^"]*"[^>]*>([^<]+)<',
    ]
    for pattern in title_patterns:
        match = re.search(pattern, review_html)
        if match:
            title = unescape(match.group(1).strip())
            break

    # 提取内容
    content = ""
    content_patterns = [
        r'class="[^"]*review-text[^"]*"[^>]*>([^<]+)<',
        r'class="[^"]*review-body[^"]*"[^>]*>(.*?)</div>',
    ]
    for pattern in content_patterns:
        match = re.search(pattern, review_html, re.DOTALL)
        if match:
            content = unescape(re.sub(r'<[^>]+>', ' ', match.group(1)))
            content = re.sub(r'\s+', ' ', content).strip()
            break

    # 提取日期
    date = ""
    date_match = re.search(r'<time[^>]*datetime="([^"]+)"', review_html)
    if date_match:
        date = date_match.group(1)

    review_id = f"ikea-html-{index}"

    return {
        "review_id": review_id,
        "raw_review_id": review_id,
        "author": author,
        "date": date,
        "rating": rating,
        "title": title,
        "content": content,
        "verified": False,
        "source": "html",
        "source_api": "ikea-html-parsed",
        "source_url": product_url,
        "is_product_review": True,
        "medias": [],
    }
