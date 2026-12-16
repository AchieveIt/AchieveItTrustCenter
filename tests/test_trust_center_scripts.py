"""Unit tests for the package overview builder and the access-request triage script."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_fedramp_certification_package_overview as build  # noqa: E402
import triage_access_request as triage  # noqa: E402


def readme_with(payload: str) -> str:
    return f"# Title\n{build.START_MARKER}{payload}{build.END_MARKER}\nmore text\n"


class BuildPackageOverviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, text):
        path = self.dir / "README.md"
        path.write_text(text, encoding="utf-8")
        return path

    def test_extracts_embedded_json(self):
        path = self.write(readme_with('{"serviceIdentification": {"serviceName": "X"}}'))
        self.assertEqual(
            build.extract_package_overview(path),
            {"serviceIdentification": {"serviceName": "X"}},
        )

    def test_missing_markers_exits(self):
        with self.assertRaises(SystemExit):
            build.extract_package_overview(self.write("# no markers\n"))

    def test_invalid_json_exits(self):
        with self.assertRaises(SystemExit):
            build.extract_package_overview(self.write(readme_with("{not json")))

    def test_non_object_json_exits(self):
        with self.assertRaises(SystemExit):
            build.extract_package_overview(self.write(readme_with("[1, 2]")))

    def test_cli_writes_output_file(self):
        readme = self.write(readme_with('{"a": 1}'))
        out = self.dir / "dist" / "overview.json"
        subprocess.run(
            [sys.executable, str(ROOT / "scripts/build_fedramp_certification_package_overview.py"),
             "--readme", str(readme), "--output", str(out)],
            check=True,
        )
        self.assertEqual(json.loads(out.read_text(encoding="utf-8")), {"a": 1})


class RepositoryReadmeTests(unittest.TestCase):
    """Guards on this repository's real README source of truth."""

    data = build.extract_package_overview(ROOT / "README.md")

    def test_readme_declares_package_id_and_provider(self):
        ident = self.data["serviceIdentification"]
        self.assertEqual(ident["fedRampPackageId"], "FR2106555313")
        self.assertEqual(ident["providerName"], "AchieveIt Online, LLC")

    def test_readme_declares_schema(self):
        self.assertIn("/schemas/fedramp-certification-package-overview-schema", self.data["$schema"])


def body(email="jane@agency.gov", access=True):
    text = f"### Requester name\n\nJane\n\n### Requester email\n\n{email}\n\n### Organization\n\nX\n\n"
    if access:
        text += "### Access need\n\nAudit\n"
    return text


class TriageTests(unittest.TestCase):
    def test_gov_and_mil_are_allowed(self):
        for email in ("a@va.gov", "a@army.mil", "a@sub.agency.gov"):
            with self.subTest(email=email):
                self.assertTrue(triage.triage(body(email)).allowed)

    def test_configured_domains_and_subdomains_are_allowed(self):
        for email in ("a@achieveit.com", "a@eng.achieveit.com", "a@sunstonesecure.com"):
            with self.subTest(email=email):
                self.assertTrue(triage.triage(body(email)).allowed)

    def test_lookalike_and_other_domains_are_rejected(self):
        for email in ("a@gmail.com", "a@notachieveit.com", "a@achieveit.com.evil.io", "a@gov.example.com"):
            with self.subTest(email=email):
                self.assertFalse(triage.triage(body(email)).allowed)

    def test_email_is_lowercased_and_domain_extracted(self):
        result = triage.triage(body("Jane.Doe@VA.GOV"))
        self.assertEqual(result.email, "jane.doe@va.gov")
        self.assertEqual(result.domain, "va.gov")

    def test_email_read_from_requester_field_not_elsewhere(self):
        text = "### Requester email\n\nx@gmail.com\n\n### Access need\n\ncc boss@va.gov\n"
        self.assertFalse(triage.triage(text).allowed)

    def test_non_access_request_issue_is_flagged(self):
        self.assertFalse(triage.triage(body(access=False)).is_access_request)
        self.assertFalse(triage.triage(None).is_access_request)

    def test_missing_email_is_rejected(self):
        result = triage.triage(body(email="no address given"))
        self.assertEqual((result.email, result.allowed), ("", False))

    def test_parse_allowed_domains(self):
        self.assertEqual(triage.parse_allowed_domains(" Foo.com, .bar.org ,"), ("foo.com", "bar.org"))
        self.assertEqual(triage.parse_allowed_domains(""), triage.DEFAULT_ALLOWED_DOMAINS)

    def test_main_writes_github_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            env = dict(os.environ, ISSUE_BODY=body("a@example.com"),
                       ALLOWED_DOMAINS="example.com", GITHUB_OUTPUT=str(out))
            subprocess.run([sys.executable, str(ROOT / "scripts/triage_access_request.py")],
                           env=env, check=True)
            self.assertEqual(
                out.read_text(encoding="utf-8"),
                "is_access_request=true\nemail=a@example.com\ndomain=example.com\nallowed=true\n",
            )

    def test_workflow_allowed_domains_match_script_defaults(self):
        workflow = (ROOT / ".github/workflows/triage-access-requests.yml").read_text(encoding="utf-8")
        self.assertIn("ALLOWED_DOMAINS: " + ",".join(triage.DEFAULT_ALLOWED_DOMAINS), workflow)


if __name__ == "__main__":
    unittest.main()
