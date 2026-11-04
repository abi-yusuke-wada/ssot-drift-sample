#!/usr/bin/env python3
"""Require a test diff beside a scoped implementation diff; this is not proof of TDD."""

import argparse
import ast
import json
from pathlib import Path
import re
import subprocess
import sys

try:
    import tomllib
except ModuleNotFoundError:
    tomllib = None

try:
    from .check_contracts import CheckFailure, require
except ImportError:
    from check_contracts import CheckFailure, require


def python_mutation_paths(source):
    if tomllib is not None:
        try:
            return tomllib.loads(source)["tool"]["mutmut"]["source_paths"]
        except (ValueError, KeyError, TypeError) as error:
            raise CheckFailure("pyproject.toml: missing or invalid tool.mutmut.source_paths") from error
    # Python 3.10 fallback for the sample's literal string-array configuration.
    # A full TOML parser is used automatically on Python 3.11 and newer.
    section = re.search(r"(?ms)^\[tool\.mutmut\][ \t]*\n(.*?)(?=^\[|\Z)", source)
    require(section, "pyproject.toml: missing [tool.mutmut]")
    matches = re.findall(r"(?ms)^source_paths\s*=\s*(\[[^\]]*\])", section.group(1))
    require(len(matches) == 1, "pyproject.toml: expected one source_paths literal array")
    literal = re.sub(r"(?m)#.*$", "", matches[0])
    try:
        return ast.literal_eval(literal)
    except (ValueError, SyntaxError) as error:
        raise CheckFailure("pyproject.toml: unsupported source_paths syntax on Python 3.10") from error


def validate_patterns(patterns, label):
    require(isinstance(patterns, list) and patterns, f"{label}: scope must be a nonempty list")
    normalized = []
    for pattern in patterns:
        require(isinstance(pattern, str) and pattern, f"{label}: scope entries must be nonempty strings")
        while pattern.startswith("./"):
            pattern = pattern[2:]
        require(not pattern.startswith(("/", "!")) and ".." not in pattern.split("/"), f"{label}: invalid relative scope {pattern!r}")
        require(re.fullmatch(r"[A-Za-z0-9_./*?-]+", pattern), f"{label}: unsupported glob {pattern!r}")
        require(all(part not in {"", "."} for part in pattern.rstrip("/").split("/")), f"{label}: invalid relative scope {pattern!r}")
        normalized.append(pattern)
    return normalized


def scopes_from_sources(python_source, web_source):
    backend = validate_patterns(python_mutation_paths(python_source), "backend mutation")
    try:
        web = validate_patterns(json.loads(web_source)["mutate"], "web mutation")
    except (ValueError, KeyError, TypeError) as error:
        raise CheckFailure("stryker.conf.json: missing or invalid mutate scope") from error
    return {"backend": backend, "web": web}


def glob_matches(path, pattern):
    if "*" not in pattern and "?" not in pattern:
        directory_or_file = pattern.rstrip("/")
        return path == directory_or_file or path.startswith(f"{directory_or_file}/")
    expression = ""
    index = 0
    while index < len(pattern):
        if pattern[index:index + 3] == "**/":
            expression += "(?:.*/)?"
            index += 3
        elif pattern[index:index + 2] == "**":
            expression += ".*"
            index += 2
        elif pattern[index] == "*":
            expression += "[^/]*"
            index += 1
        elif pattern[index] == "?":
            expression += "[^/]"
            index += 1
        else:
            expression += re.escape(pattern[index])
            index += 1
    return re.fullmatch(expression, path) is not None


def git(root, *arguments):
    completed = subprocess.run(["git", "-C", str(root), *arguments], capture_output=True)
    if completed.returncode:
        raise CheckFailure(f"git {arguments[0]} failed: {completed.stderr.decode(errors='replace').strip()}")
    return completed.stdout


def parse_changes(raw):
    fields = raw.decode("utf-8").split("\0")
    require(fields[-1] == "", "git diff: expected NUL-terminated output")
    fields.pop()
    changes = []
    while fields:
        status = fields.pop(0)
        require(re.fullmatch(r"[ACDMRTUXB]\d*", status), f"git diff: unsupported status {status!r}")
        count = 2 if status[0] in {"R", "C"} else 1
        require(len(fields) >= count, "git diff: truncated path record")
        paths, fields = fields[:count], fields[count:]
        changes.append((status, paths))
    return changes


def is_test(domain, path):
    if domain == "backend":
        return path.startswith("backend/tests/") and path.rsplit("/", 1)[-1].startswith("test_") and path.endswith(".py")
    return path.startswith("web/") and re.search(r"\.(test|spec)\.tsx?$", path) is not None


def enforce_test_diffs(changes, scopes):
    triggered = []
    for domain, patterns in scopes.items():
        implementation_changed = any(
            path.startswith(f"{domain}/") and not is_test(domain, path)
            and any(glob_matches(path[len(domain) + 1:], pattern) for pattern in patterns)
            for _, paths in changes for path in paths
        )
        if not implementation_changed:
            continue
        test_changed = any(
            status[0] != "D" and status not in {"R100", "C100"} and is_test(domain, paths[-1])
            for status, paths in changes
        )
        require(test_changed, f"{domain}: scoped implementation changed without a nondeleted test diff")
        triggered.append(domain)
    return triggered


def check_tdd(root, base):
    commit = git(root, "rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}").decode().strip()
    require(re.fullmatch(r"[0-9a-f]{40,64}", commit), "base must resolve to a commit")
    current = scopes_from_sources(
        (root / "backend/pyproject.toml").read_text(encoding="utf-8"),
        (root / "web/stryker.conf.json").read_text(encoding="utf-8"),
    )
    original = scopes_from_sources(
        git(root, "show", f"{commit}:backend/pyproject.toml").decode(),
        git(root, "show", f"{commit}:web/stryker.conf.json").decode(),
    )
    # Scope shrinkage in the same change cannot remove coverage from this check.
    scopes = {domain: sorted(set(current[domain] + original[domain])) for domain in current}
    changes = parse_changes(git(root, "diff", "--name-status", "-z", "--find-renames", commit, "--"))
    triggered = enforce_test_diffs(changes, scopes)
    suffix = ", ".join(triggered) if triggered else "no scoped implementation changes"
    return f"test accompaniment: {suffix}; this check does not prove TDD order or test quality"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, help="existing commit/ref; compare it with the tracked working tree")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        print(f"PASS {check_tdd(args.root, args.base)}")
    except (CheckFailure, OSError, UnicodeError) as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
