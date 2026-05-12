"""Smoke-test resume upload against the running API (default: Nitin's sample PDF).

Usage:
  python scripts/test_resume_upload.py
  python scripts/test_resume_upload.py "C:\\path\\to\\resume.pdf" http://127.0.0.1:8000 YOUR_JWT

If JWT is omitted, registers a throwaway user via /auth/register (requires API reachable).
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path


def _post_json(url: str, payload: dict) -> tuple[int, dict | str]:
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            body = resp.read().decode("utf-8")
            return resp.status, json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            parsed = raw
        return e.code, parsed


def _upload_resume(base: str, token: str, pdf_path: Path) -> tuple[int, dict | str]:
    import mimetypes

    boundary = "----ApplyFirstBoundary"
    mime = mimetypes.guess_type(pdf_path.name)[0] or "application/pdf"
    body_parts = [
        f"--{boundary}\r\n",
        'Content-Disposition: form-data; name="file"; ',
        f'filename="{pdf_path.name}"\r\n',
        f"Content-Type: {mime}\r\n\r\n",
    ]
    payload_head = "".join(body_parts).encode("utf-8") + pdf_path.read_bytes()
    payload_tail = f"\r\n--{boundary}--\r\n".encode("utf-8")
    data = payload_head + payload_tail

    req = urllib.request.Request(
        f"{base.rstrip('/')}/api/v1/profile/resume",
        data=data,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            body = resp.read().decode("utf-8")
            return resp.status, json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            parsed = raw
        return e.code, parsed


def main() -> int:
    pdf = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"C:\Users\muppa\Downloads\Nitin_resume.pdf")
    base = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:8000"
    token = sys.argv[3] if len(sys.argv) > 3 else None

    if not pdf.exists():
        print(f"PDF not found: {pdf}", file=sys.stderr)
        return 2

    if not token:
        code, body = _post_json(
            f"{base.rstrip('/')}/api/v1/auth/register",
            {"email": "resume-upload-test@example.com", "password": "TestUpload12345"},
        )
        if code not in (200, 409):
            print("register failed", code, body, file=sys.stderr)
            return 3
        if code == 409:
            code2, body2 = _post_json(
                f"{base.rstrip('/')}/api/v1/auth/login",
                {"email": "resume-upload-test@example.com", "password": "TestUpload12345"},
            )
            if code2 != 200:
                print("login failed", code2, body2, file=sys.stderr)
                return 4
            token = body2["access_token"]
        else:
            token = body["access_token"]

    status, result = _upload_resume(base, token, pdf)
    out_path = Path(__file__).resolve().parents[1] / "upload_test_result.json"
    out_path.write_text(json.dumps({"status": status, "body": result}, indent=2), encoding="utf-8")
    print("HTTP", status)
    print("Wrote", out_path)
    return 0 if status == 200 else 1


if __name__ == "__main__":
    raise SystemExit(main())
