"""
快速验证修复 - 直接调用提取器
不需要启动HTTP服务器
"""
import sys
import os
import io

# 设置UTF-8输出
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# 添加爬虫目录到路径
script_dir = os.path.dirname(os.path.abspath(__file__))
crawler_dir = os.path.join(script_dir, '爬虫')
sys.path.insert(0, crawler_dir)

print(f"Python路径: {sys.executable}")
print(f"工作目录: {os.getcwd()}")
print(f"爬虫目录: {crawler_dir}")
print()


def test_single_url(url, description):
    """测试单个URL"""
    print(f"\n{'='*70}")
    print(f"测试: {description}")
    print(f"URL: {url[:60]}...")
    print(f"{'='*70}")

    try:
        from scraper_runtime.real_extractor import extract_reviews

        result = extract_reviews({
            "product_url": url,
            "review_limit": 10
        })

        success = result.get("success", False)
        review_system = result.get("review_system", "Unknown")
        comments_count = result.get("comments_count", 0)

        status_icon = "✓" if (success and comments_count > 0) else "✗"

        print(f"{status_icon} 成功: {success}")
        print(f"{status_icon} 评论系统: {review_system}")
        print(f"{status_icon} 评论数: {comments_count}")

        if "diagnostics" in result:
            diag = result["diagnostics"]
            method = diag.get('extraction_method', diag.get('source_api', 'N/A'))
            print(f"  提取方法: {method}")

            if diag.get('shop_domain'):
                print(f"  Shop Domain: {diag.get('shop_domain')}")
            if diag.get('source_product_id'):
                print(f"  Product ID: {diag.get('source_product_id')}")

        if comments_count > 0:
            print(f"\n  前2条评论:")
            for i, review in enumerate(result.get("reviews", [])[:2], 1):
                author = review.get('author', 'Unknown')
                rating = review.get('rating', 0)
                content = (review.get('content', '') or review.get('title', ''))[:40]
                print(f"    {i}. {author} - {rating}星: {content}...")

        return success and comments_count > 0

    except Exception as e:
        print(f"✗ 错误: {type(e).__name__}: {e}")
        if "--verbose" in sys.argv:
            import traceback
            traceback.print_exc()
        return False


def main():
    """主测试函数"""
    print("=" * 70)
    print("Judge.me + Ikea 修复验证")
    print("=" * 70)
    print()

    # 定义测试用例
    test_cases = [
        # === Judge.me 修复验证 ===
        ("Judge.me", [
            ("https://www.urevo.com/products/urevo-cyberpad-for-home-treadmill",
             "UREVO CyberPad (应有26条)"),
            ("https://www.urevo.com/products/urevo-strol-2s-pro-treadmill",
             "UREVO Strol 2S (应有64条)"),
            ("https://www.clouvou.com/collections/tische/products/cleverdesk",
             "Clouvou CleverDesk (应有2条)"),
            ("https://www.clouvou.com/collections/tische/products/masterdesk",
             "Clouvou MasterDesk (应有2条)"),
            # 验证不退步
            ("https://www.clouvou.com/products/cleverseat",
             "Clouvou CleverSeat (已成功-验证)"),
        ]),

        # === Ikea 修复验证 ===
        ("Ikea", [
            ("https://www.ikea.com/de/de/p/trotten-schreibtisch-sitz-steh-weiss-s99429578/",
             "Ikea TROTTEN (应有480条)"),
            ("https://www.ikea.com/de/de/p/mittzon-schreibtisch-sitz-steh-elektrisch-weiss-s59529966/",
             "Ikea MITTZON"),
        ]),
    ]

    all_results = []

    for category, urls in test_cases:
        print(f"\n{'#'*70}")
        print(f"# {category} 测试")
        print(f"{'#'*70}")

        category_results = []
        for url, desc in urls:
            success = test_single_url(url, desc)
            category_results.append((desc, success))
            all_results.append((category, desc, success))

        # 分类汇总
        success_count = sum(1 for _, s in category_results if s)
        total = len(category_results)
        print(f"\n{category} 汇总: {success_count}/{total} 成功")

    # 总汇总
    print(f"\n{'='*70}")
    print("总体汇总")
    print(f"{'='*70}")

    total_tests = len(all_results)
    total_success = sum(1 for _, _, s in all_results if s)

    print(f"总测试数: {total_tests}")
    print(f"成功数: {total_success}")
    print(f"成功率: {total_success/total_tests*100:.1f}%")

    print(f"\n详细结果:")
    for category, desc, success in all_results:
        icon = "✓" if success else "✗"
        print(f"  {icon} [{category}] {desc}")

    # 判定修复是否成功
    judge_me_success = sum(1 for cat, _, s in all_results if cat == "Judge.me" and s)
    ikea_success = sum(1 for cat, _, s in all_results if cat == "Ikea" and s)

    print(f"\n{'='*70}")
    print("修复效果评估")
    print(f"{'='*70}")
    print(f"Judge.me修复: {judge_me_success}/5 成功 {'✓' if judge_me_success >= 4 else '✗ 需要调试'}")
    print(f"Ikea修复: {ikea_success}/2 成功 {'✓' if ikea_success >= 1 else '✗ 需要调试'}")

    if total_success >= 6:
        print(f"\n✓✓✓ 修复成功！至少6个URL可以正常提取评论")
    elif total_success >= 4:
        print(f"\n⚠ 部分修复成功，但有些URL仍需调试")
    else:
        print(f"\n✗ 修复效果不佳，需要深入调试")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n测试被用户中断")
    except Exception as e:
        print(f"\n\n测试脚本错误: {e}")
        import traceback
        traceback.print_exc()
