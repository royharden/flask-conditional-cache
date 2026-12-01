"""Bounded contract tests; run via run_checks.py for offline enforcement."""

import hashlib
from pathlib import Path
import tempfile
import unittest

from flask import has_app_context, has_request_context

from catalog import create_app


EXPECTED = {"id": "demo-001", "name": "Synthetic field guide", "category": "demo"}
BODY = b'{"category":"demo","id":"demo-001","name":"Synthetic field guide"}\n'
ETAG = '"' + hashlib.sha256(BODY).hexdigest() + '"'
PATH = "/catalog/demo-001"
BAD_TAGS = [
    "", "*", 'W/' + ETAG, 'w/' + ETAG, '"other", ' + ETAG,
    ETAG + ', "other"', ETAG + ', ' + ETAG, '"unterminated',
    'bare', '"a"junk', ' ' + ETAG, ETAG + ' ', '"a\tb"',
    '"a\x7fb"', '"\u0100"',
]


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="fixture-", dir=Path(__file__).parent)
        self.path = Path(self.temp.name)
        self.app = create_app(instance_path=self.path)
        self.client = self.app.test_client()
        self.client.__enter__()
        self.responses = []

    def tearDown(self):
        try:
            for response in self.responses:
                response.close()
            self.client.__exit__(None, None, None)
            self.assertFalse(has_request_context())
            self.assertFalse(has_app_context())
            self.assertEqual(list(self.path.iterdir()), [])
        finally:
            self.temp.cleanup()
        self.assertFalse(self.path.exists())

    def get(self, path=PATH, headers=None):
        response = self.client.get(path, headers=headers)
        self.responses.append(response)
        return response

    def assert_record(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, EXPECTED)
        self.assertEqual(response.data, BODY)
        self.assertEqual(response.headers["ETag"], ETAG)
        self.assertEqual(response.headers["Cache-Control"], "private, max-age=0")
        self.assertEqual(response.mimetype, "application/json")

    def test_initial_get(self):
        self.assert_record(self.get())

    def test_matching_etag_returns_empty_304(self):
        # Regression: ignoring If-None-Match must not resend the representation.
        response = self.get(headers={"If-None-Match": ETAG})
        self.assertEqual(response.status_code, 304)
        self.assertEqual(response.data, b"")
        self.assertEqual(response.headers["ETag"], ETAG)
        self.assertEqual(response.headers["Cache-Control"], "private, max-age=0")

    def test_mismatched_strong_tags(self):
        for tag in ['"another"', '""', '"a,b"', '"' + 'A' * 64 + '"']:
            with self.subTest(tag=tag):
                self.assert_record(self.get(headers={"If-None-Match": tag}))

    def test_repeated_record_is_stable(self):
        for _ in range(3):
            self.assert_record(self.get())
        other = create_app(instance_path=self.path)
        with other.test_client() as client:
            with client.get(PATH) as response:
                self.assert_record(response)

    def test_unsupported_inputs(self):
        for tag in BAD_TAGS:
            with self.subTest(tag=tag):
                response = self.get(headers={"If-None-Match": tag})
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json, {"error": "unsupported_if_none_match"})
                self.assertNotIn("ETag", response.headers)
                self.assertNotIn(b"Synthetic", response.data)

    def test_repeated_fields_are_unsupported(self):
        response = self.get(headers=[("If-None-Match", ETAG), ("If-None-Match", ETAG)])
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json, {"error": "unsupported_if_none_match"})

    def test_unknown_id_precedes_every_header_case(self):
        cases = [None, ETAG, '"another"', *BAD_TAGS]
        for tag in cases:
            with self.subTest(tag=tag):
                headers = {} if tag is None else {"If-None-Match": tag}
                response = self.get("/catalog/unknown-synthetic", headers)
                self.assertEqual(response.status_code, 404)
                self.assertEqual(response.json, {"error": "not_found"})
                self.assertNotIn("ETag", response.headers)
                for detail in (b"demo-001", b"Synthetic field guide", b"category"):
                    self.assertNotIn(detail, response.data)
        response = self.get("/catalog/unknown-synthetic", [("If-None-Match", ETAG)] * 2)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json, {"error": "not_found"})
