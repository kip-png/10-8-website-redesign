# 10-8 website security launch gate

Updated 2026-09-29 CDT by warden. Local-only security work. No commits, branches, PRs, uploads or scheduled scans.

## Canonical records

The earlier mirrored audit is superseded by these updated-in-place vault records:

- `/Users/johnny5/Documents/Obsidian Vault/Codex/Projects/10-8 Website Redesign/10-8 Website Security Plan.md`
- `/Users/johnny5/Documents/Obsidian Vault/Codex/Projects/10-8 Website Redesign/10-8 Website — Security Audit 2026-09-29.md`
- Vault index: `/Users/johnny5/Documents/Obsidian Vault/10-8 Video/Security/INDEX.md`

## Executed results

- Legacy probe: 28 checks, 12 FAIL / 9 WARN / 7 PASS, 0 verdict changes.
- Expanded collector: 131 low-touch sequential HTTP requests.
- Expanded assessment: 4 verified finding groups, 4 passing control groups.
- Offline collector tests: 5 passed.
- No production changes, forms submitted, logins, exploits, or customer-system probes.

Newly identified, not proven new regressions:

| ID | Severity | Verified observation |
|---|---|---|
| R-01 | High | 8 public ZIP downloads return 200 over HTTP with no HTTPS redirect. A player ZIP was fetched both ways with matching SHA-256. |
| R-02 | Medium | Public staging inline source maps contain 7 application source files. |
| R-03 | High | Staging API CORS responder is directly reachable at the origin despite edge TLS failure. No POST behavior was tested. |
| R-04 | Medium | Origin accepts TLS 1.0 and 1.1, in addition to the known edge exposure. |

Origin restriction, FTP retirement, download HTTPS, staging isolation and patched supported runtimes are Phase 0 work, not marketing-relaunch cleanup.

## Evidence

`tests/security-gap-assessment-2026-09-29.json` contains computed results and baseline comparison. Inventory, followup, validation, final and protocol artifacts in `tests/security-gap-*-2026-09-29.json` retain exact requests, UTC timestamps, selected response headers, hashes and structural evidence. No raw cookies or credential values are retained.

```bash
python3 tests/test_security_gap_probe.py
python3 tools/security_gap_assess.py
```

These commands are offline. The date-pinned assessment returns exit 1 for the captured verified failures. It is not a live rescan or a launch certification. Fresh live passes require Boss to request them, use new output filenames, and follow the snapshot's commands.

**Do not certify launch from `security_probe.py` exit 0 alone.** The original script has unconditional/fail-open PASS paths and incomplete coverage. It remains unchanged for historical comparison. The plan's acceptance table requires positive transport evidence, per-hop redirects, origin restrictions, actual file URLs, source-map coverage, per-layer TLS and deployed dependency evidence.

The operator applies fixes. warden verifies and reports; it does not change the estate.
