"""Shared fake processes and subprocess harness for backend tests."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend.py"
FIXTURES = ROOT / "tests" / "fixtures"
SPEC = importlib.util.spec_from_file_location("omarchy_backend", BACKEND)
BACKEND_MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BACKEND_MODULE)

FAKE_GH = r'''#!/usr/bin/env python3
import json
import os
from pathlib import Path
import sys

arguments = sys.argv[1:]
log = os.environ.get("FAKE_GH_LOG")
if log:
    with open(log, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(arguments) + "\n")

secure_log = os.environ.get("FAKE_GH_SECURE_LOG")
if secure_log:
    with open(secure_log, "a", encoding="utf-8") as handle:
        handle.write(json.dumps({
            "argv": arguments,
            "ghToken": "GH_TOKEN" in os.environ,
            "githubToken": "GITHUB_TOKEN" in os.environ,
        }) + "\n")

expected_token = os.environ.get("FAKE_GH_EXPECT_TOKEN")
if expected_token is not None and os.environ.get("GH_TOKEN") != expected_token:
    sys.stderr.write("authentication required; selected token missing\n")
    raise SystemExit(1)

error = os.environ.get("FAKE_GH_ERROR")
if error:
    if os.environ.get("FAKE_GH_RATE_RESET"):
        sys.stdout.write("HTTP/2 403\nX-RateLimit-Reset: " + os.environ["FAKE_GH_RATE_RESET"] + "\n\n")
    sys.stderr.write(error + "\n")
    raise SystemExit(1)

if os.environ.get("FAKE_GH_CHECKS_DENIED") and any("statusCheckRollup" in argument for argument in arguments):
    sys.stderr.write("GraphQL: Resource not accessible by personal access token (statusCheckRollup)\n")
    raise SystemExit(1)

if arguments[:2] == ["api", "user"]:
    json.dump({"login": os.environ.get("FAKE_GH_ACCOUNT", "octocat")}, sys.stdout)
    raise SystemExit(0)

fixture = json.loads(Path(os.environ["FAKE_GH_FIXTURE"]).read_text(encoding="utf-8"))
if arguments[:2] == ["api", "graphql"]:
    query = next((argument.split("=", 1)[1] for argument in arguments if argument.startswith("query=")), "")
    if "issues(first:" in query:
        key = "issue list open"
        connection = "issues"
    elif "states: OPEN" in query:
        key = "pr list open"
        connection = "pullRequests"
    else:
        key = "pr list merged"
        connection = "pullRequests"
    value = fixture.get(key)
    if isinstance(value, dict) and "generate" in value:
        count = value["generate"]
        cursor = next((argument.split("=", 1)[1] for argument in arguments if argument.startswith("cursor=")), "null")
        start = 0 if cursor == "null" else int(cursor)
        page_size = 50 if connection == "issues" else 30
        value = []
        for number in range(start + 1, min(count, start + page_size) + 1):
            item = {
                "number": number,
                "title": f"Generated {number}",
                "author": None,
                "labels": [],
                "assignees": [],
                "updatedAt": f"2026-01-{((number - 1) % 28) + 1:02d}T00:00:00Z",
            }
            if connection == "issues":
                item["blockedBy"] = []
            else:
                item.update({
                    "isDraft": False,
                    "statusCheckRollup": [],
                    "reviewDecision": "",
                    "mergeStateStatus": "UNKNOWN",
                    "closingIssuesReferences": [],
                })
            value.append(item)
        has_next = start + page_size < count
        end_cursor = str(start + page_size) if has_next else None
    elif isinstance(value, list):
        cursor = next((argument.split("=", 1)[1] for argument in arguments if argument.startswith("cursor=")), "null")
        start = 0 if cursor == "null" else int(cursor)
        page_size = 50 if connection == "issues" else 30
        all_items = value
        value = all_items[start:start + page_size]
        has_next = start + page_size < len(all_items)
        end_cursor = str(start + page_size) if has_next else None
    else:
        sys.stderr.write("fixture key missing\n")
        raise SystemExit(2)
    def connection_node(item):
        node = dict(item)
        for field in ("labels", "assignees", "blockedBy", "closingIssuesReferences"):
            if field in node:
                node[field] = {"nodes": node[field]}
        if isinstance(node.get("statusCheckRollup"), list):
            node["commits"] = {
                "nodes": [{"commit": {"statusCheckRollup": {
                    "contexts": {"nodes": node["statusCheckRollup"]}
                }}}]
            }
            node.pop("statusCheckRollup")
        if "statusCheckRollup {" not in query:
            node.pop("statusCheckRollup", None)
            node.pop("commits", None)
        return node
    response = {"data": {"repository": {connection: {"nodes": [connection_node(item) for item in value],
        "pageInfo": {"hasNextPage": has_next, "endCursor": end_cursor}}},
        "rateLimit": {"cost": 1, "resetAt": "2026-01-01T01:00:00Z"}}}
    if os.environ.get("FAKE_GH_CHECKS_PARTIAL") and "statusCheckRollup" in query:
        response["errors"] = [{"message": "Resource not accessible by personal access token (statusCheckRollup)"}]
    json.dump(response, sys.stdout)
    raise SystemExit(0)
elif len(arguments) >= 2 and arguments[1] == "list":
    state = arguments[arguments.index("--state") + 1]
    key = f"{arguments[0]} list {state}"
elif len(arguments) >= 3 and arguments[1] == "view":
    key = f"{arguments[0]} view {arguments[2]}"
else:
    sys.stderr.write("unsupported fake gh invocation\n")
    raise SystemExit(2)

value = fixture.get(key)
if isinstance(value, dict) and "generate" in value:
    count = value["generate"]
    limit = int(arguments[arguments.index("--limit") + 1])
    count = min(count, limit)
    value = []
    for number in range(1, count + 1):
        item = {
            "number": number,
            "title": f"Generated {number}",
            "author": None,
            "labels": [],
            "assignees": [],
            "updatedAt": f"2026-01-{((number - 1) % 28) + 1:02d}T00:00:00Z",
        }
        if arguments[0] == "issue":
            item["blockedBy"] = []
        if arguments[0] == "pr":
            item.update({
                "isDraft": False,
                "statusCheckRollup": [],
                "reviewDecision": "",
                "mergeStateStatus": "UNKNOWN",
                "closingIssuesReferences": [],
            })
        value.append(item)
if value is None:
    sys.stderr.write("fixture key missing\n")
    raise SystemExit(2)
if os.environ.get("FAKE_LONG_DETAIL") and arguments[1] == "view":
    value["title"] = "T" * 510 + "\u0000"
    value["body"] = "B" * 20010 + "\u0007"
fields = set(arguments[arguments.index("--json") + 1].split(","))
if isinstance(value, list):
    value = [{key: item[key] for key in fields if key in item} for item in value]
else:
    value = {key: value[key] for key in fields if key in value}
json.dump(value, sys.stdout)
'''

FAKE_SECRET_TOOL = r'''#!/usr/bin/env python3
import json
import os
import sys

arguments = sys.argv[1:]
log = os.environ.get("FAKE_SECRET_LOG")
if log:
    with open(log, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(arguments) + "\n")
if arguments and arguments[0] == "lookup":
    error = os.environ.get("FAKE_SECRET_ERROR")
    if error:
        if error != "missing":
            sys.stderr.write("keyring unavailable\n")
        raise SystemExit(1)
    sys.stdout.write(os.environ.get("FAKE_SECRET_VALUE", ""))
    raise SystemExit(0)
if arguments and arguments[0] == "store":
    value = sys.stdin.read()
    raise SystemExit(0 if value == os.environ.get("FAKE_SECRET_VALUE") else 1)
raise SystemExit(2)
'''

FAKE_OPEN = r'''#!/usr/bin/env python3
import json
import os
import sys
with open(os.environ["FAKE_OPEN_LOG"], "a", encoding="utf-8") as handle:
    handle.write(json.dumps(sys.argv[1:]) + "\n")
raise SystemExit(int(os.environ.get("FAKE_OPEN_EXIT", "0")))
'''

FAKE_TERMINAL = r'''#!/usr/bin/env python3
import json
import os
import sys
with open(os.environ["FAKE_TERMINAL_LOG"], "a", encoding="utf-8") as handle:
    handle.write(json.dumps(sys.argv[1:]) + "\n")
'''


class BackendTestCase(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.home = self.root / "home"
        self.bin = self.root / "bin"
        self.home.mkdir()
        self.bin.mkdir()
        self._executable("gh", FAKE_GH)
        self._executable("secret-tool", FAKE_SECRET_TOOL)
        self._executable("xdg-open", FAKE_OPEN)
        self._executable("omarchy-launch-terminal", FAKE_TERMINAL)
        self.gh_log = self.root / "gh.log"
        self.secret_log = self.root / "secret.log"
        self.open_log = self.root / "open.log"
        self.terminal_log = self.root / "terminal.log"
        self.env = os.environ.copy()
        self.env.update({
            "HOME": str(self.home),
            "PATH": str(self.bin) + os.pathsep + self.env.get("PATH", ""),
            "FAKE_GH_FIXTURE": str(FIXTURES / "empty.json"),
            "FAKE_GH_LOG": str(self.gh_log),
            "FAKE_SECRET_LOG": str(self.secret_log),
            "FAKE_OPEN_LOG": str(self.open_log),
            "FAKE_TERMINAL_LOG": str(self.terminal_log),
        })

    def _executable(self, name, source):
        path = self.bin / name
        path.write_text(source, encoding="utf-8")
        path.chmod(0o755)

    def run_backend(self, *arguments, expect=0, **environment):
        env = self.env.copy()
        env.update({key: str(value) for key, value in environment.items()})
        completed = subprocess.run(
            [sys.executable, str(BACKEND), *arguments],
            text=True,
            capture_output=True,
            env=env,
            check=False,
        )
        self.assertEqual(completed.returncode, expect, completed.stderr)
        return completed

    def reply(self, *arguments, **environment):
        completed = self.run_backend(*arguments, **environment)
        self.assertEqual(completed.stderr, "")
        self.assertTrue(completed.stdout.endswith("\n"))
        self.assertEqual(len(completed.stdout.splitlines()), 1)
        return json.loads(completed.stdout)

    def add_repo(self, repo="octo/widgets", path=None, settle=True):
        arguments = ["repo-add", "--repo", repo]
        if path is not None:
            arguments.extend(("--path", str(path)))
        reply = self.reply(*arguments)
        self.assertTrue(reply["ok"])
        if settle:
            owner = repo.split("/", 1)[0]
            reply = self.reply("auth-set", "--owner", owner, "--mode", "gh")
            self.assertTrue(reply["ok"])
        return reply
