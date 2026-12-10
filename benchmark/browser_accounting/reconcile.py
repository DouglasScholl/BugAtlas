"""Validate and reconcile append-only browser MCP accounting JSONL."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

TERMINAL = {
    "success",
    "tool_error",
    "json_rpc_error",
    "rejected",
    "cancelled",
    "observed_timeout",
    "transport_failure",
    "client_disconnected",
    "downstream_terminated",
}


def reconcile(path: Path) -> dict[str, Any]:
    issues: list[str] = []
    if path.with_name(path.name + ".invalid").exists():
        issues.append("accounting_persistence_failure")
    try:
        raw_lines = path.read_bytes().splitlines()
    except OSError:
        raw_lines = []
        issues.append("accounting_log_unavailable")
    records: list[dict[str, Any]] = []
    for index, line in enumerate(raw_lines, start=1):
        try:
            value = json.loads(line)
            if not isinstance(value, dict):
                raise TypeError
            records.append(value)
        except (json.JSONDecodeError, TypeError, UnicodeDecodeError):
            issues.append(f"malformed_record_line_{index}")
    valid_event_types = {"session", "invocation", "forwarding", "completion"}
    for record in records:
        event_type = record.get("event_type")
        if event_type not in valid_event_types:
            issues.append("unknown_event_type")
        elif event_type != "session" and not isinstance(record.get("event_id"), str):
            issues.append("accounting_event_identity_missing")
    if not any(
        record.get("event_type") == "session" and record.get("schema_version") == "1"
        for record in records
    ):
        issues.append("accounting_session_header_missing")
    starts: dict[str, dict[str, Any]] = {}
    duplicate_ids = 0
    for record in records:
        if record.get("event_type") != "invocation":
            continue
        identity = record.get("event_id")
        if not isinstance(identity, str):
            issues.append("invocation_without_event_identity")
            continue
        if identity in starts:
            duplicate_ids += 1
        else:
            starts[identity] = record
    if duplicate_ids:
        issues.append("duplicate_event_identities")
    completions: dict[str, dict[str, Any]] = {}
    forwarded: set[str] = set()
    for record in records:
        identity = record.get("event_id")
        if not isinstance(identity, str):
            continue
        if record.get("event_type") == "completion":
            if identity in completions:
                issues.append("duplicate_completion_records")
            completions[identity] = record
        if (
            record.get("event_type") == "forwarding"
            and record.get("forwarding_status") == "forwarded"
        ):
            forwarded.add(identity)
    unlinked = [event_id for event_id in completions if event_id not in starts]
    if unlinked:
        issues.append("completion_without_invocation")
    status_counts: Counter[str] = Counter()
    for identity in starts:
        completion = completions.get(identity)
        status = completion.get("completion_status") if completion else "unresolved"
        status_counts[str(status)] += 1
        if completion and status not in TERMINAL:
            issues.append("unknown_completion_status")
    unresolved = status_counts["unresolved"]
    complete = not issues and unresolved == 0
    return {
        "schema_version": "1",
        "measurement_status": "valid" if complete else "incomplete_or_invalid",
        "measurement_complete": complete,
        "total_observed_physical_calls": len(starts) + duplicate_ids,
        "forwarded_calls": len(forwarded & starts.keys()),
        "completed_calls": sum(
            count for status, count in status_counts.items() if status in TERMINAL
        ),
        "successful_results": status_counts["success"],
        "rejected_or_failed_results": sum(
            status_counts[s]
            for s in (
                "rejected",
                "tool_error",
                "json_rpc_error",
                "transport_failure",
                "downstream_terminated",
            )
        ),
        "cancellations": status_counts["cancelled"],
        "observed_timeouts": status_counts["observed_timeout"],
        "client_disconnections": status_counts["client_disconnected"],
        "downstream_terminations": status_counts["downstream_terminated"],
        "transport_failures": status_counts["transport_failure"],
        "unresolved_completions": unresolved,
        "duplicate_event_identities": duplicate_ids,
        "accounting_persistence_failures": int(
            "accounting_persistence_failure" in issues
        ),
        "issues": sorted(set(issues)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    report = reconcile(args.log)
    json.dump(report, sys.stdout, ensure_ascii=True, indent=2)
    sys.stdout.write("\n")
    return 0 if report["measurement_status"] == "valid" else 2


if __name__ == "__main__":
    raise SystemExit(main())
