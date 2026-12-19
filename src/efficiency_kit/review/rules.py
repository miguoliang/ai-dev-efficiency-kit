"""Deterministic static review rules (no LLM)."""

from __future__ import annotations

import re

from efficiency_kit.config import Settings
from efficiency_kit.models import Finding, Severity
from efficiency_kit.review.diff import ParsedDiff

SECRET_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "static.aws_access_key",
        re.compile(r"AKIA[0-9A-Z]{16}"),
        "Hardcoded AWS access key id.",
    ),
    (
        "static.openai_key",
        re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
        "Hardcoded OpenAI-style secret key.",
    ),
    (
        "static.private_key",
        re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----"),
        "Private key material committed in the diff.",
    ),
    (
        "static.generic_password",
        re.compile(r"(?i)(password|passwd|secret|api[_-]?key)\s*[:=]\s*['\"][^'\"]{8,}['\"]"),
        "Hardcoded password or API key assignment.",
    ),
]

EVAL_RE = re.compile(r"\b(eval|exec)\s*\(")
SQL_FSTRING_RE = re.compile(r"""(?i)execute\s*\(\s*f['\"]""")
SQL_PERCENT_RE = re.compile(r"""(?i)execute\s*\(\s*['\"][^'\"]*(?:%s|%d)""")
SQL_CONCAT_RE = re.compile(r"""(?i)execute\s*\(\s*['\"][^'\"]*['\"]\s*\+""")
SQL_QUERY_FSTRING_RE = re.compile(r"""(?i)f['\"]\s*(?:select|insert|update|delete|with)\b""")


def apply_static_rules(parsed: ParsedDiff, settings: Settings) -> list[Finding]:
    findings: list[Finding] = []
    findings.extend(_secret_and_unsafe(parsed))
    findings.extend(_size_rules(parsed, settings))
    findings.extend(_missing_tests(parsed))
    return findings


def _secret_and_unsafe(parsed: ParsedDiff) -> list[Finding]:
    findings: list[Finding] = []
    for file_diff in parsed.files:
        for line in file_diff.lines:
            if line.kind != "add":
                continue
            text = line.text
            for rule_id, pattern, message in SECRET_PATTERNS:
                if pattern.search(text):
                    findings.append(
                        Finding(
                            rule_id=rule_id,
                            severity=Severity.BLOCKER,
                            message=message,
                            file=file_diff.path,
                            line=line.new_line,
                            source="static",
                            evidence=text.strip()[:200],
                        )
                    )
            if EVAL_RE.search(text):
                findings.append(
                    Finding(
                        rule_id="static.eval",
                        severity=Severity.BLOCKER,
                        message="Use of eval()/exec() is forbidden in production code.",
                        file=file_diff.path,
                        line=line.new_line,
                        source="static",
                        evidence=text.strip()[:200],
                    )
                )
            if (
                SQL_FSTRING_RE.search(text)
                or SQL_PERCENT_RE.search(text)
                or SQL_CONCAT_RE.search(text)
                or SQL_QUERY_FSTRING_RE.search(text)
            ):
                findings.append(
                    Finding(
                        rule_id="static.sql_inject",
                        severity=Severity.WARNING,
                        message="Unsafe SQL string construction; use bound parameters.",
                        file=file_diff.path,
                        line=line.new_line,
                        source="static",
                        evidence=text.strip()[:200],
                    )
                )
    return findings


def _size_rules(parsed: ParsedDiff, settings: Settings) -> list[Finding]:
    findings: list[Finding] = []
    if parsed.files_changed > settings.max_pr_files:
        findings.append(
            Finding(
                rule_id="static.oversized_files",
                severity=Severity.WARNING,
                message=(
                    f"PR touches {parsed.files_changed} files "
                    f"(limit {settings.max_pr_files}). Split the change."
                ),
                source="static",
            )
        )
    changed_lines = parsed.lines_added + parsed.lines_removed
    if changed_lines > settings.max_pr_lines:
        findings.append(
            Finding(
                rule_id="static.oversized_lines",
                severity=Severity.WARNING,
                message=(
                    f"PR changes {changed_lines} lines "
                    f"(limit {settings.max_pr_lines}). Split the change."
                ),
                source="static",
            )
        )
    return findings


def _missing_tests(parsed: ParsedDiff) -> list[Finding]:
    if parsed.production_code_touched() and not parsed.tests_touched():
        return [
            Finding(
                rule_id="static.missing_tests",
                severity=Severity.WARNING,
                message="Production code changed without a corresponding test file update.",
                source="static",
            )
        ]
    return []
