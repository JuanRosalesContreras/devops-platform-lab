"""Transform Kubernetes evidence into allowlisted signals."""

import re
from collections import Counter


ALLOWED_PHASES = {
    "Pending",
    "Running",
    "Succeeded",
    "Failed",
    "Unknown"
}

ALLOWED_REASONS = {
    "CrashLoopBackOff",
    "ImagePullBackOff",
    "ErrImagePull",
    "CreateContainerConfigError",
    "ContainerCreating",
    "OOMKilled",
    "Error",
    "Completed"
}

ALLOWED_EVENT_REASONS = {
    "Scheduled",
    "Pulling",
    "Pulled",
    "Created",
    "Started",
    "BackOff",
    "Failed",
    "FailedScheduling",
    "FailedMount",
    "FailedCreate",
    "Unhealthy",
    "Killing",
    "Evicted"
}

MAX_LOG_BYTES = 16384
MAX_EVENTS = 200
MAX_PODS = 20


def safe_count(value):

    if type(value) is not int or value < 0:
        return 0

    return value


def sanitize_logs(raw_logs):

    if not isinstance(raw_logs, str):
        raise ValueError("Invalid logs")

    encoded = raw_logs.encode("utf-8")

    truncated = len(encoded) > MAX_LOG_BYTES

    text = encoded[-MAX_LOG_BYTES:].decode(
        "utf-8",
        errors="ignore"
    )

    lines = text.splitlines()
    signals = Counter()

    for line in lines:

        normalized = line.lower()

        if (
            "required environment variable" in normalized
            and "app_config" in normalized
            and "missing" in normalized
        ):
            signals["MISSING_APP_CONFIG"] += 1

        if "application startup complete" in normalized:
            signals["APPLICATION_STARTED"] += 1

        if "traceback (most recent call last)" in normalized:
            signals["PYTHON_EXCEPTION"] += 1

        if (
            "connection refused" in normalized
            or "connection reset" in normalized
        ):
            signals["CONNECTION_ERROR"] += 1

        if (
            "timed out" in normalized
            or "timeout" in normalized
        ):
            signals["TIMEOUT_PATTERN"] += 1

        if re.search(
            r"\b(error|critical|fatal)\b",
            normalized
        ):
            signals["ERROR_PATTERN"] += 1

        status = re.search(
            r'HTTP/[0-9.]+"\s+([1-5]\d{2})\b',
            line
        )

        if status:

            code = int(status.group(1))

            if 200 <= code <= 299:
                signals["HTTP_2XX"] += 1

            elif 400 <= code <= 499:
                signals["HTTP_4XX"] += 1

            elif 500 <= code <= 599:
                signals["HTTP_5XX"] += 1

    return {
        "lines_analyzed": len(lines),
        "truncated": truncated,
        "signals": dict(sorted(signals.items()))
    }


def sanitize_events(items):

    if not isinstance(items, list):
        raise ValueError("Invalid events")

    if len(items) > MAX_EVENTS:
        raise ValueError("Too many events")

    reasons = Counter()
    types = Counter()

    for event in items:

        if not isinstance(event, dict):
            raise ValueError("Invalid event record")

        reason = event.get("reason")

        if (
            not isinstance(reason, str)
            or reason not in ALLOWED_EVENT_REASONS
        ):
            reason = "Other"

        event_type = event.get("type")

        if event_type not in ("Normal", "Warning"):
            event_type = "Other"

        reasons[reason] += 1
        types[event_type] += 1

    return {
        "event_records": len(items),
        "event_types": dict(sorted(types.items())),
        "event_reasons": dict(sorted(reasons.items()))
    }


def sanitize_reason(reason):

    if (
        isinstance(reason, str)
        and reason in ALLOWED_REASONS
    ):
        return reason

    return "Other"


def sanitize_pod(pod, index):

    if not isinstance(pod, dict):
        raise ValueError("Invalid pod")

    if (
        type(index) is not int
        or not 1 <= index <= MAX_PODS
    ):
        raise ValueError("Invalid pod index")

    status = pod.get("status", {})

    phase = status.get("phase", "Unknown")

    if phase not in ALLOWED_PHASES:
        phase = "Unknown"

    ready = any(
        item.get("type") == "Ready"
        and item.get("status") == "True"
        for item in status.get("conditions", [])
    )

    containers = status.get(
        "containerStatuses", []
    )

    reasons = set()
    exit_codes = set()
    restart_count = 0

    for container in containers:

        restart_count += safe_count(
            container.get("restartCount")
        )

        for source in ["state", "lastState"]:

            state = container.get(source, {})

            for state_type in [
                "waiting", "terminated"
            ]:

                details = state.get(
                    state_type, {}
                )

                if details.get("reason"):

                    reasons.add(
                        sanitize_reason(
                            details["reason"]
                        )
                    )

                exit_code = details.get("exitCode")

                if (
                    type(exit_code) is int
                    and 0 <= exit_code <= 255
                ):
                    exit_codes.add(exit_code)

    return {
        "pod_alias": f"pod-{index}",
        "phase": phase,
        "ready": ready,
        "containers_ready": bool(containers)
        and all(
            item.get("ready") is True
            for item in containers
        ),
        "restart_count": restart_count,
        "terminating": bool(
            pod.get("metadata", {}).get(
                "deletionTimestamp"
            )
        ),
        "reasons": sorted(reasons),
        "exit_codes": sorted(exit_codes)
    }
