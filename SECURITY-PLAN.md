---
title: 10-8 Website Security Plan
type: plan
status: active
created: 2026-09-29
updated: 2026-09-29
owner: Kip (website); Kyle (DEMS and desktop software, out of scope)
tags: [10-8-video, website, security, cloudflare, remediation, plan]
created_by: Johnny5
related:
  - "[[10-8 Website — Security Audit 2026-09-29]]"
  - "[[10-8 Website — Multi-Page Build Status]]"
  - "[[10-8 Website — Launch Readiness Audit 2026-09-14]]"
---

# 10-8 Website Security Plan

This is the durable record of the September 29, 2026 security review of the 10-8 Video web estate and the plan for fixing every finding as part of the new website launch. The dated evidence snapshot lives in [[10-8 Website — Security Audit 2026-09-29]]. This document is the one to work from.

**Scope.** The public website `10-8video.com` and every subdomain found in Certificate Transparency logs. DEMS and the desktop software belong to Kyle and are not covered here.

**Repo artifacts.**
- `site/tools/security_probe.py` reruns every check in this document. Exit code 0 means every FAIL item is fixed.
- `site/tests/security-baseline-2026-09-29.json` is the machine-readable baseline (12 FAIL, 9 WARN, 7 PASS).
- `site/SECURITY-LAUNCH.md` is a copy of the audit, kept in the repo so the person publishing sees it.
- `site/public/_headers` carries the security header set for the new site.

---

## 1. What was done

### 1.1 Why this review happened

A Huntress MSP licensing link prompted a broader question: how secure are the 10-8 website, servers, and software. Huntress does not apply because 10-8 is not an MSP. The review was pointed at the public web estate instead.

### 1.2 Rules of engagement

Every probe was passive or low-touch and repeatable by anyone on the internet:

- DNS lookups (A, AAAA, NS, MX, CAA, DS, TXT, DKIM selectors, DMARC, MTA-STS).
- Certificate Transparency search through the certspotter API to list subdomains.
- HTTP HEAD and GET requests with a normal browser user agent.
- TLS handshakes for each protocol version.
- TCP connect checks on a short port list against two non-Cloudflare IPs.
- A CORS preflight (`OPTIONS`) against the contact form API, using both a hostile origin and the real one.
- Requests for well-known sensitive paths (`.env`, `.git/HEAD`, `web.config`, `elmah.axd`, `trace.axd`, Swagger).

Nothing was exploited. No logins were attempted, no forms were submitted, and no payloads were sent. The FTP check read the greeting banner and disconnected with `QUIT`.

### 1.3 Method, step by step

