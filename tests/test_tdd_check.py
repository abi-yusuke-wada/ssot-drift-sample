import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from scripts.check_contracts import CheckFailure
from scripts.check_tdd import check_tdd, enforce_test_diffs, glob_matches, parse_changes, scopes_from_sources


class TddScopesTest(unittest.TestCase):
    def test_recursive_glob_matches_zero_or_more_directories(self):
        self.assertTrue(glob_matches("src/domain/tasks.ts", "src/domain/**/*.ts"))
        self.assertTrue(glob_matches("src/domain/nested/tasks.ts", "src/domain/**/*.ts"))
        self.assertFalse(glob_matches("src/other/tasks.ts", "src/domain/**/*.ts"))
        self.assertTrue(glob_matches("app/services/tasks.py", "app/services/"))
        self.assertTrue(glob_matches("app/services/tasks.py", "app/services"))
        self.assertFalse(glob_matches("app/services_other/tasks.py", "app/services/"))

    def test_leading_dot_slash_is_normalized(self):
        scopes = scopes_from_sources('[tool.mutmut]\nsource_paths = ["./app/services"]\n', '{"mutate":["./src/domain/**/*.ts"]}')
        self.assertEqual(scopes, {"backend": ["app/services"], "web": ["src/domain/**/*.ts"]})
        with self.assertRaisesRegex(CheckFailure, "backend: scoped implementation"):
            enforce_test_diffs([("M", ["backend/app/services/tasks.py"])], scopes)

    def test_rename_and_delete_records_keep_old_paths(self):
        records = parse_changes(b"R100\0backend/app/services/tasks.py\0backend/app/other.py\0D\0web/src/domain/tasks.ts\0")
        self.assertEqual(records[0][1], ["backend/app/services/tasks.py", "backend/app/other.py"])
        self.assertEqual(records[1][0], "D")

    def test_empty_and_unsupported_scopes_fail(self):
        for backend_paths, web_paths in [([], ["src/domain/**/*.ts"]), (["../outside"], ["src/domain/**/*.ts"]),
                                         (["app/services/"], []), (["app/services/"], ["!src/domain/tasks.ts"]),
                                         (["."], ["src/domain/**/*.ts"]), (["app//services"], ["src/domain/**/*.ts"])]:
            with self.subTest(backend=backend_paths, web=web_paths):
                python = "[tool.mutmut]\nsource_paths = " + repr(backend_paths) + "\n"
                with self.assertRaises(CheckFailure):
                    scopes_from_sources(python, json.dumps({"mutate": web_paths}))

    def test_deleted_or_only_renamed_test_does_not_satisfy_gate(self):
        for status, paths in [("D", ["backend/tests/test_tasks.py"]),
                              ("R100", ["backend/tests/test_old.py", "backend/tests/test_tasks.py"])]:
            with self.subTest(status=status):
                with self.assertRaises(CheckFailure):
                    enforce_test_diffs([("M", ["backend/app/services/tasks.py"]), (status, paths)], {"backend": ["app/services/"]})


class TddGitIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.environment = {**os.environ, "GIT_AUTHOR_NAME": "Sample Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
                            "GIT_COMMITTER_NAME": "Sample Test", "GIT_COMMITTER_EMAIL": "test@example.invalid"}
        self.write("backend/pyproject.toml", '[tool.mutmut]\nsource_paths = ["app/services/"]\n')
        self.write("web/stryker.conf.json", json.dumps({"mutate": ["src/domain/**/*.ts"]}))
        self.write("backend/app/services/tasks.py", "def value():\n    return 1\n")
        self.write("backend/tests/test_tasks.py", "def test_value():\n    assert 1 == 1\n")
        self.write("web/src/domain/tasks.ts", "export const value = () => 1;\n")
        self.write("web/src/domain/tasks.test.ts", "test('value', () => expect(value()).toBe(1));\n")
        self.git("init", "-q", "-b", "main")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "baseline")
        self.base = self.git("rev-parse", "HEAD").strip()

    def write(self, path, content):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    def git(self, *arguments):
        return subprocess.run(["git", "-C", str(self.root), *arguments], check=True, capture_output=True,
                              encoding="utf-8", env=self.environment).stdout

    def test_no_changes_pass(self):
        self.assertIn("no scoped", check_tdd(self.root, self.base))

    def test_backend_implementation_without_test_fails(self):
        self.write("backend/app/services/tasks.py", "def value():\n    return 2\n")
        with self.assertRaisesRegex(CheckFailure, "backend: scoped implementation"):
            check_tdd(self.root, self.base)

    def test_corresponding_backend_test_passes(self):
        self.write("backend/app/services/tasks.py", "def value():\n    return 2\n")
        self.write("backend/tests/test_tasks.py", "def test_value():\n    assert 2 == 2\n")
        self.assertIn("backend;", check_tdd(self.root, self.base))

    def test_web_implementation_requires_web_test(self):
        self.write("web/src/domain/tasks.ts", "export const value = () => 2;\n")
        self.write("backend/tests/test_tasks.py", "def test_value():\n    assert 2 == 2\n")
        with self.assertRaisesRegex(CheckFailure, "web: scoped implementation"):
            check_tdd(self.root, self.base)
        self.write("web/src/domain/tasks.test.ts", "test('value', () => expect(value()).toBe(2));\n")
        self.assertIn("web;", check_tdd(self.root, self.base))

    def test_unrelated_implementation_does_not_trigger(self):
        self.write("backend/app/main.py", "version = 2\n")
        self.git("add", "backend/app/main.py")
        self.assertIn("no scoped", check_tdd(self.root, self.base))

    def test_deletion_requires_test(self):
        (self.root / "backend/app/services/tasks.py").unlink()
        with self.assertRaisesRegex(CheckFailure, "backend: scoped implementation"):
            check_tdd(self.root, self.base)

    def test_rename_outside_scope_still_requires_test(self):
        self.git("mv", "backend/app/services/tasks.py", "backend/app/tasks.py")
        with self.assertRaisesRegex(CheckFailure, "backend: scoped implementation"):
            check_tdd(self.root, self.base)

    def test_current_scope_shrink_does_not_bypass_gate(self):
        self.write("backend/pyproject.toml", '[tool.mutmut]\nsource_paths = ["app/other/"]\n')
        self.write("backend/app/services/tasks.py", "def value():\n    return 2\n")
        with self.assertRaisesRegex(CheckFailure, "backend: scoped implementation"):
            check_tdd(self.root, self.base)

    def test_invalid_base_fails_closed(self):
        with self.assertRaisesRegex(CheckFailure, "git rev-parse failed"):
            check_tdd(self.root, "unknown-reference")

    def test_invalid_current_configuration_fails_closed(self):
        self.write("web/stryker.conf.json", "{}")
        with self.assertRaisesRegex(CheckFailure, "missing or invalid mutate"):
            check_tdd(self.root, self.base)

    def test_missing_base_configuration_fails_closed(self):
        self.git("rm", "web/stryker.conf.json")
        self.git("commit", "-q", "-m", "remove configuration")
        no_config_base = self.git("rev-parse", "HEAD").strip()
        self.write("web/stryker.conf.json", json.dumps({"mutate": ["src/domain/**/*.ts"]}))
        with self.assertRaisesRegex(CheckFailure, "git show failed"):
            check_tdd(self.root, no_config_base)


if __name__ == "__main__":
    unittest.main()
