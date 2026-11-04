#!/usr/bin/env python3
"""Compare the declared sources of truth with their checked-in consumers."""

import argparse
import ast
import json
from pathlib import Path
import re
import sys


class CheckFailure(ValueError):
    """A repository contract is inconsistent or cannot be inspected."""


def require(condition, message):
    if not condition:
        raise CheckFailure(message)


def parse_python(path):
    try:
        return ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    except (OSError, SyntaxError) as error:
        raise CheckFailure(f"cannot parse {path.name}: {error}") from error


def string_assignments(statements, context):
    values = []
    for statement in statements:
        targets = []
        value = None
        if isinstance(statement, ast.Assign):
            targets, value = statement.targets, statement.value
        elif isinstance(statement, ast.AnnAssign):
            targets, value = [statement.target], statement.value
        for target in targets:
            if not isinstance(target, ast.Name) or not target.id.isupper():
                continue
            require(isinstance(value, ast.Constant) and isinstance(value.value, str),
                    f"{context}: {target.id} must be a literal string")
            require(re.fullmatch(r"[A-Z][A-Z0-9_]*", value.value),
                    f"{context}: invalid key {value.value!r}")
            values.append(value.value)
    require(values, f"{context}: no keys declared")
    require(len(values) == len(set(values)), f"{context}: duplicate values")
    return set(values)


def compare_sets(expected, actual, label):
    missing, extra = sorted(expected - actual), sorted(actual - expected)
    require(not missing and not extra, f"{label}: missing={missing}, extra={extra}")


def dotenv_keys(path):
    keys = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.match(r"^([A-Z][A-Z0-9_]*)=", line)
        require(match, f".env.example:{line_number}: expected KEY=value")
        keys.append(match.group(1))
    require(len(keys) == len(set(keys)), ".env.example: duplicate keys")
    return set(keys)


def literal_environment_reads(tree):
    """Resolve import aliases and straightforward assignment aliases with AST."""
    aliases = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for item in node.names:
                if item.name == "os":
                    aliases[item.asname or item.name] = "os"
        elif isinstance(node, ast.ImportFrom) and node.module == "os":
            for item in node.names:
                if item.name in {"getenv", "environ"}:
                    aliases[item.asname or item.name] = f"os.{item.name}"

    def qualified(node):
        if isinstance(node, ast.Name):
            return aliases.get(node.id, node.id)
        if isinstance(node, ast.Attribute):
            owner = qualified(node.value)
            return f"{owner}.{node.attr}" if owner else None
        return None

    assignments = [node for node in ast.walk(tree) if isinstance(node, ast.Assign)]
    for _ in range(len(assignments) + 1):
        changed = False
        for node in assignments:
            source = qualified(node.value)
            if source and source.startswith("os."):
                for target in node.targets:
                    if isinstance(target, ast.Name) and aliases.get(target.id) != source:
                        aliases[target.id] = source
                        changed = True
        if not changed:
            break

    violations = []
    for node in ast.walk(tree):
        key = None
        if isinstance(node, ast.Call) and qualified(node.func) in {"os.getenv", "os.environ.get"}:
            if node.args:
                key = node.args[0]
            else:
                key = next((item.value for item in node.keywords if item.arg == "key"), None)
        elif isinstance(node, ast.Subscript) and qualified(node.value) == "os.environ":
            key = node.slice
        if isinstance(key, ast.Constant) and isinstance(key.value, str):
            violations.append((node.lineno, key.value))
    return violations


def check_environment(root):
    tree = parse_python(root / "backend/app/core/env_keys.py")
    expected = string_assignments(tree.body, "env_keys.py")
    compare_sets(expected, dotenv_keys(root / ".env.example"), ".env.example")
    infra = json.loads((root / "infra/env.auto.tfvars.json").read_text(encoding="utf-8"))
    require(isinstance(infra, dict) and isinstance(infra.get("application_env"), dict),
            "infra/env.auto.tfvars.json: application_env must be an object")
    compare_sets(expected, set(infra["application_env"]), "infrastructure environment")
    for path in sorted((root / "backend/app").rglob("*.py")):
        for line_number, key in literal_environment_reads(parse_python(path)):
            raise CheckFailure(f"{path.relative_to(root)}:{line_number}: literal environment key {key!r}")
    return f"environment keys: {len(expected)} keys agree across 3 files"


