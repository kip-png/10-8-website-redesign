#!/usr/bin/env python3
"""Build the explicit bounded followup list from the first inventory; no network."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
p = root / 'tests/security-gap-inventory-2026-09-29.json'
d = json.loads(p.read_text())
# Never preserve embedded source content in an inventory field.
for r in d['results']:
    b = r['body']
    maps = b.get('source_maps', [])
    if maps:
        b['inline_source_map_count'] = sum(x.startswith('data:') for x in maps)
        b['source_maps'] = [x for x in maps if not x.startswith('data:')]
p.write_text(json.dumps(d, indent=2))
req = []
def add(url, **kwargs):
    req.append({'url': url, **kwargs})

for host in ('www', 'dealers', 'develop', 'services', 'files', 'develop.services'):
    add(f'https://{host}.10-8video.com/', resolve='173.248.140.111')
for host in ('dealers', 'develop', 'files', 'services'):
    for path in ('/.env', '/.git/HEAD', '/web.config'):
        add(f'https://{host}.10-8video.com{path}')
for path in ('/swagger/index.html', '/swagger/v1/swagger.json'):
    add('https://services.10-8video.com' + path)
for endpoint in ('/api/Mail/SendContactNotificationEmail', '/api/Warranty/CreateWarrantyPartsRequest'):
    for origin in ('https://www.10-8video.com', 'https://evil.example', 'null', 'https://develop.10-8video.com'):
        add('https://services.10-8video.com' + endpoint, method='OPTIONS', headers={'Origin': origin, 'Access-Control-Request-Method': 'POST', 'Access-Control-Request-Headers': 'content-type'})
    add('http://services.10-8video.com' + endpoint, method='OPTIONS', headers={'Origin': 'https://www.10-8video.com', 'Access-Control-Request-Method': 'POST', 'Access-Control-Request-Headers': 'content-type'})
add('https://services.10-8video.com/api/Mail/SendContactNotificationEmail', resolve='173.248.140.111', method='OPTIONS', headers={'Origin': 'https://www.10-8video.com', 'Access-Control-Request-Method': 'POST', 'Access-Control-Request-Headers': 'content-type'})
for r in d['results']:
    if r['request']['url'] == 'https://www.10-8video.com/downloads':
        links = [u for u in r['body']['links'] if u.startswith('https://files.10-8video.com/')]
        for u in links:
            add(u, method='HEAD')
            add(u.replace('https:', 'http:', 1), method='HEAD')
add('https://files.10-8video.com/Downloads/')
add('http://files.10-8video.com/Downloads/')
for path in ('/_next/static/chunks/app/page.js', '/_next/static/chunks/app/layout.js'):
    add('https://develop.10-8video.com' + path)
for path in ('/apply', '/login'):
    # Only paths that are actually linked from the dealer landing page.
    target = 'https://dealers.10-8video.com' + path
    if any(target in r['body'].get('links', []) for r in d['results']):
        add(target)
out = root / 'tests/security-gap-followup-requests-2026-09-29.json'
out.write_text(json.dumps(req, indent=2))
print('Explicit followup requests:', len(req))
print(out)
