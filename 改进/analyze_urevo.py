import sys
sys.path.insert(0, '爬虫')

from scraper_runtime.real_extractor import _http_get_text
import re

url = 'https://www.urevo.com/products/urevo-cyberpad-for-home-treadmill'
print(f"Analyzing {url}...\n")
html = _http_get_text(url)

# 查找评论系统
systems = ['stamped', 'yotpo', 'loox', 'reviews.io', 'reviewsio', 'okendo', 'trustpilot', 'judgeme', 'judge.me']
print('Review systems detected:')
found_system = False
for system in systems:
    if system in html.lower():
        print(f'  ✓ {system.capitalize()}')
        found_system = True

if not found_system:
    print('  ✗ No known review system detected')

# 查找Shopify特征
print('\nShopify detection:')
if 'Shopify.theme' in html or '__st' in html:
    print('  ✓ Shopify store confirmed')

    # 查找Shopify app embed
    if 'shopify-app' in html.lower():
        print('  ✓ Has Shopify apps')

# 查找Stamped.io特征
print('\nStamped.io detection:')
stamped_indicators = [
    'SPR.initRatingHandler',
    'stamped.io',
    'stampedReviews',
    'spr-badge',
    'spr-container',
]

for indicator in stamped_indicators:
    if indicator in html:
        print(f'  ✓ Found: {indicator}')

# 提取reviewCount
review_count_match = re.search(r'data-number-of-reviews="(\d+)"', html)
if review_count_match:
    print(f'\n✓ Review count in meta: {review_count_match.group(1)}')

# 查找Stamped API key
api_key_match = re.search(r'stamped[^}]*apiKey["\']?\s*:\s*["\']([^"\']+)["\']', html, re.IGNORECASE)
if api_key_match:
    print(f'✓ Stamped API key: {api_key_match.group(1)}')

# 查找产品ID
product_id_patterns = [
    r'"id"\s*:\s*(\d+)',
    r'product_id["\']?\s*:\s*["\']?(\d+)',
]

print('\nProduct IDs found:')
for pattern in product_id_patterns:
    matches = re.findall(pattern, html)
    if matches:
        # 去重
        unique = list(set(matches))
        print(f'  Pattern "{pattern}": {unique[:3]}')

print('\n' + '='*60)
print('CONCLUSION:')
if 'stamped' in html.lower() or 'SPR.' in html:
    print('✓ UREVO uses Stamped.io review system')
    print('✗ NOT Judge.me as previously thought')
else:
    print('? Unable to determine review system')
