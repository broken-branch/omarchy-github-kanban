import json
import subprocess
import sys
import uuid

from tests.backend_test_support import FIXTURES, ROOT, BackendTestCase


class SelectedAccessTest(BackendTestCase):

    def test_selected_access_uses_keyring_token_only_in_child_environment(self):
        credential = "sentinel-" + uuid.uuid4().hex
        self.add_repo()
        self.reply("auth-set", "--owner", "octo", "--mode", "selected")
        secure_log = self.root / "secure-gh.log"
        response = self.reply(
            "snapshot",
            FAKE_GH_FIXTURE=FIXTURES / "empty.json",
            FAKE_SECRET_VALUE=credential,
            GH_TOKEN="ambient-gh-token",
            FAKE_GH_EXPECT_TOKEN=credential,
            FAKE_GH_SECURE_LOG=secure_log,
        )
        self.assertTrue(response["ok"])
        invocations = [json.loads(line) for line in secure_log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(invocations), 3)
        self.assertTrue(all(entry["ghToken"] for entry in invocations))
        self.assertNotIn(credential, secure_log.read_text(encoding="utf-8"))
        self.assertNotIn(credential, self.gh_log.read_text(encoding="utf-8"))
        self.assertNotIn(credential, self.secret_log.read_text(encoding="utf-8"))
        self.assertNotIn(credential, json.dumps(response))
        config_file = self.home / ".config" / "omarchy-kanban" / "config.json"
        self.assertNotIn(credential, config_file.read_text(encoding="utf-8"))
        self.assertEqual(
            [json.loads(line) for line in self.secret_log.read_text(encoding="utf-8").splitlines()],
            [["lookup", "service", "github.com", "owner", "octo"]],
        )
        status = self.reply(
            "auth-status", "--owner", "OCTO", FAKE_SECRET_VALUE=credential,
        )
        self.assertEqual(status["data"]["auth"], {
            "host": "github.com", "owner": "octo", "mode": "selected", "credential": "available",
            "account": "octocat",
        })
        self.assertNotIn(credential, json.dumps(status))

    def test_auth_status_probes_the_effective_credential_and_reports_denial(self):
        self.add_repo()
        environment = self.reply(
            "auth-status", "--owner", "octo", GH_TOKEN="ambient",
            FAKE_GH_ACCOUNT="environment-user",
        )["data"]["auth"]
        self.assertEqual(environment["credential"], "environment")
        self.assertEqual(environment["account"], "environment-user")

        self.reply("auth-set", "--owner", "octo", "--mode", "selected")
        denied = self.reply(
            "auth-status", "--owner", "octo", FAKE_SECRET_VALUE="restricted",
            FAKE_GH_ERROR="authentication required: token expired",
        )
        self.assertEqual(denied["code"], "credential_invalid")

    def test_selected_access_never_falls_back_when_credential_is_unavailable(self):
        self.add_repo()
        self.reply("auth-set", "--owner", "octo", "--mode", "selected")
        cases = [("missing", "credential_missing"), ("locked", "keyring_unavailable")]
        for failure, code in cases:
            with self.subTest(code=code):
                gh_log = self.root / f"gh-{code}.log"
                response = self.reply(
                    "snapshot", FAKE_SECRET_ERROR=failure, FAKE_GH_LOG=gh_log,
                )
                self.assertEqual(response["code"], code)
                self.assertFalse(gh_log.exists())

    def test_selected_access_classifies_credential_repo_network_and_missing_gh(self):
        credential = "sentinel-" + uuid.uuid4().hex
        self.add_repo()
        self.reply("auth-set", "--owner", "octo", "--mode", "selected")
        cases = [
            ("authentication required: token expired", "credential_invalid", False),
            ("HTTP 403 forbidden", "forbidden", False),
            ("could not resolve host: api.github.com", "offline", True),
        ]
        for message, code, retryable in cases:
            with self.subTest(code=code):
                gh_log = self.root / f"gh-{code}.log"
                response = self.reply(
                    "snapshot", FAKE_SECRET_VALUE=credential, FAKE_GH_ERROR=message,
                    FAKE_GH_LOG=gh_log,
                )
                self.assertFalse(response["ok"])
                self.assertEqual(response["code"], code)
                self.assertEqual(response["retryable"], retryable)
                self.assertEqual(len(gh_log.read_text(encoding="utf-8").splitlines()), 1)
        (self.bin / "gh").unlink()
        missing_gh_bin = self.root / "missing-gh-bin"
        missing_gh_bin.mkdir()
        (missing_gh_bin / "secret-tool").symlink_to(self.bin / "secret-tool")
        (missing_gh_bin / "python3").symlink_to(sys.executable)
        response = self.reply(
            "snapshot", FAKE_SECRET_VALUE=credential,
            PATH=str(missing_gh_bin),
        )
        self.assertEqual(response["code"], "gh_unavailable")

    def test_selected_pr_checks_permission_retry_is_narrow_and_unknown(self):
        credential = "sentinel-" + uuid.uuid4().hex
        self.add_repo()
        self.reply("auth-set", "--owner", "octo", "--mode", "selected")
        response = self.reply(
            "detail", "--repo", "octo/widgets", "--kind", "pr", "--number", "10",
            FAKE_GH_FIXTURE=FIXTURES / "detail.json",
            FAKE_SECRET_VALUE=credential,
            FAKE_GH_CHECKS_DENIED="1",
        )
        self.assertTrue(response["ok"])
        item = response["data"]["item"]
        self.assertEqual(item["checkState"], "unknown")
        self.assertFalse(item["checksAvailable"])
        self.assertEqual(item["checks"], [])
        invocations = [json.loads(line) for line in self.gh_log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(invocations), 2)
        self.assertIn("statusCheckRollup", invocations[0][-1])
        self.assertNotIn("statusCheckRollup", invocations[1][-1])

        unrelated_log = self.root / "unrelated.log"
        failed = self.reply(
            "detail", "--repo", "octo/widgets", "--kind", "pr", "--number", "10",
            FAKE_SECRET_VALUE=credential,
            FAKE_GH_ERROR="GraphQL: unrelated resolver failure",
            FAKE_GH_LOG=unrelated_log,
        )
        self.assertEqual(failed["code"], "gh_error")
        self.assertEqual(len(unrelated_log.read_text(encoding="utf-8").splitlines()), 1)

    def test_selected_snapshot_recovers_from_partial_graphql_check_permission_errors(self):
        credential = "sentinel-" + uuid.uuid4().hex
        self.add_repo()
        self.reply("auth-set", "--owner", "octo", "--mode", "selected")
        response = self.reply(
            "snapshot", FAKE_GH_FIXTURE=FIXTURES / "snapshot.json", FAKE_SECRET_VALUE=credential,
            FAKE_GH_CHECKS_PARTIAL="1",
        )
        self.assertTrue(response["ok"])
        cards = response["data"]["snapshot"]["items"]
        self.assertTrue(all(not card["checksAvailable"] for card in cards if card["kind"] == "pr"))

    def test_selected_snapshot_recovers_from_nonzero_gh_check_permission_errors(self):
        credential = "sentinel-" + uuid.uuid4().hex
        self.add_repo()
        self.reply("auth-set", "--owner", "octo", "--mode", "selected")
        response = self.reply(
            "snapshot", FAKE_GH_FIXTURE=FIXTURES / "snapshot.json", FAKE_SECRET_VALUE=credential,
            FAKE_GH_CHECKS_DENIED="1",
            GH_TOKEN="ambient-gh-token",
            FAKE_GH_EXPECT_TOKEN=credential,
        )
        self.assertTrue(response["ok"], response)
        cards = response["data"]["snapshot"]["items"]
        prs = [card for card in cards if card["kind"] == "pr"]
        self.assertEqual(len(prs), 10)
        self.assertTrue(all(not card["checksAvailable"] for card in prs))
        self.assertTrue(all(card["checkState"] == "unknown" for card in prs))
        invocations = [json.loads(line) for line in self.gh_log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(invocations), 5)
        queries = [next(argument for argument in invocation if argument.startswith("query="))
                   for invocation in invocations]
        self.assertIn("statusCheckRollup", queries[1])
        self.assertTrue(all("statusCheckRollup" not in query for query in queries[2:]))

    def test_terminal_helper_sends_token_only_to_secret_tool_stdin(self):
        credential = "sentinel-" + uuid.uuid4().hex
        helper = ROOT / "bin" / "omarchy-kanban-store-token"
        env = self.env.copy()
        env["FAKE_SECRET_VALUE"] = credential
        completed = subprocess.run(
            [sys.executable, str(helper), "octo"], input=credential + "\n",
            text=True, capture_output=True, env=env, check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        invocation = json.loads(self.secret_log.read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual(invocation, [
            "store", "--label=Kanban: github.com/octo",
            "service", "github.com", "owner", "octo",
        ])
        self.assertNotIn(credential, completed.stdout + completed.stderr)
        self.assertNotIn(credential, self.secret_log.read_text(encoding="utf-8"))
