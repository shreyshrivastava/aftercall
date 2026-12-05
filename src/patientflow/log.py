"""Structured JSON logging with correlation IDs and PHI redaction."""

import contextvars
import json
import logging
import re
from typing import Any

correlation_id: contextvars.ContextVar[str] = contextvars.ContextVar("correlation_id", default="-")

# Telemetry carries IDs only; these patterns catch PHI that leaks in by mistake.
_PATTERNS = [
    (re.compile(r"\b\d{3}\s?\d{3}\s?\d{4}\b"), "[NHS_NO]"),
    (re.compile(r"\b\d{4}-\d{2}-\d{2}\b"), "[DATE]"),
    (re.compile(r"\+?44\s?\d[\d\s]{8,12}\d"), "[PHONE]"),
]
_PHI_KEYS = {"name", "full_name", "dob", "date_of_birth", "nhs_number", "phone", "text", "utterance"}


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: "[REDACTED]" if k in _PHI_KEYS else redact(v) for k, v in value.items()}
    if isinstance(value, str):
        for pat, rep in _PATTERNS:
            value = pat.sub(rep, value)
    return value


_logger = logging.getLogger("patientflow")


def event(name: str, **fields: Any) -> dict[str, Any]:
    record = {"event": name, "correlation_id": correlation_id.get(), **redact(fields)}
    _logger.info(json.dumps(record, default=str))
    return record
