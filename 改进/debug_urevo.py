import sys
sys.path.insert(0, '爬虫')

from scraper_runtime.real_extractor import _http_get_text
import re

url = 'https://www.urevo.com/products/urevo-cyberpad-for-home-treadmill'
print(f"Fetching {url}...")
html = _http_get_text(url)

print(f"HTML length: {len(html)}")
print(f"Has 'judgeme': {'judgeme' in html.lower()}")
print(f"Has 'jdgm-rev': {'jdgm-rev' in html}")
print()

# 查找Judge.me widget
widget_match = re.search(r'<div[^>]*id=["\']judgeme_product_reviews["\']', html)
print(f"Has judgeme_product_reviews div: {widget_match is not None}")

# 查找评论div
rev_patterns = [
    r"<div class='jdgm-rev jdgm-divider-top'",
    r'<div class="jdgm-rev jdgm-divider-top"',
    r"<div class='jdgm-rev'",
    r'<div class="jdgm-rev"',
]

for pattern in rev_patterns:
    matches = re.findall(pattern, html)
    if matches:
        print(f"Pattern '{pattern}' found {len(matches)} times")

# 查找review相关的JSON数据
print("\nSearching for Judge.me data...")
jdgm_data_match = re.search(r'JdgmData\s*=\s*(\{[^;]+\})', html)
if jdgm_data_match:
    print("Found JdgmData!")

# 搜索widget初始化
widget_init = re.search(r'jdgm\.customizeBadges\([^)]+\)', html)
print(f"Has widget init: {widget_init is not None}")

# 查找review count
count_patterns = [
    r'data-number-of-reviews=["\'](\d+)["\']',
    r'data-average-rating=["\']([0-9.]+)["\']',
    r'"reviewCount"\s*:\s*(\d+)',
]

for pattern in count_patterns:
    match = re.search(pattern, html)
    if match:
        print(f"Pattern '{pattern}' matched: {match.group(1)}")

# 保存HTML片段用于分析
snippet_start = html.find('judgeme')
if snippet_start > 0:
    snippet = html[max(0, snippet_start-500):snippet_start+2000]
    print("\n=== HTML snippet around 'judgeme' ===")
    print(snippet[:1000])
