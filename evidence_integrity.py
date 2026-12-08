"""Verify raw evidence bytes against a separately trusted SHA-256 digest."""
import hashlib
import re
from pathlib import Path

from contracts import ContractError, read_bytes
from schema_rehearsal import Parser, encode

LIMIT = 16 * 1024 * 1024


def main(argv=None):
    parser = Parser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--expect", help="trusted lowercase SHA-256 digest")
    try:
        args = parser.parse_args(argv)
        if args.expect is not None and not re.fullmatch("[0-9a-f]{64}", args.expect):
            raise ContractError("invalid_digest")
        digest = hashlib.sha256(read_bytes(args.file, LIMIT)).hexdigest()
        matched = args.expect is None or digest == args.expect
        result = {"integrity_version": 1, "sha256": digest,
                  "status": "computed" if args.expect is None else "match" if matched else "mismatch"}
        print(encode(result), end="")
        return 0 if matched else 1
    except ContractError as exc:
        print(encode({"integrity_version": 1, "status": "error", "code": exc.code}), end="")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
