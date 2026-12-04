"""Optional local model ranking of evidence already verified by MintLatch.

The model selects IDs only. It never supplies a verdict, numbers, or evidence.
No network request is made unless MINTLATCH_MODEL is explicitly set.
"""
from __future__ import annotations

import json
import os
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

MAX_EVIDENCE = 3
MAX_RESPONSE_BYTES = 65536


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _local_endpoint(base_url: str) -> str:
    parts = urlsplit(base_url)
    if parts.scheme != "http" or parts.username or parts.password or parts.query or parts.fragment:
        raise ValueError("Model endpoint must be HTTP on loopback")
    if parts.hostname not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("Model endpoint must be on loopback")
    try:
        port = parts.port
    except ValueError as exc:
        raise ValueError("Invalid model endpoint") from exc
    if port is None or not (1 <= port <= 65535) or parts.path not in ("", "/", "/v1"):
        raise ValueError("Invalid model endpoint")
    host = "[::1]" if parts.hostname == "::1" else "127.0.0.1"
    return "http://" + host + ":" + str(port) + "/v1/chat/completions"


def _verified_entries(case: dict) -> list[dict[str, str]]:
    entries: list[dict[str, str]] = []
    seen: set[str] = set()
    for key in ("facts", "sources"):
        records = case.get(key, [])
        if isinstance(records, dict):
            records = list(records.values())
        if not isinstance(records, list):
            continue
        for record in records:
            if not isinstance(record, dict):
                continue
            evidence_id = record.get("id")
            if not isinstance(evidence_id, str) or not evidence_id or evidence_id in seen:
                continue
            seen.add(evidence_id)
            label = next(
                (record[k] for k in ("label", "title", "description", "type")
                 if isinstance(record.get(k), str) and record[k]),
                evidence_id,
            )
            entries.append({"id": evidence_id, "label": label[:240]})
    return entries


def rank_evidence(case: dict, *, model: str | None = None, base_url: str | None = None,
                  timeout: float = 8.0) -> dict:
    """Return up to three verified evidence IDs, in reviewer display order.

    Failed, malformed, or out-of-set model output falls back to original order.
    This function does not alter the verified case.
    """
    if not isinstance(case, dict):
        raise TypeError("case must be a verified case dictionary")
    entries = _verified_entries(case)
    allowed = [entry["id"] for entry in entries]
    fallback = {"evidenceIds": allowed[:MAX_EVIDENCE], "modelUsed": False}
    selected_model = model if model is not None else os.environ.get("MINTLATCH_MODEL", "")
    if not selected_model or not allowed:
        return fallback
    if not isinstance(selected_model, str) or len(selected_model) > 120:
        return fallback
    endpoint_setting = base_url if base_url is not None else os.environ.get(
        "MINTLATCH_MODEL_URL", "http://127.0.0.1:11434"
    )
    try:
        endpoint = _local_endpoint(endpoint_setting)
        payload = {
            "model": selected_model,
            "temperature": 0,
            "stream": False,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": (
                    "You rank already verified evidence for a code reviewer. "
                    "Return only a JSON object with evidenceIds, an array of at most "
                    "three IDs from the provided list. Never invent or edit an ID."
                )},
                {"role": "user", "content": json.dumps({
                    "claim": case.get("claim", {}),
                    "verdict": case.get("verdict"),
                    "evidence": entries,
                }, ensure_ascii=False)},
            ],
        }
        request = Request(
            endpoint,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        # Ignore proxy environment variables even for localhost.
        with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            return fallback
        message = json.loads(raw)["choices"][0]["message"]["content"]
        proposed = json.loads(message) if isinstance(message, str) else message
        ids = proposed.get("evidenceIds") if isinstance(proposed, dict) else None
        if (not isinstance(ids, list) or not 1 <= len(ids) <= MAX_EVIDENCE or
                any(not isinstance(item, str) or item not in allowed for item in ids) or
                len(set(ids)) != len(ids)):
            return fallback
        return {"evidenceIds": ids, "modelUsed": True}
    except (OSError, TimeoutError, ValueError, TypeError, KeyError, IndexError, AttributeError):
        return fallback
