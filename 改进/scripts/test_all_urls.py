#!/usr/bin/env python3
"""
从完整测试集.md提取URL并完整测试所有76个有效URL
"""
import urllib.request
import json
import time
import sys

# 读取有效URL
with open('D:/桌面/6.12/改进/valid_urls_from_source.txt', 'r', encoding='utf-8') as f:
    urls = [line.strip() for line in f if line.strip()]

print(f"Total URLs to test: {len(urls)}")
print()

results = []

for i, url in enumerate(urls, 1):
    print(f"[{i}/{len(urls)}] Testing: {url[:80]}...")

    try:
        req_data = json.dumps({"product_url": url, "review_limit": 10}).encode('utf-8')
        req = urllib.request.Request(
            'http://127.0.0.1:8765/extract-reviews',
            data=req_data,
            headers={'Content-Type': 'application/json'}
        )

        response = urllib.request.urlopen(req, timeout=60)
        result = json.loads(response.read().decode('utf-8'))

        count = result.get('comments_count', 0)
        system = result.get('review_system', 'unknown')
        success = result.get('success', False)

        results.append({
            'url': url,
            'count': count,
            'system': system,
            'success': success,
            'status': 'success' if count > 0 else 'fail'
        })

        if count > 0:
            print(f"  OK {count} ({system})")
        else:
            print(f"  FAIL 0 ({system})")

    except Exception as e:
        print(f"  ERROR: {str(e)[:50]}")
        results.append({
            'url': url,
            'count': 0,
            'system': 'error',
            'success': False,
            'status': 'error',
            'error': str(e)
        })

    time.sleep(1)

# 统计
successes = [r for r in results if r['count'] > 0]
failures = [r for r in results if r['count'] == 0]

print()
print("=== Complete ===")
print(f"Success: {len(successes)}/{len(urls)} ({round(len(successes)/len(urls)*100, 1)}%)")
print(f"Failed: {len(failures)}/{len(urls)}")

# 保存结果
with open('D:/桌面/6.12/改进/complete-test-results.json', 'w', encoding='utf-8') as f:
    json.dump({
        'total': len(urls),
        'success_count': len(successes),
        'fail_count': len(failures),
        'success_rate': len(successes) / len(urls),
        'results': results
    }, f, ensure_ascii=False, indent=2)

print()
print("Results saved to: complete-test-results.json")
