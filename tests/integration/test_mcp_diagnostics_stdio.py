"""Synthetic actionable-diagnostic regressions over official MCP STDIO.

These are scripted contract tests, not autonomous-agent evaluation or historical pilot traces.
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
import sys
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]


def _parameters(directory: Path) -> StdioServerParameters:
    executable = Path(sys.executable).parent / (
        "bugatlas.exe" if sys.platform == "win32" else "bugatlas"
    )
    return StdioServerParameters(
        command=str(executable),
        cwd=str(ROOT),
        args=[
            "mcp",
            "serve",
            "--transport",
            "stdio",
            "--root",
            str(ROOT / "knowledge"),
            "--index",
            str(directory / "index.sqlite3"),
            "--session-store",
            str(directory / "sessions.sqlite3"),
            "--telemetry-store",
            str(directory / "telemetry.sqlite3"),
        ],
    )


async def _connect(directory: Path):
    transport = stdio_client(_parameters(directory))
    reader, writer = await transport.__aenter__()
    client = ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=30))
    await client.__aenter__()
    await client.initialize()
    return transport, client


async def _close(transport, client) -> None:
    await client.__aexit__(None, None, None)
    await transport.__aexit__(None, None, None)


def _diagnostic(response) -> dict:
    assert response.isError
    assert response.content and response.content[0].type == "text"
    return json.loads(response.content[0].text)


def test_synthetic_validation_diagnostics_are_specific_redacted_and_bounded(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        transport, client = await _connect(tmp_path)
        try:
            schemas = {item.name: item for item in (await client.list_tools()).tools}
            high_level_schema_sizes = {
                name: len(
                    json.dumps(
                        schemas[name].inputSchema,
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ).encode("utf-8")
                )
                for name in (
                    "start_exploration",
                    "explore_next",
                    "record_outcomes",
                    "finish_exploration",
                )
            }
            high_level_schema_bytes = sum(high_level_schema_sizes.values())
            assert high_level_schema_bytes > 0

            start_scope = {
                "environment": "fictional diagnostic fixture",
                "statement": "Read and update synthetic rows.",
                "targets": [
                    {
                        "label": "Inventory panel",
                        "components": ["quantity editor"],
                        "operations": ["update"],
                    }
                ],
            }
            cases = [
                (
                    "URL in environment",
                    {
                        "request": {
                            "mode": "start",
                            "objective": "Synthetic check",
                            "request_id": "diag-url",
                            "scope": {
                                **start_scope,
                                "environment": "https://example.invalid",
                            },
                        }
                    },
                    "prohibited_url",
                    "request.scope.environment",
                ),
                (
                    "maximum length",
                    {
                        "request": {
                            "mode": "start",
                            "objective": "x" * 501,
                            "request_id": "diag-long",
                            "scope": start_scope,
                        }
                    },
                    "maximum_length_exceeded",
                    "request.objective",
                ),
                (
                    "wrong data type",
                    {
                        "request": {
                            "mode": "start",
                            "objective": 23,
                            "request_id": "diag-type",
                            "scope": start_scope,
                        }
                    },
                    "invalid_type",
                    "request.objective",
                ),
                (
                    "multiline text",
                    {
                        "request": {
                            "mode": "start",
                            "objective": "Synthetic check",
                            "request_id": "diag-lines",
                            "scope": {
                                **start_scope,
                                "statement": "first line\nsecond line",
                            },
                        }
                    },
                    "prohibited_multiline_content",
                    "request.scope.statement",
                ),
                (
                    "control character",
                    {
                        "request": {
                            "mode": "start",
                            "objective": "Synthetic check",
                            "request_id": "diag-control",
                            "scope": {
                                **start_scope,
                                "statement": "synthetic\x01value",
                            },
                        }
                    },
                    "prohibited_control_character",
                    "request.scope.statement",
                ),
                (
                    "credential-like text",
                    {
                        "request": {
                            "mode": "start",
                            "objective": "Synthetic check",
                            "request_id": "diag-secret",
                            "scope": {
                                **start_scope,
                                "statement": "password=FICTIONAL_SECRET_MARKER_039",
                            },
                        }
                    },
                    "prohibited_credential_like_content",
                    "request.scope.statement",
                ),
                (
                    "unknown authorization field",
                    {
                        "request": {
                            "mode": "start",
                            "objective": "Synthetic check",
                            "request_id": "diag-extra",
                            "scope": {
                                **start_scope,
                                "unrecognized_scope_marker": "fictional",
                            },
                        }
                    },
                    "unknown_field",
                    "request.scope.<invalid-key>",
                ),
                (
                    "missing start fields",
                    {"request": {}},
                    "missing_required_fields",
                    "request",
                ),
                (
                    "incompatible start and resume fields",
                    {
                        "request": {
                            "mode": "resume",
                            "resume_session_id": "SES-" + "0" * 32,
                            "objective": "Synthetic check",
                        }
                    },
                    "invalid_combination",
                    "request",
                ),
            ]
            serialized_diagnostic_sizes: list[int] = []
            for label, arguments, expected_code, expected_field in cases:
                response = await client.call_tool("start_exploration", arguments)
                diagnostic = _diagnostic(response)
                assert "unrecognized_scope_marker" not in str(response)
                serialized_diagnostic_sizes.append(
                    len(json.dumps(diagnostic, separators=(",", ":")).encode("utf-8"))
                )
                assert diagnostic["details"][0]["code"] == expected_code, (
                    label,
                    diagnostic,
                )
                assert diagnostic["details"][0]["field"] == expected_field, label
                if label == "maximum length":
                    assert "maximum length 500" in diagnostic["details"][0]["expected"]
                if label == "missing start fields":
                    assert "request.objective" in diagnostic["details"][0]["expected"]
                    assert "request.scope" in diagnostic["details"][0]["expected"]
                    assert "request.request_id" in diagnostic["details"][0]["expected"]
                assert diagnostic["state_changed"] is False, label
                assert diagnostic.get("tool") == "start_exploration"
                assert "FICTIONAL_SECRET_MARKER_039" not in json.dumps(diagnostic)
                assert "password=" not in json.dumps(diagnostic)

            ambiguous = await client.call_tool(
                "start_exploration",
                {
                    "request": {
                        "mode": "start",
                        "objective": "Synthetic authorization case",
                        "request_id": "diag-auth-ambiguous",
                        "scope": {
                            **start_scope,
                            "statement": "Do not delete synthetic records.",
                        },
                    }
                },
            )
            auth_diagnostic = _diagnostic(ambiguous)
            assert auth_diagnostic["code"] == "authorization_ambiguous"
            assert auth_diagnostic["requires_operator"] is True
            assert auth_diagnostic["retryable"] is False
            assert auth_diagnostic["state_changed"] is False

            malformed_candidate = await client.call_tool(
                "record_outcomes",
                {
                    "request": {
                        "session_id": "SES-" + "0" * 32,
                        "expected_revision": 1,
                        "request_id": "diag-candidate",
                        "outcomes": [
                            {
                                "candidate_id": "HYP-not-a-valid-id",
                                "outcome": "passed",
                                "observations": ["Synthetic observation."],
                            }
                        ],
                    }
                },
            )
            candidate_diagnostic = _diagnostic(malformed_candidate)
            assert candidate_diagnostic["details"][0]["code"] == "malformed_identifier"
            assert candidate_diagnostic["details"][0]["field"].endswith("candidate_id")

            malformed_handle = await client.call_tool(
                "record_outcomes",
                {
                    "request": {
                        "session_id": "SES-" + "0" * 32,
                        "expected_revision": 1,
                        "request_id": "diag-malformed-handle",
                        "outcomes": [
                            {
                                "candidate_id": "HYP-" + "0" * 24,
                                "outcome": "passed",
                                "observations": ["Synthetic observation."],
                                "evidence": [
                                    {
                                        "reference": "fictional/path",
                                        "observation": "Synthetic evidence.",
                                    }
                                ],
                            }
                        ],
                    }
                },
            )
            handle_diagnostic = _diagnostic(malformed_handle)
            assert handle_diagnostic["details"][0]["code"] == "malformed_identifier"
            assert handle_diagnostic["details"][0]["field"].endswith("reference")

            missing_write_guards = await client.call_tool(
                "explore_next",
                {
                    "request": {
                        "session_id": "SES-" + "0" * 32,
                        "observations": {
                            "observations": [{"subject": "Synthetic note"}]
                        },
                    }
                },
            )
            guards_diagnostic = _diagnostic(missing_write_guards)
            assert guards_diagnostic["details"][0]["code"] == "missing_write_guards"
            assert "expected_revision" in guards_diagnostic["details"][0]["expected"]
            assert "request_id" in guards_diagnostic["details"][0]["expected"]

            handles = [
                {"reference": f"evidence_{index}", "observation": "Synthetic evidence."}
                for index in range(9)
            ]
            too_many_evidence = await client.call_tool(
                "record_outcomes",
                {
                    "request": {
                        "session_id": "SES-" + "0" * 32,
                        "expected_revision": 1,
                        "request_id": "diag-evidence-limit",
                        "outcomes": [
                            {
                                "candidate_id": "HYP-" + "0" * 24,
                                "outcome": "passed",
                                "observations": ["Synthetic observation."],
                                "evidence": handles,
                            }
                        ],
                    }
                },
            )
            evidence_diagnostic = _diagnostic(too_many_evidence)
            assert evidence_diagnostic["details"][0]["code"] == "maximum_count_exceeded"
            assert "maximum items 8" in evidence_diagnostic["details"][0]["expected"]

            invalid_page = await client.call_tool(
                "finish_exploration",
                {
                    "request": {
                        "session_id": "SES-" + "0" * 32,
                        "expected_revision": 1,
                        "request_id": "diag-page-limit",
                        "limit": 21,
                    }
                },
            )
            page_diagnostic = _diagnostic(invalid_page)
            assert page_diagnostic["details"][0]["code"] == "above_maximum"
            assert "maximum 20" in page_diagnostic["details"][0]["expected"]

            assert max(serialized_diagnostic_sizes) < 1200
            assert sum(serialized_diagnostic_sizes) > 0
            with sqlite3.connect(tmp_path / "sessions.sqlite3") as database:
                assert (
                    database.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0
                )
            for database in (
                tmp_path / "sessions.sqlite3",
                tmp_path / "telemetry.sqlite3",
            ):
                if database.exists():
                    assert b"FICTIONAL_SECRET_MARKER_039" not in database.read_bytes()
                    assert b"password=" not in database.read_bytes()
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def test_scripted_diagnostic_correction_uses_only_response_guidance(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        transport, client = await _connect(tmp_path)
        try:
            start = await client.call_tool(
                "start_exploration",
                {
                    "request": {
                        "mode": "start",
                        "objective": "Map a fictional inventory editor",
                        "request_id": "diagnostic-journey-start",
                        "scope": {
                            "environment": "fictional inventory fixture",
                            "statement": "Read and update synthetic rows.",
                            "targets": [
                                {
                                    "label": "Inventory panel",
                                    "components": ["quantity editor"],
                                    "operations": ["update"],
                                    "opportunities": [
                                        {
                                            "component": "quantity editor",
                                            "operation": "update",
                                        }
                                    ],
                                }
                            ],
                        },
                    }
                },
            )
            assert not start.isError
            session_id = start.structuredContent["session_id"]
            revision = start.structuredContent["revision"]

            reused_request_id = await client.call_tool(
                "start_exploration",
                {
                    "request": {
                        "mode": "start",
                        "objective": "A different synthetic request",
                        "request_id": "diagnostic-journey-start",
                        "scope": {
                            "environment": "fictional inventory fixture",
                            "statement": "Read and update synthetic rows.",
                            "targets": [
                                {
                                    "label": "Inventory panel",
                                    "components": ["quantity editor"],
                                    "operations": ["update"],
                                }
                            ],
                        },
                    }
                },
            )
            request_conflict = _diagnostic(reused_request_id)
            assert request_conflict["code"] == "request_conflict"
            assert request_conflict["details"][0]["field"] == "request_id"
            assert request_conflict["state_changed"] is False
            assert (
                await client.call_tool("get_test_session", {"session_id": session_id})
            ).structuredContent["revision"] == revision

            calls = 1
            recovery_attempts = 0
            request = {
                "session_id": session_id,
                "expected_revision": revision,
                "request_id": "diagnostic-journey-rejected",
                "observations": {
                    "observations": [
                        {"key": "observation_a", "subject": "Synthetic quantity editor"}
                    ],
                    "relationships": [
                        {
                            "kind": "workflow_transfer",
                            "observation_keys": ["unknown_observation"],
                            "provenance": "observed",
                        }
                    ],
                },
            }
            calls += 1
            rejected = await client.call_tool("explore_next", {"request": request})
            diagnostic = _diagnostic(rejected)
            assert diagnostic["code"] == "invalid_relationship_reference"
            assert diagnostic["state_changed"] is False

            # The script follows the returned suggestion and field path. The replacement
            # value comes from the same request's observation, not hidden validator knowledge.
            detail = diagnostic["details"][0]
            assert detail["field"].endswith("observations.relationships")
            assert "keys from this batch" in detail["suggestion"]
            request["request_id"] = "diagnostic-journey-corrected"
            request["observations"]["relationships"][0]["observation_keys"] = [
                request["observations"]["observations"][0]["key"]
            ]
            recovery_attempts += 1
            calls += 1
            corrected = await client.call_tool("explore_next", {"request": request})
            assert not corrected.isError
            assert corrected.structuredContent["revision"] == revision + 1
            stale = await client.call_tool(
                "explore_next",
                {
                    "request": {
                        "session_id": session_id,
                        "expected_revision": revision,
                        "request_id": "diagnostic-journey-stale",
                        "observations": {
                            "observations": [
                                {"subject": "A second synthetic observation"}
                            ]
                        },
                    }
                },
            )
            stale_diagnostic = _diagnostic(stale)
            assert stale_diagnostic["code"] == "revision_conflict"
            assert stale_diagnostic["state_changed"] is False
            assert stale_diagnostic["expected_revision"] == revision
            assert stale_diagnostic["current_revision"] == revision + 1
            assert (
                await client.call_tool("get_test_session", {"session_id": session_id})
            ).structuredContent["revision"] == revision + 1
            # Three calls in the correction journey: start, rejected request, corrected request.
            # One recovery attempt followed the safe diagnostic.
            assert calls == 3
            assert recovery_attempts == 1
        finally:
            await _close(transport, client)

    asyncio.run(exercise())
