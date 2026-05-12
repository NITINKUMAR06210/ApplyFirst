"""IMAP inbox sync (blocking stdlib; call via asyncio.to_thread from async workers)."""

from __future__ import annotations

import email
import imaplib
from datetime import datetime, timezone
from email.header import decode_header
from email.utils import parsedate_to_datetime
from typing import Any


def _decode_mime(s: str | None) -> str:
    if not s:
        return ""
    parts = decode_header(s)
    out: list[str] = []
    for frag, enc in parts:
        if isinstance(frag, bytes):
            out.append(frag.decode(enc or "utf-8", errors="replace"))
        else:
            out.append(str(frag))
    return "".join(out).strip()


def fetch_imap_messages(
    *,
    host: str,
    port: int,
    use_ssl: bool,
    username: str,
    password: str,
    last_uid: int | None,
    max_messages: int = 40,
) -> tuple[list[dict[str, Any]], int | None]:
    """Fetch new messages after last_uid using IMAP UIDs."""
    if use_ssl:
        M = imaplib.IMAP4_SSL(host, port)
    else:
        M = imaplib.IMAP4(host, port)
    try:
        M.login(username, password)
        M.select("INBOX")
        typ, data = M.uid("search", None, "ALL")
        if typ != "OK" or not data or not data[0]:
            return [], last_uid
        uids = data[0].split()
        start = (last_uid or 0) + 1
        out: list[dict[str, Any]] = []
        new_cursor = last_uid
        for raw_uid in uids[-max_messages:]:
            try:
                uid_int = int(raw_uid.decode("ascii", errors="ignore"))
            except Exception:
                continue
            if uid_int < start:
                continue
            typ, msg_data = M.uid("fetch", raw_uid, "(RFC822)")
            if typ != "OK" or not msg_data or not msg_data[0]:
                continue
            raw = msg_data[0][1]
            msg = email.message_from_bytes(raw)
            subj = _decode_mime(msg.get("Subject"))
            from_ = _decode_mime(msg.get("From"))
            date_hdr = msg.get("Date")
            try:
                dt = parsedate_to_datetime(date_hdr) if date_hdr else datetime.now(timezone.utc)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
            except Exception:
                dt = datetime.now(timezone.utc)
            body_snippet = ""
            if msg.is_multipart():
                for part in msg.walk():
                    ctype = part.get_content_type()
                    if ctype == "text/plain":
                        try:
                            payload = part.get_payload(decode=True)
                            if payload:
                                body_snippet = payload.decode("utf-8", errors="replace")[:800]
                                break
                        except Exception:
                            continue
            else:
                try:
                    payload = msg.get_payload(decode=True)
                    if payload:
                        body_snippet = payload.decode("utf-8", errors="replace")[:800]
                except Exception:
                    body_snippet = ""
            headers = {k: (msg.get(k) or "")[:500] for k in ("From", "To", "Subject", "Date")}
            out.append(
                {
                    "external_uid": str(uid_int),
                    "subject": subj[:998] if subj else "",
                    "from_address": from_[:500] if from_ else "",
                    "snippet": body_snippet,
                    "received_at": dt,
                    "raw_headers": headers,
                }
            )
            new_cursor = max(new_cursor or 0, uid_int)
        return out, new_cursor if out else last_uid
    finally:
        try:
            M.logout()
        except Exception:
            pass
