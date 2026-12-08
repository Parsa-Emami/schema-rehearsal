"""Unified, versioned local CLI; legacy entry points remain available."""
import argparse
import json
import os
import tempfile
from pathlib import Path

from contracts import ContractError, VERSION, read_document, schema, upgrade_legacy, validate_request
from schema_api import error_report, exit_code, run_request


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ContractError("invalid_arguments")


def encode(document):
    return json.dumps(document, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


def export_new(path, payload):
    """Publish a complete file atomically, refusing existing destinations."""
    target = Path(path)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent,
                                         prefix=".sr-", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def parser():
    root = Parser(description=__doc__)
    root.add_argument("--version", action="version", version="contract v" + str(VERSION))
    commands = root.add_subparsers(dest="command", required=True)
    for name in ("run", "validate", "upgrade"):
        cmd = commands.add_parser(name)
        cmd.add_argument("file", type=Path)
        if name == "upgrade":
            cmd.add_argument("--mode", required=True, choices=("check", "rehearse"))
        if name in ("run", "upgrade"):
            cmd.add_argument("--output", type=Path)
    commands.add_parser("schema").add_argument("kind", choices=("request", "report"))
    return root


def main(argv=None):
    try:
        args = parser().parse_args(argv)
        if args.command == "schema":
            print(encode(schema(args.kind)), end="")
            return 0
        document = read_document(args.file)
        if args.command == "validate":
            validate_request(document)
            print(encode({"schema_version": VERSION, "status": "valid"}), end="")
            return 0
        if args.command == "upgrade":
            document = upgrade_legacy(document, args.mode)
            code = 0
        else:
            document = run_request(document)
            code = exit_code(document)
        payload = encode(document)
        if args.output is not None:
            try:
                export_new(args.output, payload)
            except OSError:
                raise ContractError("export_failed") from None
        print(payload, end="")
        return code
    except ContractError as exc:
        print(encode(error_report(exc.code)), end="")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