1. **Found the project.** Located the redesign build (`~/projects/10-8-video-redesign/site`, Astro 5.14 static) and its vault notes. Confirmed the new build already ships a `_headers` file from the September 14 launch audit, so this pass concentrated on security rather than SEO.
2. **Surface headers.** Read response headers on `www`. No security headers were present, and the stack was disclosed (`X-Powered-By: Next.js`, `ARR/3.0`, `ASP.NET`).
3. **DNS and email posture.** Cloudflare nameservers, Google Workspace MX, SPF present, DMARC at `p=none` with no reporting address, no CAA, no DNSSEC, no MTA-STS.
4. **Subdomain inventory.** Certificate Transparency returned `dealers`, `develop`, `develop.services`, `files`, `services`, `updates`, `www`, and a wildcard certificate.
5. **Wildcard detection.** A random label resolved to Cloudflare, which proved wildcard DNS was on. Brute-forced names therefore meant nothing, and only records pointing away from Cloudflare were meaningful.
6. **Off-CDN records.** Three turned up: `ftp` pointing to `173.248.140.111` (Handy Networks, Denver) and `mail`/`webmail` pointing to `198.57.200.61` (Unified Layer, which is Bluehost or HostGator, Phoenix).
7. **Origin confirmation.** Requests pinned to `173.248.140.111` with `curl --resolve` returned the live `www` site (HTTP 200, 103,915 bytes, identical title), plus `dealers`, `develop`, `files`, and the `services` API, all behind a publicly trusted `CN=10-8video.com` certificate. That IP is the production origin, and anyone can reach it without passing through Cloudflare.
8. **Exposed services on the origin.** Ports 21, 80, and 443 were open. The port 21 banner read `220-FileZilla Server 0.9.60 beta`. An FTPS STARTTLS attempt returned no certificate, which suggests logins travel in cleartext.
9. **Framework versions.** Read the `version:"x.y.z"` string from the served Next.js chunks: `www` runs 14.2.35 and `dealers` runs 15.5.20. Checked against nextjs.org's support policy (14.x unsupported) and the September 2026 security posts (15.5.26 is current, with 15.5.27 scheduled for September 30).
10. **Staging exposure.** `develop.10-8video.com` returned a full site to anonymous visitors, emitted `robots: index, follow` in the page despite a `Disallow: /` robots.txt, and loaded GTM, Microsoft Clarity, Zoho PageSense, Chatbase, and LinkedIn pixels with no consent code.
11. **TLS.** Cloudflare's edge accepted TLS 1.0 and 1.1. TLS 1.3 worked. The Google Trust Services certificate is valid through November 30, 2026, and auto-renews.
12. **Controls that held.** The API rejected the hostile CORS origin, and no sensitive files were served. `OPTIONS` and `TRACE` returned 405, the S3 update bucket and the files host returned 403 at the root, and HTTP redirected to HTTPS.
13. **Recorded and wired in.** Wrote the audit note, added a security launch gate to the build status note, mirrored the audit into the repo, and removed `preload` from the new site's HSTS header (see 3.3).
14. **Made it repeatable.** Wrote `tools/security_probe.py` and ran it to produce the baseline JSON. It reproduced every manual finding.

---

## 2. Findings

Severity reflects real-world risk to a company that sells evidence equipment to police agencies.

### Critical

| ID | Finding | Evidence |
|---|---|---|
| C1 | Origin IP exposed and reachable directly, which bypasses Cloudflare's WAF, DDoS protection, and any edge rules | `ftp` record points to `173.248.140.111`, which serves every hostname directly with a valid certificate |
| C2 | Unmaintained FTP server on the production origin | FileZilla Server 0.9.60 beta on port 21, probably cleartext authentication |
| C3 | Production site on an unsupported framework | `www` on Next.js 14.2.35. The 14.x line got no fixes in the May 2026 release (13 advisories covering middleware bypass, SSRF, cache poisoning, and XSS) |

### High

| ID | Finding | Evidence |
|---|---|---|
| H1 | Staging site public and indexable, with trackers firing without consent | `develop` returns 200 to anyone and loads 6 tracking scripts |
| H2 | No security headers on any web host | HSTS, CSP, X-Frame-Options, nosniff, and Referrer-Policy all absent on `www`, `dealers`, and `develop` |
| H3 | Email spoofable | DMARC is `p=none` with no `rua` address. DKIM was not found at common selectors |
| H4 | `dealers` behind on patches | Next.js 15.5.20, where the floor is 15.5.26 |

### Medium

| ID | Finding | Evidence |
|---|---|---|
| M1 | Wildcard DNS | Any label resolves, which helps phishing subdomains look legitimate |
| M2 | Stale DNS records | `mail`/`webmail` point to a retired Bluehost/HostGator IP |
| M3 | Legacy TLS accepted | TLS 1.0 and 1.1 negotiate at the Cloudflare edge |
| M4 | Stack disclosure | `X-Powered-By` headers on every host, and `Server: Microsoft-HTTPAPI/2.0` on the bare origin |
| M5 | No CAA record | Any certificate authority may issue for the domain |
| M6 | No DNSSEC | No DS record at the registrar |

### Low

| ID | Finding | Evidence |
|---|---|---|
| L1 | No security.txt | `/.well-known/security.txt` returns 404 |
| L2 | No MTA-STS or TLS-RPT | Not published |
| L3 | CSP soft spots in the new build | `'unsafe-inline'` in `script-src`, and `www.gstatic.com` allowed for the model-viewer decoders |

### Passed

