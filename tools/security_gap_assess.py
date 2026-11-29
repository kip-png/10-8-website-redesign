#!/usr/bin/env python3
"""Offline baseline comparison and evidence assertions. Does not contact any host.
Exit 1: verified failures or an evidence assertion/parse failure. Exit 0: no failures.
Read the output: an exception is an incomplete assessment, never a clean result.
This is an evidence assessment, not a substitute for fresh probes.
"""
import collections
import datetime as dt
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / 'tests'
DATE = '2026-09-29'
def load(name):
    return json.loads((TESTS / name).read_text())

def identity(spec):
    return spec.get('id') or spec.get('method', 'GET') + ' ' + spec['url'] + (' [origin ' + spec['resolve'] + ']' if spec.get('resolve') else '') + (' [cors ' + spec['headers']['Origin'] + ']' if spec.get('headers', {}).get('Origin') else '')

# Normalize early artifacts so comparisons distinguish edge/origin and CORS origins.
# Remove parser-only pseudo-map URLs and old broad source labels. Do not change observations.
files = ['inventory', 'followup', 'validation', 'final']
artifacts = {}
for phase in files:
    path = TESTS / f'security-gap-{phase}-{DATE}.json'
    d = json.loads(path.read_text())
    for r in d['results']:
        r['id'] = identity(r['request'])
        b = r['body']
        if 'source_maps' in b:
            b['source_maps'] = [u for u in b['source_maps'] if u.startswith('https://') and '\\' not in u and u.endswith('.map')]
        if 'application_source_paths' in b:
            b['application_source_paths'] = [u for u in b['application_source_paths'] if 'webpack://_N_E/./app/' in u or 'webpack://_N_E/./components/' in u]
    if phase == 'validation':
        old = {r['id']: r for r in artifacts['followup']['results']}
        d['diff'] = [{'id': r['id'], 'previous_status': old[r['id']]['status'], 'status': r['status'], 'body_changed': old[r['id']]['body']['sha256'] != r['body']['sha256']} for r in d['results'] if r['id'] in old and (old[r['id']]['status'] != r['status'] or old[r['id']]['body']['sha256'] != r['body']['sha256'])]
    path.write_text(json.dumps(d, indent=2))
    artifacts[phase] = d

v = artifacts['validation']['results']
f = artifacts['final']['results']
i = artifacts['inventory']['results']
p = artifacts['followup']['results']
protocols = load(f'security-gap-protocols-{DATE}.json')['results']
checks = []
def add(cid, severity, verdict, confidence, description, records, evidence):
    checks.append({'id': cid, 'severity': severity, 'verdict': verdict, 'confidence': confidence, 'description': description, 'observed_at': max([r.get('observed_at', '') for r in records] or ['']), 'record_ids': [r.get('id', r.get('command')) for r in records], 'evidence': evidence})

http = [r for r in v if r['request']['url'].startswith('http://files.') and r['request'].get('method') == 'HEAD']
gets = [r for r in v if r['request'].get('method', 'GET') == 'GET' and r['request']['url'].endswith('/10-8_Player_SD.zip')]
assert len(http) == 8 and len(gets) == 2
assert all(r['status'] == 200 and r['curl_exit'] == 0 and not r['headers'].get('location') for r in http+gets)
assert len({r['body']['sha256'] for r in gets}) == 1
add('R-01', 'High', 'FAIL', 'verified', 'Software and firmware downloads are available over cleartext HTTP.', http+gets, {'http_head_200_count': len(http), 'sample_bytes': gets[0]['body']['received_bytes'], 'sample_sha256': gets[0]['body']['sha256'], 'signature_enforcement': 'unverified'})
maps = [r for r in f if '/_next/static/chunks/app/' in r['request']['url']]
sources = sorted({s for r in maps for s in r['body']['application_sources_with_content']})
assert len(sources) == 7 and all(r['curl_exit'] == 0 and r['status'] == 200 for r in maps)
add('R-02', 'Medium', 'FAIL', 'verified', 'Public staging bundles disclose 7 application source files through inline maps.', maps, {'source_paths': sources, 'runtime_development_mode': 'likely; process configuration not inspected', 'server_source_or_secrets': 'not established'})
staging = [r for r in v if r['request'].get('method') == 'OPTIONS']
assert len(staging) == 1 and staging[0]['status'] == 204 and staging[0]['curl_exit'] == 0
assert staging[0]['headers']['access-control-allow-origin'] == ['https://develop.10-8video.com']
add('R-03', 'High', 'FAIL', 'verified', 'Staging API CORS responder is reachable directly at production origin despite edge TLS failure.', staging, {'status': 204, 'allow_origin': staging[0]['headers']['access-control-allow-origin'], 'backend_POST_auth_and_route_execution': 'unverified; OPTIONS can be middleware-wide'})
legacy_tls = [r for r in protocols if r['kind'] == 'tls' and '-connect 173.248.140.111' in r['command'] and '-tls1_2' not in r['command']]
assert len(legacy_tls) == 2 and all('Verify return code: 0 (ok)' in r['raw'] and 'Cipher    : ECDHE-RSA-AES256-SHA' in r['raw'] for r in legacy_tls)
add('R-04', 'Medium', 'FAIL', 'verified', 'Origin also accepts TLS 1.0 and TLS 1.1; edge-only remediation is incomplete.', legacy_tls, [r['raw'] for r in legacy_tls])

