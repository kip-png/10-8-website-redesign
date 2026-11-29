#!/usr/bin/env python3
"""Create bounded final validation requests and capture protocol/public-vendor evidence."""
import datetime as dt
import hashlib
import html
import json
from pathlib import Path
import re
import socket
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from security_gap_probe import clean, UA

root = Path(__file__).resolve().parents[1]
previous = json.loads((root / 'tests/security-gap-followup-2026-09-29.json').read_text())
req = [r['request'] for r in previous['results'] if r['request'].get('method') == 'HEAD' or '/_next/static/chunks/app/' in r['request']['url']]
for scheme in ('http', 'https'):
    req.append({'url': scheme + '://files.10-8video.com/Downloads/10-8_Player_SD.zip'})
req.append({'url': 'https://files.10-8video.com/Downloads/dvr-JH8A323-1080P-E8-4G-Ept-T24031440.zip', 'method': 'HEAD', 'resolve': '173.248.140.111'})
req.append({'url': 'https://develop.services.10-8video.com/api/Mail/SendContactNotificationEmail', 'method': 'OPTIONS', 'resolve': '173.248.140.111', 'headers': {'Origin': 'https://develop.10-8video.com', 'Access-Control-Request-Method': 'POST', 'Access-Control-Request-Headers': 'content-type'}})
req.append({'url': 'https://develop.services.10-8video.com/'})
(root / 'tests/security-gap-validation-requests-2026-09-29.json').write_text(json.dumps(req, indent=2))
evidence = []
def append(kind, command, raw, **kwargs):
    evidence.append({'kind': kind, 'observed_at': dt.datetime.now(dt.timezone.utc).isoformat(), 'command': command, 'raw': clean(raw), **kwargs})

for name, typ in [('ftp.10-8video.com','A'),('mail.10-8video.com','A'),('webmail.10-8video.com','A'),('10-8video.com','CAA'),('10-8video.com','DS'),('_dmarc.10-8video.com','TXT'),('_smtp._tls.10-8video.com','TXT'),('_mta-sts.10-8video.com','TXT')]:
    cmd = ['dig', '+noall', '+answer', '+comments', name, typ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    append('dns', ' '.join(cmd), r.stdout, exit=r.returncode)
for connect, sni in [('www.10-8video.com:443','www.10-8video.com'),('173.248.140.111:443','www.10-8video.com')]:
    for proto in ('tls1','tls1_1','tls1_2'):
        cmd = ['openssl', 's_client', '-'+proto, '-connect', connect, '-servername', sni]
        try:
            r = subprocess.run(cmd, input='', capture_output=True, text=True, timeout=15)
            # Never persist SSL session material.
            selected = [l for l in (r.stdout+'\n'+r.stderr).splitlines() if re.search(r'^(?:New,|\s*Protocol\s*:|\s*Cipher\s*:|\s*Verify return code:|.*alert protocol version|.*no protocols available|.*handshake failure)', l)]
            append('tls', ' '.join(cmd) + ' </dev/null [output filtered to protocol/cipher/verification]', '\n'.join(selected), exit=r.returncode)
        except subprocess.TimeoutExpired:
            append('tls', ' '.join(cmd), 'TIMEOUT: no pass inferred', exit=None)
try:
    with socket.create_connection(('173.248.140.111', 21), timeout=5) as s:
        s.settimeout(3)
        banner = s.recv(4096).decode(errors='replace')
        s.sendall(b'QUIT\r\n')
        try:
            bye = s.recv(4096).decode(errors='replace')
        except socket.timeout:
            bye = ''
    append('ftp-banner', 'python3 tools/security_gap_validate.py [TCP 21 greeting then QUIT only]', banner+bye)
except OSError as e:
    append('ftp-banner', 'python3 tools/security_gap_validate.py', str(e))
for u in ['https://nextjs.org/support-policy','https://nextjs.org/blog/nextjs-security-update-september-22-2026','https://nextjs.org/blog/upcoming-nextjs-security-release-september-2026']:
    cmd = ['curl', '-sS', '--max-time', '30', '-A', UA, u]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=35)
    text = re.sub(r'<script\b[^>]*>.*?</script>', '', r.stdout, flags=re.S)
    text = re.sub(r'\s+', ' ', html.unescape(re.sub('<[^>]+>', ' ', text)))
    append('vendor-reference', 'curl -sS --max-time 30 ' + u, text, exit=r.returncode, html_sha256=hashlib.sha256(r.stdout.encode()).hexdigest())
(root / 'tests/security-gap-protocols-2026-09-29.json').write_text(json.dumps({'results': evidence}, indent=2))
print('Validation HTTP request count:', len(req))
print('Protocol/reference records:', len(evidence))
for x in evidence:
    if x['kind'] in ('tls','ftp-banner'):
        print(x['kind'],x['command'],x['raw'])
