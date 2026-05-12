from __future__ import annotations

import json
import pathlib
import urllib.error
import urllib.request
import uuid

BASE = "http://127.0.0.1:8000"


def req(method: str, path: str, payload=None, token: str | None = None):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    r = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(r, timeout=90) as resp:
            body = resp.read().decode()
            return resp.status, (json.loads(body) if body else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"detail": raw}


def upload(pdf: pathlib.Path, token: str):
    boundary = "----qa"
    data = (
        (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{pdf.name}"\r\n'
            "Content-Type: application/pdf\r\n\r\n"
        ).encode()
        + pdf.read_bytes()
        + f"\r\n--{boundary}--\r\n".encode()
    )
    r = urllib.request.Request(
        BASE + "/api/v1/profile/resume",
        data=data,
        headers={"Authorization": f"Bearer {token}", "Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(r, timeout=180) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"detail": raw}


def main() -> int:
    print("--- E2E QA API smoke ---")
    email = f"qa-{uuid.uuid4().hex[:8]}@example.com"
    password = "QaPass12345"
    code, reg = req("POST", "/api/v1/auth/register", {"email": email, "password": password})
    print("register", code)
    if code != 200:
        return 1
    token = reg["access_token"]
    pdf = pathlib.Path(r"C:\Users\muppa\Downloads\Nitin_resume.pdf")

    code, up = upload(pdf, token)
    print("upload", code, up.get("parsing_status"))
    if code != 200:
        return 2

    code, _ = req(
        "PUT",
        "/api/v1/profile",
        {"structured": {"summary": "QA summary", "skills": ["python", "react"], "experience": [], "education": [], "projects": []}},
        token,
    )
    print("save_profile", code)
    if code != 200:
        return 3

    code, j1 = req(
        "POST",
        "/api/v1/jobs",
        {
            "title": "Full Stack Engineer",
            "company": "Acme",
            "source": "manual",
            "url": None,
            "description": "Need React TypeScript SQL REST 2 years experience",
            "pipeline_status": "discovered",
            "notes": "first",
        },
        token,
    )
    print("create_job1", code)
    if code != 200:
        return 4
    code, j2 = req(
        "POST",
        "/api/v1/jobs",
        {
            "title": "Backend Engineer",
            "company": "Globex",
            "source": "manual",
            "url": None,
            "description": "Need Python FastAPI PostgreSQL Docker and APIs, 3 years experience",
            "pipeline_status": "discovered",
            "notes": "second",
        },
        token,
    )
    print("create_job2", code)
    if code != 200:
        return 5

    code, patch = req("PATCH", f"/api/v1/jobs/{j1['id']}", {"pipeline_status": "matched", "notes": "good"}, token)
    print("update_pipeline", code, patch.get("pipeline_status"))
    if code != 200:
        return 6

    code, s1 = req("POST", f"/api/v1/matching/jobs/{j1['id']}/score", {}, token)
    print("score_saved_job", code, s1.get("overall_score"))
    if code != 200:
        return 7

    code, cmp_res = req("POST", "/api/v1/matching/compare-multiple", {"job_ids": [j1["id"], j2["id"]], "use_llm": False}, token)
    print("compare_multiple", code, "count", len(cmp_res) if isinstance(cmp_res, list) else "n/a")
    if code != 200:
        return 8

    code, rec = req("GET", "/api/v1/matching/records", None, token)
    print("match_records", code, "count", len(rec) if isinstance(rec, list) else "n/a")
    if code != 200:
        return 9

    print("QA_RESULT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