def check_error_codes(root):
    tree = parse_python(root / "backend/app/core/errors.py")
    classes = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "ErrorCode"]
    require(len(classes) == 1, "errors.py: exactly one ErrorCode class is required")
    expected = string_assignments(classes[0].body, "ErrorCode")
    source = (root / "web/src/api/errorCodes.ts").read_text(encoding="utf-8")
    # Error-code literals cannot contain slashes. Ignore comment examples so a
    # commented-out declaration cannot satisfy the executable declaration gate.
    source = re.sub(r"/\*.*?\*/|//[^\n]*", "", source, flags=re.S)
    matches = re.findall(r"\bexport\s+const\s+ERROR_CODES\s*=\s*(\[[^\]]*\])\s+as\s+const\b", source)
    require(len(matches) == 1, "errorCodes.ts: expected one exported ERROR_CODES literal array with as const")
    literal = re.sub(r"//[^\n]*", "", matches[0])
    try:
        values = ast.literal_eval(literal)
    except (SyntaxError, ValueError) as error:
        raise CheckFailure("errorCodes.ts: ERROR_CODES must contain only literal strings") from error
    require(isinstance(values, list) and all(isinstance(value, str) for value in values),
            "errorCodes.ts: ERROR_CODES must be a string array")
    require(len(values) == len(set(values)), "errorCodes.ts: duplicate codes")
    compare_sets(expected, set(values), "error codes")
    return f"error codes: {len(expected)} codes agree"


def check_adr(root):
    directory = root / "docs/adr"
    entries = {}
    for line in (directory / "README.md").read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if cells[0] == "ID" or re.fullmatch(r"[- :]+", cells[0]):
            continue
        require(len(cells) == 4 and re.fullmatch(r"\d{4}", cells[0]), "ADR index: expected ID, Title, Status, File")
        number, title, status, link = cells
        require(number not in entries, f"ADR index: duplicate ID {number}")
        match = re.fullmatch(r"\[[^\]]+\]\((\d{4}-[a-z0-9-]+\.md)\)", link)
        require(match, f"ADR {number}: expected a relative Markdown file link")
        entries[number] = (title, status, match.group(1))
    files = {}
    for path in sorted(directory.glob("[0-9][0-9][0-9][0-9]-*.md")):
        number = path.name[:4]
        require(number not in files, f"ADR files: duplicate ID {number}")
        source = path.read_text(encoding="utf-8")
        headings = re.findall(r"^# (\d{4}): (.+)$", source, re.M)
        statuses = re.findall(r"^Status: (\w+)$", source, re.M)
        require(len(headings) == 1 and len(statuses) == 1, f"{path.name}: expected one numbered H1 and Status")
        require(headings[0][0] == number, f"{path.name}: heading ID disagrees with filename")
        require(statuses[0] in {"Proposed", "Accepted", "Deprecated", "Superseded"}, f"{path.name}: unsupported status")
        files[number] = (headings[0][1], statuses[0], path.name)
    compare_sets(set(files), set(entries), "ADR index IDs")
    for number, record in files.items():
        require(entries[number] == record, f"ADR {number}: title, status, or filename differs from index")
    require(files, "ADR index: at least one decision is required")
    return f"ADR index: {len(files)} decisions agree"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--only", choices=["env", "errors", "adr"])
    args = parser.parse_args()
    checks = {"env": check_environment, "errors": check_error_codes, "adr": check_adr}
    try:
        for name, check in checks.items():
            if args.only is None or args.only == name:
                print(f"PASS {check(args.root)}")
    except (CheckFailure, OSError, json.JSONDecodeError) as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
