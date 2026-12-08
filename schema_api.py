"""Public in-process API for the v1 SchemaRehearsal contract."""
import subprocess

from contracts import ContractError, VERSION, validate_report, validate_request
from engine import evaluate
from rehearse import rehearse


def error_report(code, mode=None):
    return validate_report({"schema_version": VERSION, "mode": mode, "status": "error",
                            "findings": [], "evidence": None, "error": {"code": code}})


def run_request(document):
    """Return a validated report; invalid requests never start Docker."""
    try:
        request = validate_request(document)
    except ContractError as exc:
        return error_report(exc.code)
    mode, data = request["mode"], request["input"]
    try:
        if mode == "check":
            findings = evaluate(data, None)
            evidence = {key: data[key] for key in ("lock_ms", "lock_budget_ms")}
        else:
            live = rehearse(data["scenario"], data["query_budget_ms"], data["rows"],
                            data["workers"], data["hold_ms"], data["lock_budget_ms"])
            findings = live["findings"]
            evidence = {key: value for key, value in live.items()
                        if key not in ("status", "findings")}
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired):
        return error_report("execution_failed", mode)
    try:
        return validate_report({"schema_version": VERSION, "mode": mode,
                                "status": "findings" if findings else "ok",
                                "findings": findings, "evidence": evidence, "error": None})
    except RuntimeError:
        return error_report("internal_error", mode)


def exit_code(report):
    return {"ok": 0, "findings": 1, "error": 2}[report["status"]]