cors = [r for r in p if r['request'].get('method') == 'OPTIONS' and r['request']['url'].startswith('https://services.') and not r['request'].get('resolve')]
assert len(cors) == 8 and all(r['status'] == 204 and r['curl_exit'] == 0 for r in cors)
assert all(r['headers'].get('access-control-allow-origin') == ['https://www.10-8video.com'] if r['request']['headers']['Origin'] == 'https://www.10-8video.com' else not r['headers'].get('access-control-allow-origin') for r in cors)
add('P-01', 'Pass', 'PASS', 'verified', 'Contact and warranty preflights permit www and withhold ACAO from hostile, null, and staging origins.', cors, {'preflights': 8, 'does_not_prove': 'POST authorization, anti-spam, rate limits or CSRF protection'})
sensitive = [r for r in p if r['request']['url'].endswith(('/.env','/.git/HEAD','/web.config','/swagger/index.html','/swagger/v1/swagger.json'))]
assert len(sensitive) == 14 and all(r['curl_exit'] == 0 and r['status'] == 404 for r in sensitive)
add('P-02', 'Pass', 'PASS', 'verified', 'Expanded sensitive-file and Swagger sample returns 404.', sensitive, {'count': 14, 'scope': 'Exact paths only; not all possible files.'})
listing = [r for r in i+p if r['request']['url'] in ['https://files.10-8video.com/','https://updates.10-8video.com/','https://files.10-8video.com/Downloads/'] and not r['request'].get('resolve')]
assert len(listing) == 3 and all(r['status'] == 403 and r['curl_exit'] == 0 for r in listing)
add('P-03', 'Pass', 'PASS', 'verified', 'Listing requests denied at sampled download roots and directory.', listing, {'does_not_prove': 'Private object access control or download transport security'})
redirects = [r for r in i if r['request']['url'] in ['http://10-8video.com/','https://10-8video.com/','http://www.10-8video.com/','http://dealers.10-8video.com/','http://develop.10-8video.com/','http://updates.10-8video.com/']]
assert len(redirects) == 6 and all(r['status'] == 301 and r['curl_exit'] == 0 and r['headers']['location'][0].startswith('https://') for r in redirects)
add('P-04', 'Pass', 'PASS', 'verified', 'Observed redirect hops target HTTPS on apex/www/dealers/develop/updates.', redirects, {'excluded': 'files and services are not global redirect passes'})
new = load(f'security-rerun-{DATE}.json')['results']
old = load(f'security-probe-warden-{DATE}.json')['results']
old_by_id = {r['id']: r for r in old}
changes = [{'id':r['id'],'old':old_by_id.get(r['id'],{}).get('status'),'new':r['status']} for r in new if old_by_id.get(r['id'],{}).get('status') != r['status']]
report = {'observed_at': dt.datetime.now(dt.timezone.utc).isoformat(), 'local_date': DATE, 'legacy_counts': dict(collections.Counter(r['status'] for r in new)), 'legacy_verdict_changes': changes, 'legacy_gate_warning': 'Historical compatibility only. Contains unconditional/fail-open PASS logic; not a launch certification.', 'expanded_http_request_count': sum(d['request_count'] for d in artifacts.values()), 'expanded_results': checks, 'expanded_counts': dict(collections.Counter(r['verdict'] for r in checks)), 'limitations': ['No exploit, auth, POST, load, customer-system or third-party-host probes.', 'Newly identified observations cannot be dated to the first audit.', 'Edge TLS failure on develop.services remains operationally unverified as to cause.', 'No server configuration, OS support entitlement, binary signatures, patch inventory, or production secrets inspected.', 'No consent-runtime or full sitemap crawl in this security pass.']}
out = TESTS / f'security-gap-assessment-{DATE}.json'
out.write_text(json.dumps(report, indent=2))
print(json.dumps({k:report[k] for k in ['legacy_counts','legacy_verdict_changes','expanded_http_request_count','expanded_counts']}, indent=2))
print(out)
sys.exit(1 if any(r['verdict']=='FAIL' for r in checks) else 0)
