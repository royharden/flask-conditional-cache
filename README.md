# Flask conditional cache

A Flask 3.1.2 study of conditional GETs using a single synthetic catalog record.
The checks exercise the app through Flask's in-process test client.

## Response contract

| Request | Response |
| --- | --- |
| Known record, no `If-None-Match` or a different valid strong tag | `200` with the catalog record |
| Known record, matching strong tag | `304` with an empty body |
| Known record, unsupported tag syntax | `400` with `{"error":"unsupported_if_none_match"}` |
| Unknown record, with any tag | `404` with `{"error":"not_found"}` |

`GET /catalog/demo-001` returns `{"category":"demo","id":"demo-001","name":"Synthetic field guide"}` as compact UTF-8 JSON with a trailing newline. The strong ETag is the quoted lowercase SHA-256 of those exact bytes. The `200` and `304` responses carry the same ETag and `Cache-Control: private, max-age=0`. Error responses omit the ETag.

The study accepts one quoted strong tag, including an empty quoted tag or a comma inside the quotes. It treats weak tags, wildcards, multiple tags, and malformed fields as unsupported. The restricted contract covers this read-only fixture and leaves general HTTP conditional negotiation outside its scope.

## Run the checks

Use Python 3.11. In PowerShell, run these commands from the repository root.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip --isolated install --disable-pip-version-check --index-url https://pypi.org/simple -r requirements-lock.txt
.\.venv\Scripts\python.exe -B run_checks.py
```

On macOS or Linux, use `./.venv/bin/python` for the last two commands. Dependency setup uses PyPI. The checks themselves run in process with socket and listener guards. The runner executes seven contract tests, then temporarily bypasses the matching-tag branch and requires the empty-304 test to catch the regression.

## Upstream and attribution

Flask is a BSD-3-Clause dependency maintained by Pallets. This companion uses Flask's public application and testing APIs. Its repository contains original companion files and dependency pins. Package installation obtains Flask separately. [Flask 3.1.2 on PyPI](https://pypi.org/project/Flask/3.1.2/) · [Pallets release commit](https://github.com/pallets/flask/commit/2c1b30d0503cfb064f1cb252e6614a06915a362a) · [Flask license and copyright notice](https://github.com/pallets/flask/blob/2c1b30d0503cfb064f1cb252e6614a06915a362a/LICENSE.txt)

The Flask license applies to Flask. This repository adds no separate license grant for the companion files.
