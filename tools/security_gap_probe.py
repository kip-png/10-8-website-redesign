#!/usr/bin/env python3
"""Bounded, read-only 10-8 web gap audit. No redirects off-scope, submissions or exploits.
Public bodies are analyzed in memory, not dumped. Cookies and credential-like data
are suppressed; artifacts contain response headers, hashes and structural evidence.
Use --phase inventory first; --phase followup accepts an explicit JSON request list.
"""
import argparse
import base64
import collections
import datetime as dt
import hashlib
import html
import json
import re
import shlex
import subprocess
import time
from urllib.parse import urljoin, urlsplit, urlunsplit

DOMAIN = '10-8video.com'
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36'
HOSTS = ['www', 'dealers', 'develop', 'services', 'develop.services', 'files', 'updates']
SAFE_HEADERS = {'server', 'date', 'location', 'content-type', 'content-length', 'content-encoding', 'cache-control', 'age', 'vary', 'allow', 'www-authenticate', 'strict-transport-security', 'content-security-policy', 'content-security-policy-report-only', 'x-frame-options', 'x-content-type-options', 'referrer-policy', 'permissions-policy', 'x-powered-by', 'x-aspnet-version', 'x-robots-tag', 'cf-cache-status', 'cf-ray', 'access-control-allow-origin', 'access-control-allow-methods', 'access-control-allow-headers', 'access-control-allow-credentials', 'content-disposition', 'x-cache', 'via', 'x-amz-bucket-region'}


def clean(s):
    s = re.sub(r'(?i)(bearer\s+)[^\s<>"\']+', r'\1[REDACTED]', s)
    s = re.sub(r'(?i)((?:password|passwd|api[_-]?key|secret|access[_-]?token|authorization)[\s"\']*[:=][\s"\']*)[^\s<>"\',;]+', r'\1[REDACTED]', s)
    s = re.sub(r'\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b', '[REDACTED_JWT]', s)
    return s


def safe_url(u):
    p = urlsplit(html.unescape(u))
    return urlunsplit((p.scheme, p.netloc, p.path, '[query-redacted]' if p.query else '', ''))


def owned(u):
    p = urlsplit(u)
    return p.scheme in ('http', 'https') and (p.hostname == DOMAIN or (p.hostname or '').endswith('.' + DOMAIN))


