"""Negative probes ensure drift is detected, not just that a fixture passes."""

import json
from pathlib import Path
import tempfile
import unittest

from scripts.check_contracts import CheckFailure, check_adr, check_environment, check_error_codes


class ContractChecksTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.write("backend/app/core/env_keys.py", 'APP_VERSION = "APP_VERSION"\nCORS_ORIGINS = "CORS_ORIGINS"\n')
        self.write("backend/app/main.py", 'import os\nfrom .core import env_keys\nversion = os.getenv(env_keys.APP_VERSION, "dev")\n')
        self.write(".env.example", "APP_VERSION=0.1.0\nCORS_ORIGINS=http://localhost:5173\n")
        self.infra({"APP_VERSION": "0.1.0", "CORS_ORIGINS": "http://localhost:5173"})
        self.write("backend/app/core/errors.py", 'from enum import Enum\nclass ErrorCode(str, Enum):\n    TASK_NOT_FOUND = "TASK_NOT_FOUND"\n    INVALID_TASK_ID = "INVALID_TASK_ID"\n')
        self.write("web/src/api/errorCodes.ts", 'export const ERROR_CODES = ["TASK_NOT_FOUND", "INVALID_TASK_ID"] as const;\n')
        self.write("docs/adr/README.md", "# Decisions\n\n| ID | Title | Status | File |\n|---|---|---|---|\n| 0001 | Contract ownership | Accepted | [0001-contracts.md](0001-contracts.md) |\n")
        self.write("docs/adr/0001-contracts.md", "# 0001: Contract ownership\n\nStatus: Accepted\n")

    def write(self, path, content):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    def infra(self, values):
        self.write("infra/env.auto.tfvars.json", json.dumps({"application_env": values}))

    def test_consistent_contracts_pass(self):
        self.assertIn("2 keys", check_environment(self.root))
        self.assertIn("2 codes", check_error_codes(self.root))
        self.assertIn("1 decisions", check_adr(self.root))

    def test_missing_environment_consumer_fails(self):
        self.write(".env.example", "APP_VERSION=0.1.0\n")
        with self.assertRaisesRegex(CheckFailure, "missing=.*CORS_ORIGINS"):
            check_environment(self.root)

    def test_stale_environment_name_fails(self):
        self.write(".env.example", "APP_VERSION=0.1.0\nCORS_ORIGINS=x\nOLD_VERSION=x\n")
        with self.assertRaisesRegex(CheckFailure, "extra=.*OLD_VERSION"):
            check_environment(self.root)

    def test_infrastructure_missing_and_extra_fail(self):
        self.infra({"APP_VERSION": "x", "OLD_CORS": "x"})
        with self.assertRaisesRegex(CheckFailure, "missing=.*CORS_ORIGINS.*extra=.*OLD_CORS"):
            check_environment(self.root)

    def test_duplicate_environment_consumer_fails(self):
        self.write(".env.example", "APP_VERSION=x\nCORS_ORIGINS=x\nAPP_VERSION=y\n")
        with self.assertRaisesRegex(CheckFailure, "duplicate"):
            check_environment(self.root)

    def test_nonliteral_environment_source_fails(self):
        self.write("backend/app/core/env_keys.py", 'APP_VERSION = str("APP_VERSION")\n')
        with self.assertRaisesRegex(CheckFailure, "literal string"):
            check_environment(self.root)

    def test_duplicate_environment_source_values_fail(self):
        self.write("backend/app/core/env_keys.py", 'APP_VERSION = "APP_VERSION"\nOTHER = "APP_VERSION"\n')
        with self.assertRaisesRegex(CheckFailure, "duplicate"):
            check_environment(self.root)

    def test_literal_environment_accesses_and_aliases_fail(self):
        examples = [
            'import os\nvalue = os.getenv("APP_VERSION")\n',
            'import os\nvalue = os.getenv(key="APP_VERSION")\n',
            'import os as system\nvalue = system.environ.get("APP_VERSION")\n',
            'import os\nvalue = os.environ["APP_VERSION"]\n',
            'from os import getenv as read_env\nvalue = read_env("APP_VERSION")\n',
            'from os import environ as environment\nvalue = environment["APP_VERSION"]\n',
            'import os\nread_env = os.getenv\nvalue = read_env("APP_VERSION")\n',
        ]
        for source in examples:
            with self.subTest(source=source):
                self.write("backend/app/main.py", source)
                with self.assertRaisesRegex(CheckFailure, "literal environment key"):
                    check_environment(self.root)

    def test_comments_and_unrelated_get_do_not_trigger(self):
        self.write("backend/app/main.py", '# os.getenv("NOT_A_KEY")\nvalue = {"APP_VERSION": "x"}.get("APP_VERSION")\n')
        check_environment(self.root)

    def test_missing_error_code_fails(self):
        self.write("web/src/api/errorCodes.ts", 'export const ERROR_CODES = ["TASK_NOT_FOUND"] as const;')
        with self.assertRaisesRegex(CheckFailure, "missing=.*INVALID_TASK_ID"):
            check_error_codes(self.root)

    def test_stale_error_code_fails(self):
        self.write("web/src/api/errorCodes.ts", 'export const ERROR_CODES = ["TASK_NOT_FOUND", "INVALID_TASK_ID", "OLD_ERROR"] as const;')
        with self.assertRaisesRegex(CheckFailure, "extra=.*OLD_ERROR"):
            check_error_codes(self.root)

    def test_duplicate_error_code_fails(self):
        self.write("web/src/api/errorCodes.ts", 'export const ERROR_CODES = ["TASK_NOT_FOUND", "TASK_NOT_FOUND", "INVALID_TASK_ID"] as const;')
        with self.assertRaisesRegex(CheckFailure, "duplicate"):
            check_error_codes(self.root)

    def test_computed_error_array_fails_closed(self):
        self.write("web/src/api/errorCodes.ts", 'export const ERROR_CODES = makeCodes();')
        with self.assertRaisesRegex(CheckFailure, "literal array"):
            check_error_codes(self.root)

    def test_commented_error_array_cannot_mask_computed_array(self):
        self.write("web/src/api/errorCodes.ts", '// export const ERROR_CODES = ["TASK_NOT_FOUND", "INVALID_TASK_ID"] as const;\nexport const ERROR_CODES = makeCodes();')
        with self.assertRaisesRegex(CheckFailure, "literal array"):
            check_error_codes(self.root)

    def test_comments_inside_error_array_are_ignored(self):
        self.write("web/src/api/errorCodes.ts", 'export const ERROR_CODES = [\n"TASK_NOT_FOUND", // one error\n/* another */ "INVALID_TASK_ID",\n] as const;')
        check_error_codes(self.root)

    def test_unindexed_adr_fails(self):
        self.write("docs/adr/0002-new.md", "# 0002: New decision\n\nStatus: Proposed\n")
        with self.assertRaisesRegex(CheckFailure, "ADR index IDs"):
            check_adr(self.root)

    def test_missing_adr_file_fails(self):
        (self.root / "docs/adr/0001-contracts.md").unlink()
        with self.assertRaisesRegex(CheckFailure, "extra=.*0001"):
            check_adr(self.root)

    def test_adr_title_status_and_link_mismatches_fail(self):
        original = (self.root / "docs/adr/README.md").read_text()
        for text in [original.replace("Contract ownership", "Old title"),
                     original.replace("Accepted", "Proposed"),
                     original.replace("(0001-contracts.md)", "(0001-old.md)")]:
            with self.subTest(index=text):
                self.write("docs/adr/README.md", text)
                with self.assertRaisesRegex(CheckFailure, "differs from index"):
                    check_adr(self.root)

    def test_adr_heading_id_mismatch_fails(self):
        self.write("docs/adr/0001-contracts.md", "# 0002: Contract ownership\n\nStatus: Accepted\n")
        with self.assertRaisesRegex(CheckFailure, "heading ID"):
            check_adr(self.root)

    def test_duplicate_adr_id_in_index_fails(self):
        path = self.root / "docs/adr/README.md"
        path.write_text(path.read_text() + "| 0001 | Contract ownership | Accepted | [0001-contracts.md](0001-contracts.md) |\n")
        with self.assertRaisesRegex(CheckFailure, "duplicate ID"):
            check_adr(self.root)

    def test_duplicate_adr_id_in_files_fails(self):
        self.write("docs/adr/0001-other.md", "# 0001: Another decision\n\nStatus: Accepted\n")
        with self.assertRaisesRegex(CheckFailure, "duplicate ID"):
            check_adr(self.root)


if __name__ == "__main__":
    unittest.main()
