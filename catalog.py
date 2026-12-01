"""Synthetic read-only catalog; use only through a local Flask test client."""

import hashlib
import json
import re

from flask import Flask, request


STRONG_TAG = re.compile(r'"[\x21\x23-\x7e\x80-\xff]*"')


def create_app(*, instance_path):
    app = Flask(__name__, instance_path=str(instance_path), static_folder=None)
    app.config.update(TESTING=True, DEBUG=False, PROPAGATE_EXCEPTIONS=True)
    record = {"id": "demo-001", "name": "Synthetic field guide", "category": "demo"}
    body = (json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n").encode()
    digest = hashlib.sha256(body).hexdigest()
    quoted_etag = f'"{digest}"'

    def error(code, message):
        return app.json.response({"error": message}), code

    @app.get("/catalog/<record_id>")
    def catalog(record_id):
        if record_id != record["id"]:
            return error(404, "not_found")
        supplied = request.headers.get("If-None-Match")
        if supplied is not None and STRONG_TAG.fullmatch(supplied) is None:
            return error(400, "unsupported_if_none_match")
        if supplied == quoted_etag:
            response = app.response_class(status=304)
        else:
            response = app.response_class(body, mimetype="application/json")
        response.set_etag(digest, weak=False)
        response.headers["Cache-Control"] = "private, max-age=0"
        return response

    return app