def summary(body, ct, url):
    text = body.decode('utf-8', errors='replace')
    out = {'received_bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}
    is_html = 'html' in ct or text.lstrip().lower().startswith(('<!doctype html', '<html'))
    out['looks_html'] = is_html
    if is_html:
        m = re.search(r'<title[^>]*>(.*?)</title>', text, re.I | re.S)
        out['title'] = clean(html.unescape(m.group(1))) if m else None
        links = re.findall(r'(?:href|src|action)=["\']([^"\']+)', text, re.I)
        out['links'] = sorted({safe_url(urljoin(url, x)) for x in links if not x.startswith(('data:', 'javascript:', '#'))})
        out['script_urls'] = sorted({safe_url(urljoin(url, x)) for x in re.findall(r'<script[^>]+src=["\']([^"\']+)', text, re.I)})
        out['form_actions'] = [safe_url(urljoin(url, x)) for x in re.findall(r'<form[^>]+action=["\']([^"\']*)', text, re.I)]
        out['input_names'] = sorted(set(re.findall(r'<(?:input|textarea|select)[^>]+name=["\']([^"\']+)', text, re.I)))
        out['robots_meta'] = re.findall(r'<meta[^>]+name=["\']robots["\'][^>]*>', text, re.I)
        out['directory_listing'] = bool(re.search(r'(?:Index of /|Directory Listing|<title>[^<]* - /[^<]*</title>)', text, re.I))
    if 'javascript' in ct or urlsplit(url).path.endswith('.js'):
        out['versions'] = sorted(set(re.findall(r'version:["\'](\d+\.\d+\.\d+)["\']', text)))
        out['api_paths'] = sorted(set(re.findall(r'/api/[A-Za-z0-9_./-]+', text)))
        out['owned_urls'] = sorted({safe_url(x) for x in re.findall(r'https?://[a-zA-Z0-9.-]*10-8video\.com[^\s"\'<>`\\]*', text)})
        maps = re.findall(r'sourceMappingURL=([^\s*]+)', text)
        out['inline_source_map_count'] = sum(x.startswith('data:') for x in maps)
        out['source_maps'] = [safe_url(urljoin(url, x)) for x in maps if not x.startswith('data:') and '\\' not in x and x.endswith('.map')]
        decoded = []
        source_paths = set()
        for encoded in re.findall(r'sourceMappingURL=data:application/json[^,]*;base64,([A-Za-z0-9+/=]+)', text):
            try:
                sm = json.loads(base64.b64decode(encoded))
                decoded.append(sm)
                source_paths.update(sm.get('sources', []))
            except (ValueError, TypeError):
                continue
        out['decoded_source_maps'] = len(decoded)
        out['maps_with_source_content'] = sum(bool(sm.get('sourcesContent')) for sm in decoded)
        out['application_source_paths'] = sorted(clean(x) for x in source_paths if re.search(r'webpack://_N_E/\./(?:app|components)/', x))
        out['application_sources_with_content'] = sorted({clean(src) for sm in decoded for src, content in zip(sm.get('sources', []), sm.get('sourcesContent', [])) if content and re.search(r'webpack://_N_E/\./(?:app|components)/', src)})
        out['embedded_next_versions'] = sorted(set(re.findall(r'next@([0-9]+\.[0-9]+\.[0-9]+)', ' '.join(source_paths))))
        out['development_markers'] = [x for x in ['next/dist/client/next-dev.js', 'react-refresh', 'webpack-internal://', '(development)', 'next/dist/client/components/react-dev-overlay'] if x in text]
        out['security_marker_counts'] = {k: len(re.findall(k, text, re.I)) for k in ['turnstile', 'recaptcha', 'hcaptcha', 'localStorage', 'sessionStorage', 'authorization', 'credentials:', 'dangerouslySetInnerHTML', 'sourceMappingURL']}
    if urlsplit(url).path.endswith(('robots.txt', 'security.txt')):
        out['public_policy_text'] = clean(text[:6000])
    if 'xml' in ct or urlsplit(url).path.endswith('.xml'):
        out['sitemap_urls'] = sorted({safe_url(x) for x in re.findall(r'<loc>(.*?)</loc>', text)})
        out['xml_error_codes'] = re.findall(r'<Code>(.*?)</Code>', text)
    out['error_markers'] = [x for x in ['IIS 10.0 Detailed Error', 'HTTP Error 403.14', 'HTTP Error 404.0', 'Stack Trace:', 'Physical Path', 'AccessDenied', 'NoSuchBucket', 'NoSuchKey'] if x in text]
    # Extract only platform and handler diagnostics, never physical paths or request data.
    if 'IIS 10.0 Detailed Error' in text:
        out['iis_diagnostic_labels'] = re.findall(r'<th>(Module|Notification|Handler|Error Code|Logon Method|Logon User)</th>\s*<td>([^<]*)</td>', text)
    return out


def request(spec):
    url = spec['url']
    if not owned(url):
        raise ValueError('Off-scope URL rejected')
    method = spec.get('method', 'GET')
    if method not in ('GET', 'HEAD', 'OPTIONS'):
        raise ValueError('Method rejected')
    cmd = ['curl', '-sS', '--max-time', '18', '--connect-timeout', '6', '-A', UA, '-i']
    if method != 'HEAD':
        cmd += ['--max-filesize', '4000000']
    if method == 'HEAD':
        cmd += ['-I']
    elif method == 'OPTIONS':
        cmd += ['-X', 'OPTIONS']
    if spec.get('resolve'):
        if spec['resolve'] != '173.248.140.111':
            raise ValueError('Only previously verified origin allowed')
        cmd += ['--resolve', f"{urlsplit(url).hostname}:{urlsplit(url).port or (443 if url.startswith('https:') else 80)}:{spec['resolve']}"]
    if spec.get('insecure'):
        cmd += ['--insecure']
    for k, v in spec.get('headers', {}).items():
        if k.lower() not in ('origin', 'access-control-request-method', 'access-control-request-headers'):
            raise ValueError('Only CORS request headers allowed')
        cmd += ['-H', f'{k}: {v}']
    cmd += [url]
    started = dt.datetime.now(dt.timezone.utc).isoformat()
    r = subprocess.run(cmd, capture_output=True, timeout=22)
    data = r.stdout
    raw, sep, body = data.partition(b'\r\n\r\n')
    if not sep:
        raw, sep, body = data.partition(b'\n\n')
    # A CONNECT proxy can add an initial HTTP status block.
    if b'Connection established' in raw and body.startswith(b'HTTP/'):
        raw, sep, body = body.partition(b'\r\n\r\n')
    lines = raw.decode('utf-8', errors='replace').splitlines()
    headers = collections.defaultdict(list)
    cookie_flags = []
    for line in lines[1:]:
        if ':' not in line:
            continue
        k, v = line.split(':', 1)
        k, v = k.lower().strip(), v.strip()
        if k == 'set-cookie':
            cookie_flags.append({'name': v.split('=', 1)[0], 'secure': bool(re.search(r';\s*secure(?:;|$)', v, re.I)), 'httponly': 'httponly' in v.lower(), 'samesite': (re.findall(r'(?i)samesite=([^;]+)', v) or [None])[0]})
        elif k in SAFE_HEADERS:
            headers[k].append(safe_url(v) if k == 'location' else clean(v))
    status = re.search(r'^HTTP/\S+ (\d+)', lines[0] if lines else '')
    identity = spec.get('id') or method + ' ' + url + (' [origin ' + spec['resolve'] + ']' if spec.get('resolve') else '') + (' [cors ' + spec['headers']['Origin'] + ']' if spec.get('headers', {}).get('Origin') else '')
    out = {'id': identity, 'observed_at': started, 'request': spec, 'command': shlex.join(cmd), 'curl_exit': r.returncode, 'error': clean(r.stderr.decode(errors='replace')), 'status_line': lines[0] if lines else None, 'status': int(status.group(1)) if status else None, 'headers': dict(headers), 'cookie_flags': cookie_flags, 'body': summary(body, ' '.join(headers.get('content-type', [])), url)}
    time.sleep(.3)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--phase', choices=['inventory', 'followup'], default='inventory')
    ap.add_argument('--requests', help='Explicit request specs for followup')
    ap.add_argument('--json', required=True)
    ap.add_argument('--previous', help='Previous artifact to compare HTTP statuses/hashes')
    args = ap.parse_args()
    specs = []
    if args.phase == 'inventory':
        for host in [DOMAIN] + [h + '.' + DOMAIN for h in HOSTS]:
            for scheme in ('http', 'https'):
                specs.append({'url': f'{scheme}://{host}/'})
        for path in ('/robots.txt', '/sitemap.xml', '/contact', '/support/warranty-form', '/downloads', '/upload', '/security-audit-missing-20260929'):
            specs.append({'url': 'https://www.' + DOMAIN + path})
        specs.append({'url': 'https://develop.' + DOMAIN + '/robots.txt'})
    else:
        specs = json.load(open(args.requests))
    if len(specs) > 100:
        raise ValueError('Request budget exceeded')
    results = []
    seen = set()
    for spec in specs:
        results.append(request(spec))
        seen.add(spec['url'])
    # Only the public first-party scripts actually referenced by inspected pages.
    if args.phase == 'inventory':
        scripts = sorted({u for r in results for u in r['body'].get('script_urls', []) if owned(u) and '[query-redacted]' not in u})
        for url in scripts[:45]:
            if url not in seen:
                results.append(request({'url': url}))
        scripts_omitted = max(0, len(scripts) - 45)
    else:
        scripts_omitted = 0
    artifact = {'schema': 1, 'observed_at': dt.datetime.now(dt.timezone.utc).isoformat(), 'phase': args.phase, 'scope': DOMAIN, 'request_count': len(results), 'scripts_omitted_by_budget': scripts_omitted, 'results': results}
    if args.previous:
        old = {}
        for r in json.load(open(args.previous))['results']:
            spec = r['request']
            identity = spec.get('id') or spec.get('method', 'GET') + ' ' + spec['url'] + (' [origin ' + spec['resolve'] + ']' if spec.get('resolve') else '') + (' [cors ' + spec['headers']['Origin'] + ']' if spec.get('headers', {}).get('Origin') else '')
            old[identity] = r
        artifact['diff'] = [{'id': r['id'], 'previous_status': old[r['id']]['status'], 'status': r['status'], 'body_changed': old[r['id']]['body']['sha256'] != r['body']['sha256']} for r in results if r['id'] in old and (old[r['id']]['status'] != r['status'] or old[r['id']]['body']['sha256'] != r['body']['sha256'])]
    with open(args.json, 'w') as f:
        json.dump(artifact, f, indent=2)
    print(json.dumps({'artifact': args.json, 'requests': len(results), 'status_counts': dict(collections.Counter(str(r['status']) for r in results)), 'transport_errors': sum(bool(r['curl_exit']) for r in results)}, indent=2))


if __name__ == '__main__':
    main()
