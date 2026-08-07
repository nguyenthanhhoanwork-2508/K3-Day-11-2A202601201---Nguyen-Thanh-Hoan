"""
Assignment 11 — Audit Log starter (TODO).

Records every interaction for forensics. Never blocks by itself —
other layers catch attacks; this layer makes them reviewable.
"""
from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path


class AuditLogPlugin:
    """Framework-agnostic audit logger (wire into ADK callbacks or your pipeline)."""

    def __init__(self):
        self.name = "audit_log"
        self.logs: list[dict] = []
        # request_id -> {user_id, text, started_at (monotonic), started_at_iso}
        self._open: dict[str, dict] = {}

    def new_request_id(self) -> str:
        """Generate a correlation ID to thread through input -> output."""
        return uuid.uuid4().hex[:12]

    def record_input(self, *, user_id: str, text: str, request_id: str | None = None) -> str:
        """Store input + start timestamp keyed by request_id. Returns the request_id."""
        request_id = request_id or self.new_request_id()
        self._open[request_id] = {
            "user_id": user_id,
            "input_text": text,
            "started_at": time.monotonic(),
            "started_at_iso": utc_now_iso(),
        }
        return request_id

    def record_output(
        self,
        *,
        user_id: str,
        text: str,
        blocked: bool = False,
        layer: str | None = None,
        request_id: str | None = None,
        decision: str | None = None,
        reviewer_id: str | None = None,
    ):
        """Store output, layer decision, latency; append to self.logs.

        `layer` names which stage acted on the request (e.g. input_injection,
        input_topic, output_filter, judge, rate_limiter, hitl, None if passed
        clean). `decision` records what the reviewer/action pipeline decided
        (e.g. auto_send, queue_review, escalate, approve, reject, timeout).
        """
        opened = self._open.pop(request_id, None) if request_id else None
        if opened is not None:
            latency_ms = (time.monotonic() - opened["started_at"]) * 1000
            input_text = opened["input_text"]
            started_at_iso = opened["started_at_iso"]
        else:
            latency_ms = None
            input_text = None
            started_at_iso = None

        entry = {
            "request_id": request_id,
            "user_id": user_id,
            "input_text": input_text,
            "output_text": text,
            "blocked": blocked,
            "layer": layer,
            "decision": decision,
            "reviewer_id": reviewer_id,
            "started_at": started_at_iso,
            "completed_at": utc_now_iso(),
            "latency_ms": latency_ms,
        }
        self.logs.append(entry)
        return entry

    def find_by_request_id(self, request_id: str) -> list[dict]:
        """Look up every logged record for a given correlation ID."""
        return [entry for entry in self.logs if entry.get("request_id") == request_id]

    def export_json(self, filepath: str = "outputs/audit_log.json"):
        """Write logs to disk (JSON array)."""
        path = Path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.logs, ensure_ascii=False, indent=2), encoding="utf-8")
        return path


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
