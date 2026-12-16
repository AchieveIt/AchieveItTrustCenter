"""Step definitions for access_request_triage.feature and package_overview_build.feature."""

import json
import os
import subprocess
import sys
from pathlib import Path

from behave import given, then, when

ROOT = Path(__file__).resolve().parents[3]
TRIAGE = ROOT / "scripts" / "triage_access_request.py"
BUILD = ROOT / "scripts" / "build_fedramp_certification_package_overview.py"


def parse_outputs(text):
    return dict(line.split("=", 1) for line in text.splitlines() if "=" in line)


@given('an access request issue with requester email "{email}"')
def step_access_request(context, email):
    context.issue_body = (
        f"### Requester name\n\nJane\n\n### Requester email\n\n{email}\n\n"
        "### Organization\n\nAgency\n\n### Access need\n\nAssessment review\n"
    )


@given("an issue that does not use the access request form")
def step_other_issue(context):
    context.issue_body = "The trust center page has a typo. Contact me at a@va.gov"


@when("the access request is triaged")
def step_triage(context):
    out = context.workdir / "github_output"
    env = dict(os.environ, ISSUE_BODY=context.issue_body, GITHUB_OUTPUT=str(out))
    env.pop("ALLOWED_DOMAINS", None)
    subprocess.run([sys.executable, str(TRIAGE)], env=env, check=True)
    context.triage = parse_outputs(out.read_text(encoding="utf-8"))


@then("the issue is recognised as an access request")
def step_is_request(context):
    assert context.triage["is_access_request"] == "true", context.triage


@then("the issue is not recognised as an access request")
def step_not_request(context):
    assert context.triage["is_access_request"] == "false", context.triage


@then("the request is {decision}")
def step_decision(context, decision):
    expected = {"allowed": "true", "rejected": "false"}[decision]
    assert context.triage["allowed"] == expected, context.triage


def run_build(context, readme):
    context.output_json = context.workdir / "dist" / "overview.json"
    context.result = subprocess.run(
        [sys.executable, str(BUILD), "--readme", str(readme), "--output", str(context.output_json)],
        capture_output=True,
        text=True,
    )


@given("a README without the source-of-truth markers")
def step_bad_readme(context):
    context.readme = context.workdir / "README.md"
    context.readme.write_text("# Trust Center\nNo embedded JSON here.\n", encoding="utf-8")


@when("the package overview is built from the repository README")
def step_build_repo(context):
    run_build(context, ROOT / "README.md")


@when("the package overview is built from that README")
def step_build_given(context):
    run_build(context, context.readme)


@then("the build succeeds")
def step_build_ok(context):
    assert context.result.returncode == 0, context.result.stderr
    context.overview = json.loads(context.output_json.read_text(encoding="utf-8"))


@then('the JSON names package "{package_id}" from provider "{provider}"')
def step_json_ident(context, package_id, provider):
    ident = context.overview["serviceIdentification"]
    assert ident["fedRampPackageId"] == package_id, ident
    assert ident["providerName"] == provider, ident


@then("the JSON declares the FedRAMP certification package overview schema")
def step_json_schema(context):
    assert "fedramp-certification-package-overview-schema" in context.overview["$schema"]


@then("the build fails with a message about missing markers")
def step_build_fails(context):
    assert context.result.returncode != 0
    assert "Could not find FedRAMP source-of-truth markers" in context.result.stderr, context.result.stderr
