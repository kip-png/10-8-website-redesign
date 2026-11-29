#!/usr/bin/env python3
"""Offline tests for bounded security evidence collection. No estate traffic."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch
import base64

path = Path(__file__).resolve().parents[1] / 'tools/security_gap_probe.py'
spec = importlib.util.spec_from_file_location('gap', path)
gap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gap)

class ProbeTests(unittest.TestCase):
    def test_rejects_outside_domain_and_mutations(self):
        for request in ({'url': 'https://example.com/'}, {'url': 'https://10-8video.com.evil.example/'}, {'url': 'https://www.10-8video.com/', 'method': 'POST'}, {'url': 'https://www.10-8video.com/', 'resolve': '192.0.2.1'}):
            with self.assertRaises(ValueError):
                gap.request(request)

    @patch.object(gap.time, 'sleep')
    @patch.object(gap.subprocess, 'run')
    def test_network_failure_not_success(self, run, sleep):
        run.return_value = subprocess.CompletedProcess([], 35, b'', b'TLS failed')
        result = gap.request({'url': 'https://www.10-8video.com/'})
        self.assertIsNone(result['status'])
        self.assertEqual(result['curl_exit'], 35)

    @patch.object(gap.time, 'sleep')
    @patch.object(gap.subprocess, 'run')
    def test_head_does_not_fail_on_object_length(self, run, sleep):
        run.return_value = subprocess.CompletedProcess([], 0, b'HTTP/2 200\r\nContent-Length: 125639424\r\n\r\n', b'')
        gap.request({'url': 'https://files.10-8video.com/public.zip', 'method': 'HEAD'})
        command = run.call_args.args[0]
        self.assertIn('-I', command)
        self.assertNotIn('--max-filesize', command)
        self.assertNotIn('-L', command)

    @patch.object(gap.time, 'sleep')
    @patch.object(gap.subprocess, 'run')
    def test_unique_identity_and_cookie_suppression(self, run, sleep):
        run.return_value = subprocess.CompletedProcess([], 0, b'HTTP/1.1 204 No Content\r\nSet-Cookie: example=fake-test-value; Secure; HttpOnly; SameSite=Lax\r\n\r\n', b'')
        result = gap.request({'url': 'https://services.10-8video.com/', 'method': 'OPTIONS', 'resolve': '173.248.140.111', 'headers': {'Origin':'null'}})
        self.assertIn('[origin 173.248.140.111] [cors null]', result['id'])
        self.assertNotIn('fake-test-value', json.dumps(result))
        self.assertTrue(result['cookie_flags'][0]['secure'])

    def test_source_content_is_counted_not_saved(self):
        sm = {'sources': ['webpack://_N_E/./app/page.tsx?test'], 'sourcesContent': ['synthetic-test-content']}
        body = ('//# sourceMappingURL=data:application/json;charset=utf-8;base64,' + base64.b64encode(json.dumps(sm).encode()).decode()).encode()
        result = gap.summary(body, 'application/javascript', 'https://develop.10-8video.com/app.js')
        self.assertEqual(result['maps_with_source_content'], 1)
        self.assertEqual(result['application_sources_with_content'], sm['sources'])
        self.assertNotIn('synthetic-test-content', json.dumps(result))
        self.assertEqual(result['source_maps'], [])

if __name__ == '__main__':
    unittest.main(verbosity=2)
