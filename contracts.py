"""SchemaRehearsal v1 local contract and bounded JSON Schema subset."""
import json
import math
import os
import stat
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSION = 1
MAX_INPUT = 2 * 1024 * 1024
MAX_LIVE_INPUT = 8192


class ContractError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError("duplicate_key")
        result[key] = value
    return result


def reject_constant(_):
    raise ContractError("invalid_json")


def read_bytes(path, limit=MAX_INPUT):
    """Read only regular files; refuse final-component symlinks where supported."""
    try:
        flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
        with os.fdopen(os.open(path, flags), "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ContractError("input_io")
            raw = stream.read(limit + 1)
    except OSError as exc:
        raise ContractError("input_io") from exc
    if len(raw) > limit:
        raise ContractError("input_too_large")
    return raw


def bounded_tree(document):
    """Limit depth and total nodes, including direct in-process inputs."""
    stack = [(document, 0)]
    count = 0
    while stack:
        value, depth = stack.pop()
        count += 1
        if depth > 64 or count > 100000:
            raise ContractError("input_too_large")
        if type(value) is dict:
            if len(value) > 100000 - count:
                raise ContractError("input_too_large")
            if any(type(key) is not str for key in value):
                raise ContractError("invalid_request")
            stack.extend((item, depth + 1) for item in value.values())
        elif type(value) is list:
            if len(value) > 100000 - count:
                raise ContractError("input_too_large")
            stack.extend((item, depth + 1) for item in value)
        elif type(value) is float and not math.isfinite(value):
            raise ContractError("invalid_json")
        elif type(value) not in (str, int, float, bool, type(None)):
            raise ContractError("invalid_request")
    return document


def read_document(path, limit=MAX_INPUT):
    raw = read_bytes(path, limit)
    try:
        document = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                              parse_constant=reject_constant)
        return bounded_tree(document)
    except ContractError:
        raise
    except (ValueError, RecursionError) as exc:
        raise ContractError("invalid_json") from exc


def schema(name):
    if name not in ("request", "report"):
        raise ValueError("unknown schema")
    return json.loads((ROOT / "schemas" / (name + "-v1.json")).read_text(encoding="utf-8"))


def matches(value, spec):
    """Validate only the keywords used by the bundled, trusted schemas.

    This is not a general-purpose JSON Schema implementation. Unknown
    validation keywords fail closed rather than being silently ignored.
    """
    known = {"$schema", "$id", "title", "description", "type", "const", "enum",
             "oneOf", "properties", "required", "additionalProperties",
             "items", "minItems", "maxItems", "uniqueItems", "minLength",
             "maxLength", "pattern", "minimum", "maximum", "propertyNames"}
    if set(spec) - known:
        raise RuntimeError("unsupported bundled schema keyword")
    if "oneOf" in spec and sum(matches(value, branch) for branch in spec["oneOf"]) != 1:
        return False
    if "const" in spec and (type(value) is not type(spec["const"]) or value != spec["const"]):
        return False
    if "enum" in spec and not any(type(value) is type(x) and value == x for x in spec["enum"]):
        return False
    kind = spec.get("type")
    checks = {"object": type(value) is dict, "array": type(value) is list,
              "string": type(value) is str, "integer": type(value) is int,
              "number": type(value) is int or (type(value) is float and math.isfinite(value)),
              "boolean": type(value) is bool, "null": value is None}
    if kind is not None and not checks[kind]:
        return False
    if type(value) is dict:
        props = spec.get("properties", {})
        if any(key not in value for key in spec.get("required", [])):
            return False
        for key, item in value.items():
            if type(key) is not str or ("propertyNames" in spec and not matches(key, spec["propertyNames"])):
                return False
            child = props.get(key, spec.get("additionalProperties", True))
            if child is False or (type(child) is dict and not matches(item, child)):
                return False
    elif type(value) is list:
        if not spec.get("minItems", 0) <= len(value) <= spec.get("maxItems", len(value)):
            return False
        if spec.get("uniqueItems") and len({json.dumps(item, sort_keys=True) for item in value}) != len(value):
            return False
        if "items" in spec and not all(matches(item, spec["items"]) for item in value):
            return False
    elif type(value) is str:
        if not spec.get("minLength", 0) <= len(value) <= spec.get("maxLength", len(value)):
            return False
        if "pattern" in spec and not re.search(spec["pattern"], value):
            return False
        try:
            value.encode("utf-8")
        except UnicodeError:
            return False
    elif type(value) in (int, float):
        if not spec.get("minimum", value) <= value <= spec.get("maximum", value):
            return False
    return True


def validate_request(document):
    bounded_tree(document)
    if type(document) is not dict:
        raise ContractError("invalid_request")
    if type(document.get("schema_version")) is not int or document["schema_version"] != VERSION:
        raise ContractError("unsupported_version")
    try:
        valid = matches(document, schema("request"))
    except (ValueError, TypeError, RecursionError):
        valid = False
    if not valid:
        raise ContractError("invalid_request")
    limit = MAX_LIVE_INPUT if document["mode"] == "rehearse" else MAX_INPUT
    if len(json.dumps(document, ensure_ascii=False).encode("utf-8")) > limit:
        raise ContractError("input_too_large")
    return document


def upgrade_legacy(document, mode):
    if mode not in ("check", "rehearse"):
        raise ContractError("invalid_request")
    return validate_request({"schema_version": VERSION, "mode": mode, "input": document})


def validate_report(report):
    if not matches(report, schema("report")):
        raise RuntimeError("invalid internal report")
    return report
