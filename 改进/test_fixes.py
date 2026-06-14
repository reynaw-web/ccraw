"""
测试Judge.me和Ikea的修复
"""
import sys
import os

# 添加爬虫目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '爬虫'))

from scraper_runtime.real_extractor import extract_reviews


def test_url(url, description):
    """测试单个URL"""
    print(f"\n{'='*60}")
    print(f"测试: {description}")
    print(f"URL: {url}")
    print(f"{'='*60}")

    try:
        result = extract_reviews({
            "product_url": url,
            "review_limit": 10
        })

        success = result.get("success", False)
        review_system = result.get("review_system", "Unknown")
        comments_count = result.get("comments_count", 0)

        print(f"✓ 成功: {success}")
        print(f"✓ 系统: {review_system}")
        print(f"✓ 评论数: {comments_count}")

        if "diagnostics" in result:
            diag = result["diagnostics"]
            print(f"✓ 提取方法: {diag.get('extraction_method', 'N/A')}")
            print(f"✓ Product ID: {diag.get('source_product_id', 'N/A')}")
            print(f"✓ Shop Domain: {diag.get('shop_domain', 'N/A')}")

        if comments_count > 0:
            print(f"\n前3条评论预览:")
            for i, review in enumerate(result.get("reviews", [])[:3], 1):
                print(f"  {i}. {review.get('author', 'Unknown')} - {review.get('rating', 0)}星")
                content = review.get('content', '')[:50]
                print(f"     {content}...")

        return success, comments_count

    except Exception as e:
        print(f"✗ 错误: {e}")
        import traceback
        traceback.print_exc()
        return False, 0


def main():
    """运行所有测试"""
    print("开始测试Judge.me和Ikea修复...")

    test_cases = [
        # Judge.me - UREVO (应该有评论)
        ("https://www.urevo.com/products/urevo-cyberpad-for-home-treadmill", "UREVO - Judge.me #1"),
        ("https://www.urevo.com/products/urevo-strol-2s-pro-treadmill", "UREVO - Judge.me #2"),

        # Judge.me - Clouvou升降桌 (应该有评论)
        ("https://www.clouvou.com/collections/tische/products/cleverdesk", "Clouvou升降桌 - Judge.me #1"),
        ("https://www.clouvou.com/collections/tische/products/masterdesk", "Clouvou升降桌 - Judge.me #2"),

        # Judge.me - Clouvou椅子 (已经成功的，验证不会退步)
        ("https://www.clouvou.com/products/cleverseat", "Clouvou椅子 - Judge.me #1"),
        ("https://www.clouvou.com/products/proseat", "Clouvou椅子 - Judge.me #2"),

        # Ikea (需要Playwright)
        ("https://www.ikea.com/de/de/p/trotten-schreibtisch-sitz-steh-weiss-s99429578/", "Ikea #1"),
        ("https://www.ikea.com/de/de/p/mittzon-schreibtisch-sitz-steh-elektrisch-weiss-s59529966/", "Ikea #2"),
    ]

    results = []
    for url, desc in test_cases:
        success, count = test_url(url, desc)
        results.append((desc, success, count))

    # 汇总结果
    print(f"\n{'='*60}")
    print("测试汇总")
    print(f"{'='*60}")

    total = len(results)
    success_count = sum(1 for _, success, _ in results if success)
    with_reviews = sum(1 for _, success, count in results if success and count > 0)

    print(f"总测试数: {total}")
    print(f"成功数: {success_count} ({success_count/total*100:.1f}%)")
    print(f"有评论数: {with_reviews} ({with_reviews/total*100:.1f}%)")

    print("\n详细结果:")
    for desc, success, count in results:
        status = "✓" if success and count > 0 else "✗"
        print(f"  {status} {desc}: {count}条评论")


if __name__ == "__main__":
    main()
