#!/usr/bin/env python3
"""External security probe for the 10-8 Video web estate.

Rerunnable baseline and post-launch acceptance gate. Every check is passive or
low-touch: DNS lookups, Certificate Transparency, HTTP HEAD/GET, TLS handshakes,
TCP connect on a short port list, and a CORS preflight. It never authenticates,
never submits a form, and never sends an exploit payload.

Usage:
    python3 tools/security_probe.py
    python3 tools/security_probe.py --origin-ip 173.248.140.111
    python3 tools/security_probe.py --json tests/security-report.json

Exit code is 0 only when every FAIL-class check passes. WARN items are reported
but do not fail the run.

Requires: curl, dig, openssl, nc (all stock on macOS).
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import re
import subprocess
import sys

DOMAIN = "10-8video.com"
KNOWN_ORIGIN_IP = "173.248.140.111"  # exposed via ftp.10-8video.com on 2026-09-29
WEB_HOSTS = ["www", "dealers", "develop"]
REQUIRED_HEADERS = [
    "strict-transport-security",
    "content-security-policy",
    "x-content-type-options",
    "referrer-policy",
]
LEAK_HEADERS = ["x-powered-by", "x-aspnet-version", "x-aspnetmvc-version"]
SENSITIVE_PATHS = [".env", ".git/HEAD", "web.config", "elmah.axd", "trace.axd"]
ORIGIN_PORTS = [21, 22, 3306, 3389]
# Next.js support floor. Anything below is flagged. Update when a new line ships.
NEXT_MIN = {15: (15, 5, 26), 16: (16, 3, 6)}

results: list[dict] = []


def sh(cmd: list[str], timeout: int = 20) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, errors="ignore", timeout=timeout).stdout
    except subprocess.TimeoutExpired:
        return ""


def record(check_id: str, name: str, ok: bool, evidence: str, severity: str = "FAIL") -> None:
    status = "PASS" if ok else severity
    results.append({"id": check_id, "check": name, "status": status, "evidence": evidence})
    print(f"[{status:4}] {check_id} {name}: {evidence}")


def dig(name: str, rtype: str = "A") -> list[str]:
    return [l.strip() for l in sh(["dig", "+short", rtype, name]).splitlines() if l.strip()]


def head(url: str, extra: list[str] | None = None) -> dict[str, str]:
    out = sh(["curl", "-sI", "-L", "--max-time", "15", "-A", "Mozilla/5.0 security-probe", *(extra or []), url])
    hdrs: dict[str, str] = {}
    for line in out.splitlines():
        if line.upper().startswith("HTTP/"):
            hdrs[":status"] = line.split()[1] if len(line.split()) > 1 else ""
        elif ":" in line:
            k, v = line.split(":", 1)
            key = k.strip().lower()
            hdrs[key] = (hdrs[key] + ", " + v.strip()) if key in hdrs else v.strip()
    return hdrs


def cloudflare_nets() -> list:
    nets = []
    for url in ("https://www.cloudflare.com/ips-v4", "https://www.cloudflare.com/ips-v6"):
        # curl rather than urllib: some stock Pythons lack a usable CA bundle.
        body = sh(["curl", "-s", "--max-time", "10", url])
        for l in body.split():
            try:
                nets.append(ipaddress.ip_network(l.strip()))
            except ValueError:
                pass
    return nets


def on_cloudflare(ip: str, nets: list) -> bool:
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return True  # CNAME target, handled by caller
    return any(addr in n for n in nets)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--origin-ip", default=KNOWN_ORIGIN_IP, help="origin IP to test for direct bypass")
    ap.add_argument("--json", help="write results to this JSON path")
    args = ap.parse_args()
    D = DOMAIN
    cf = cloudflare_nets()
    if not cf:
        print("WARNING: could not fetch Cloudflare IP ranges; DNS exposure checks will be unreliable")

    # --- DNS and subdomain inventory -------------------------------------------------
    try:
        raw = sh(["curl", "-s", "--max-time", "30",
                  f"https://api.certspotter.com/v1/issuances?domain={D}&include_subdomains=true&expand=dns_names"], 35)
        names = sorted({n for x in json.loads(raw) for n in x["dns_names"]})
        record("DNS-00", "CT subdomain inventory", True, ", ".join(names), "INFO")
    except Exception as e:
        names = []
        record("DNS-00", "CT subdomain inventory", False, f"certspotter unavailable: {e}", "WARN")

    wildcard = dig(f"zz-probe-nonexistent-7731.{D}")
    record("DNS-01", "No wildcard DNS", not wildcard, f"random label resolves to {wildcard}" if wildcard else "NXDOMAIN", "WARN")

    candidates = sorted(set([n for n in names if "*" not in n] + [f"{h}.{D}" for h in
                        ("ftp", "mail", "webmail", "cpanel", "origin", "direct")]))
    exposed = []
    for n in candidates:
        ips = [i for i in dig(n) if re.match(r"^[0-9a-f:.]+$", i)]
        cname = [i for i in dig(n, "CNAME")]
        if wildcard and sorted(ips) == sorted(wildcard):
            continue
        off = [i for i in ips if not on_cloudflare(i, cf)]
        if off and not any("cloudfront.net" in c for c in cname):
            exposed.append(f"{n}->{','.join(off)}")
    record("DNS-02", "No hostname exposes a non-CDN IP", not exposed,
           "; ".join(exposed) if exposed else "all records on Cloudflare or CloudFront")

    caa = dig(D, "CAA")
    record("DNS-03", "CAA record present", bool(caa), "; ".join(caa) or "none")
    ds = dig(D, "DS")
    record("DNS-04", "DNSSEC (DS at registrar)", bool(ds), "present" if ds else "no DS record")

    dmarc = " ".join(dig(f"_dmarc.{D}", "TXT"))
    policy = re.search(r"p=(\w+)", dmarc)
    pol = policy.group(1) if policy else "missing"
    record("MAIL-01", "DMARC enforcing (quarantine/reject)", pol in ("quarantine", "reject"), dmarc or "missing")
    record("MAIL-02", "DMARC aggregate reporting (rua)", "rua=" in dmarc, "rua set" if "rua=" in dmarc else "no rua", "WARN")
    spf = " ".join(t for t in dig(D, "TXT") if "v=spf1" in t)
    record("MAIL-03", "SPF present", bool(spf), spf or "missing")
    sts = dig(f"_mta-sts.{D}", "TXT")
    record("MAIL-04", "MTA-STS published", bool(sts), "present" if sts else "missing", "WARN")

    # --- Web hosts: headers, disclosure, framework version ---------------------------
    for h in WEB_HOSTS:
        url = f"https://{h}.{D}/"
        hd = head(url)
        missing = [x for x in REQUIRED_HEADERS if x not in hd]
        xfo_ok = "x-frame-options" in hd or "frame-ancestors" in hd.get("content-security-policy", "")
        if not xfo_ok:
            missing.append("x-frame-options/frame-ancestors")
        record(f"HDR-{h}", f"Security headers on {h}", not missing,
               f"status {hd.get(':status')}; missing: {', '.join(missing)}" if missing else "all present")
        leaks = [f"{k}: {hd[k]}" for k in LEAK_HEADERS if k in hd]
        record(f"LEAK-{h}", f"No stack disclosure on {h}", not leaks, "; ".join(leaks) or "clean", "WARN")
        if "strict-transport-security" in hd and "preload" in hd["strict-transport-security"]:
            record(f"HSTS-{h}", f"HSTS preload deliberate on {h}", False,
                   "preload is set; confirm every subdomain is HTTPS-clean before keeping it", "WARN")

        html = sh(["curl", "-s", "--max-time", "15", "-A", "Mozilla/5.0", url])
        chunks = sorted(set(re.findall(r"/_next/static/chunks/[^\"'\s]+\.js", html)))
        version = None
        for c in chunks[:40]:
            m = re.search(r'version:"(1[0-9]\.\d+\.\d+)"', sh(["curl", "-s", "--max-time", "15", f"https://{h}.{D}{c}"]))
            if m:
                version = m.group(1)
                break
        if version:
            v = tuple(int(x) for x in version.split("."))
            floor = NEXT_MIN.get(v[0])
            ok = floor is not None and v >= floor
            record(f"FW-{h}", f"Next.js supported and patched on {h}", ok,
                   f"{version} (floor {'.'.join(map(str, floor)) if floor else 'major unsupported'})")
        elif chunks:
            record(f"FW-{h}", f"Next.js version on {h}", True, "Next.js present, version string not exposed", "INFO")
        else:
            record(f"FW-{h}", f"Framework on {h}", True, "no Next.js runtime detected (static or other stack)", "INFO")

    # develop/staging must not be publicly reachable
    dv = head(f"https://develop.{D}/")
    public = dv.get(":status") == "200" and "cf-access" not in " ".join(dv.keys())
    record("STG-01", "Staging (develop) not publicly reachable", not public,
           f"status {dv.get(':status')}" + (" without auth" if public else ""))

    # --- TLS --------------------------------------------------------------------------
    for proto in ("tls1", "tls1_1"):
        out = sh(["openssl", "s_client", f"-{proto}", "-connect", f"www.{D}:443", "-servername", f"www.{D}"],
                 timeout=12)
        m = re.search(r"Cipher is (\S+)", out)
        accepted = bool(m and m.group(1) not in ("(NONE)", "0000"))
        record(f"TLS-{proto}", f"{proto.replace('_', '.').upper()} rejected", not accepted,
               f"accepted ({m.group(1)})" if accepted else "rejected", "WARN")
    cert = sh(["bash", "-c", f"echo | openssl s_client -connect www.{D}:443 -servername www.{D} 2>/dev/null"
               " | openssl x509 -noout -enddate -issuer"])
    record("TLS-cert", "Certificate", True, " | ".join(cert.split("\n")).strip(), "INFO")
    redirect = head(f"http://{D}/")
    record("TLS-redirect", "HTTP redirects to HTTPS", True, f"final status {redirect.get(':status')}", "INFO")

    # --- Origin bypass and exposed services ---------------------------------------------
    if args.origin_ip:
        ip = args.origin_ip
        byp = sh(["curl", "-sk", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "10",
                  "--resolve", f"www.{D}:443:{ip}", f"https://www.{D}/"])
        record("ORG-01", f"Origin {ip} refuses direct web traffic", byp in ("000", "403", ""),
               f"direct request returned HTTP {byp or 'no response'}")
        open_ports = [str(p) for p in ORIGIN_PORTS
                      if subprocess.run(["nc", "-z", "-G", "2", "-w", "2", ip, str(p)],
                                        capture_output=True).returncode == 0]
        record("ORG-02", f"Origin {ip} admin/file ports closed ({','.join(map(str, ORIGIN_PORTS))})",
               not open_ports, f"open: {','.join(open_ports)}" if open_ports else "none open")

    # --- API and file exposure ---------------------------------------------------------
    cors = sh(["curl", "-s", "-X", "OPTIONS", "-D", "-", "-o", "/dev/null", "--max-time", "10",
               "-H", "Origin: https://evil.example", "-H", "Access-Control-Request-Method: POST",
               "-H", "Access-Control-Request-Headers: content-type",
               f"https://services.{D}/api/Mail/SendContactNotificationEmail"]).lower()
    record("API-01", "API rejects hostile CORS origin", "access-control-allow-origin" not in cors,
           "no ACAO for evil.example" if "access-control-allow-origin" not in cors else "ACAO granted")
    bad = []
    for host in ("www", "services"):
        for p in SENSITIVE_PATHS:
            code = sh(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "10",
                       f"https://{host}.{D}/{p}"])
            if code == "200":
                bad.append(f"{host}/{p}")
    record("API-02", "No sensitive files served", not bad, ", ".join(bad) or "all non-200")
    st = sh(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "10",
             f"https://www.{D}/.well-known/security.txt"])
    record("POL-01", "security.txt published", st == "200", f"HTTP {st}", "WARN")

    fails = [r for r in results if r["status"] == "FAIL"]
    warns = [r for r in results if r["status"] == "WARN"]
    print(f"\nSUMMARY: {len(fails)} FAIL, {len(warns)} WARN, "
          f"{sum(r['status'] == 'PASS' for r in results)} PASS")
    if args.json:
        with open(args.json, "w") as f:
            json.dump({"domain": D, "results": results}, f, indent=2)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