- API CORS allows only `https://www.10-8video.com`, with POST and content-type only.
- No `.env`, `.git`, `web.config`, ELMAH, trace, or Swagger exposure on `www` or `services`.
- `OPTIONS` and `TRACE` are rejected.
- The `updates` bucket (CloudFront to S3) and the `files` host deny listing.
- HTTP redirects to HTTPS, and the certificate is valid and auto-renewing.
- SPF covers Google, Zoho, and zcsend.

---

## 3. Remediation plan

Four phases. Phase 0 does not wait for the new site because C1 and C2 are live exposures today. Everything else rides the launch.

### Phase 0: Now, before the relaunch (about an hour of server-admin time)

| Step | Action | Closes |
|---|---|---|
| 0.1 | Delete the `ftp` DNS record, or switch it to proxied if anything still uses the hostname for web traffic | C1 (partly) |
| 0.2 | Stop and disable FileZilla Server, and close port 21 in Windows Firewall and at the host's network firewall. If file transfer is still needed, use SFTP over Tailscale or presigned S3 uploads, following the existing `updates` bucket pattern | C2 |
| 0.3 | Restrict inbound 80/443 on the origin to Cloudflare's published ranges (cloudflare.com/ips) | C1 |
| 0.4 | Delete `mail` and `webmail` records | M2 |
| 0.5 | Bump `dealers` to Next.js 15.5.26, then 15.5.27 once it ships on September 30 | H4 |
| 0.6 | Put `develop` behind Cloudflare Access (one-time email PIN for the team), or take it offline | H1 |
| 0.7 | Cloudflare: SSL/TLS, set Minimum TLS Version to 1.2 | M3 |
| 0.8 | Change DMARC to `v=DMARC1; p=none; rua=mailto:<reporting address>` so reports start collecting while the new site is built (Cloudflare's free DMARC Management can receive them) | H3 (starts) |

If the relaunch is more than a few weeks out, add **0.9: upgrade `www` to Next.js 15.5.26 or later**, or knowingly accept C3 until launch day.

### Phase 1: At launch of the new site

Decide the host first, because it controls how headers and redirects are applied.

| Host option | Headers and redirects | Origin exposure |
|---|---|---|
| **Cloudflare Pages (recommended)** | `_headers` and `_redirects` apply as-is | No origin server exists. C1, C2, and C3 disappear for the marketing site |
| Netlify | `_headers` and `_redirects` apply as-is | No origin server exists |
| Existing IIS box behind Cloudflare | Headers must be recreated as Cloudflare Transform Rules or in `web.config`. `_redirects` must become Cloudflare Bulk Redirects or IIS rewrite rules | Origin lockdown from Phase 0 must be finished and kept |

Launch checklist:

- [ ] **1.1 Headers live.** Confirm the `_headers` set on `/`, a blog post, and the 404 page.
- [ ] **1.2 HSTS staged.** Ship `max-age=31536000; includeSubDomains` with no `preload` (already set in `_headers`). `includeSubDomains` forces HTTPS on `files`, `updates`, `dealers`, and any future subdomain, so every one of them must serve valid HTTPS before launch.
- [ ] **1.3 Stack headers removed.** Cloudflare Transform Rule "Remove response header" for `X-Powered-By`, `Server`, and `X-AspNet-Version` on every hostname, which covers `services` and `files` too.
- [ ] **1.4 SSL mode.** Full (strict). Always Use HTTPS on. TLS 1.3 on.
- [ ] **1.5 WAF.** Enable the Cloudflare managed ruleset. Add a rate-limit rule on `services.10-8video.com/api/*` POSTs (starting point: 10 per minute per IP). Turn on Bot Fight Mode.
- [ ] **1.6 Turnstile.** Create a site key, enable the slot already built into `QuoteForm.astro`, and add server-side token verification to the `services` API (this needs a small change in that codebase).
- [ ] **1.7 DNS cleanup.** Replace the `*` wildcard with explicit records for real hosts only: `www`, apex, `services`, `files`, `dealers`, `updates`, and `develop` if it survives behind Access.
- [ ] **1.8 CAA.** Publish records for the certificate authorities Cloudflare uses, plus an `iodef` contact (template in 4.3). Confirm the current CA list in the Cloudflare dashboard before publishing.
- [ ] **1.9 DNSSEC.** Enable in Cloudflare and add the DS record at the registrar.
- [ ] **1.10 security.txt.** Add `site/public/.well-known/security.txt` (template in 4.5) once a monitored security contact address exists.
- [ ] **1.11 Retire the old stack.** Once the new site serves `www`, shut down the Next.js 14 app on IIS. If `dealers` and `develop` move off IIS too, the origin box can stop serving web traffic entirely.
- [ ] **1.12 Run the gate.** `python3 tools/security_probe.py --json tests/security-launch.json` must exit 0 (section 5).

### Phase 2: Two to six weeks after launch

- [ ] **2.1 DMARC enforcement.** Review aggregate reports and fix any legitimate senders that fail. Then step up: `p=quarantine; pct=25`, then `p=quarantine`, then `p=reject`. Give each step at least a week of clean reports.
- [ ] **2.2 DKIM verified.** Confirm DKIM signing is on in Google Admin and in Zoho/zcsend, and that each selector publishes a key.
- [ ] **2.3 MTA-STS and TLS-RPT.** Publish in `testing` mode, then move to `enforce`.
- [ ] **2.4 CSP tightening.** Replace `'unsafe-inline'` in `script-src` with hashes or a nonce. Self-host the model-viewer Draco and KTX2 decoders so `www.gstatic.com` can be removed.
- [ ] **2.5 HSTS preload (optional).** Only after several clean weeks across every subdomain: raise to `max-age=63072000; includeSubDomains; preload` and submit at hstspreload.org. Treat it as permanent, because removal takes months.
- [ ] **2.6 Origin IP rotation.** If the IIS box keeps any public role, the current IP is burned: it sits in DNS history and scanner databases. Move to a new IP, or replace inbound exposure with a `cloudflared` tunnel so the server has no open inbound ports. Consider Authenticated Origin Pulls (mTLS between Cloudflare and origin).

### Phase 3: Ongoing

- [ ] **Monthly:** run `security_probe.py` and compare it against the last report.
- [ ] **Next.js patch cadence:** Next.js now pre-announces security releases. Any Next.js app still running (`dealers`, or `develop` if kept) gets patched within a week of each release. Update `NEXT_MIN` in the probe when a new floor ships.
- [ ] **Quarterly:** check SSL Labs, securityheaders.com, and internet.nl (DNS and email), and review Cloudflare WAF events.
- [ ] **On any new subdomain:** it must be proxied through Cloudflare, serve valid HTTPS (because of `includeSubDomains`), and pass the probe.

---

## 4. Configuration reference

### 4.1 Security headers (already in `site/public/_headers`)

```
Strict-Transport-Security: max-age=31536000; includeSubDomains
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=(), usb=(), magnetometer=(), gyroscope=(), accelerometer=()
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Resource-Policy: same-origin
Content-Security-Policy: (see _headers; scoped to GTM, GA, LinkedIn, Chatbase, leadintel, gstatic, services.10-8video.com)
```

The CSP's `form-action 'self'` is compatible with the quote and warranty forms because `QuoteForm.astro` submits with `fetch()` to `services.10-8video.com`, which `connect-src` covers.

### 4.2 IIS `web.config` (only if the site stays on IIS)

```xml
<system.webServer>
  <security>
    <requestFiltering removeServerHeader="true" />
  </security>
  <httpProtocol>
    <customHeaders>
      <remove name="X-Powered-By" />
    </customHeaders>
  </httpProtocol>
</system.webServer>
```

Also set `<httpRuntime enableVersionHeader="false" />` under `<system.web>` for ASP.NET. For Next.js on Node, set `poweredByHeader: false` in `next.config`.

### 4.3 DNS records

```
; CAA: confirm the CA list in Cloudflare before publishing
10-8video.com.  CAA 0 issue "pki.goog"
10-8video.com.  CAA 0 issue "letsencrypt.org"
10-8video.com.  CAA 0 issue "digicert.com"
10-8video.com.  CAA 0 issue "ssl.com"
10-8video.com.  CAA 0 iodef "mailto:<security contact>"

; DMARC progression
_dmarc  TXT "v=DMARC1; p=none; rua=mailto:<reporting address>"          ; Phase 0
_dmarc  TXT "v=DMARC1; p=quarantine; pct=25; rua=mailto:<reporting address>"   ; Phase 2 step 1
_dmarc  TXT "v=DMARC1; p=reject; rua=mailto:<reporting address>"         ; Phase 2 final

; MTA-STS / TLS-RPT
_mta-sts    TXT "v=STSv1; id=20261001"
_smtp._tls  TXT "v=TLSRPTv1; rua=mailto:<reporting address>"
```

The MTA-STS policy file is served at `https://mta-sts.10-8video.com/.well-known/mta-sts.txt`:

```
version: STSv1
mode: testing
mx: aspmx.l.google.com
mx: *.aspmx.l.google.com
max_age: 86400
```

### 4.4 Records to delete

`ftp`, `mail`, `webmail`, and the `*` wildcard (replaced by explicit records).

### 4.5 security.txt template

```
Contact: mailto:<security contact>
Expires: 2027-09-30T00:00:00.000Z
Preferred-Languages: en
Canonical: https://www.10-8video.com/.well-known/security.txt
```

### 4.6 Cloudflare dashboard settings

- SSL/TLS: Full (strict), Minimum TLS 1.2, TLS 1.3 on, Always Use HTTPS on, Automatic HTTPS Rewrites on.
- Security: WAF managed rules on, Bot Fight Mode on, rate limiting on `services.10-8video.com/api/*`.
- Rules: Transform Rules to remove `X-Powered-By`, `Server`, and `X-AspNet-Version`.
- Zero Trust: an Access application for `develop.10-8video.com` (and `develop.services`) with an email one-time PIN policy.
- DNS: DNSSEC enabled, and every record proxied except those that must not be (MX targets, verification TXT).

---

## 5. Acceptance gate

The launch is not done until this passes:

```bash
cd ~/projects/10-8-video-redesign/site
python3 tools/security_probe.py --json tests/security-launch.json
echo $?   # must be 0
```

Exit 0 means every FAIL-class check passes. WARN items (TLS 1.0/1.1, wildcard, stack disclosure, MTA-STS, DMARC rua, security.txt) are tracked but do not block. The goal is still zero WARN by the end of Phase 2.

If the origin IP changes, pass it explicitly: `--origin-ip <new ip>`. If the old origin is fully retired, the ORG checks should report no response.

Manual cross-checks after launch:
- securityheaders.com: grade A on `www`.
- SSL Labs: A or A+.
- internet.nl: pass on the website and email tests.
- A direct request to the origin (`curl --resolve www.10-8video.com:443:<origin ip> https://www.10-8video.com/`) fails.

Baseline for comparison: `site/tests/security-baseline-2026-09-29.json`.

| Check group | Baseline 2026-09-29 | Target at launch | Target after Phase 2 |
|---|---|---|---|
| FAIL | 12 | 0 | 0 |
| WARN | 9 | 5 or fewer | 0 |
| PASS | 7 | all remaining | all |

---

## 6. Open decisions

1. **Host for the new site.** Cloudflare Pages removes the origin server for the marketing site entirely and makes `_headers` work unchanged. This is the recommendation.
2. **Security contact address** for security.txt and CAA `iodef` (for example `security@10-8video.com` forwarding to Kip).
3. **DMARC reporting address** (a dedicated mailbox, or Cloudflare DMARC Management).
4. **Future of `develop` and `dealers`.** Keep them behind Access, move them to Pages, or retire them.
5. **Who administers the IIS box** for Phase 0. This plan assumes whoever manages that server makes the firewall and FileZilla changes.

## 7. Change log

- **2026-09-29:** Review performed, audit written, `preload` removed from `_headers`, `security_probe.py` created, baseline captured (12 FAIL, 9 WARN, 7 PASS), plan written.
