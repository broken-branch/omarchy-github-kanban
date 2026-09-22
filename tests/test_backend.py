import json
import subprocess
import time
import unittest
from unittest import mock
from urllib.parse import parse_qs, urlparse

from tests.backend_test_support import BACKEND_MODULE, FIXTURES, ROOT, BackendTestCase


class BackendTest(BackendTestCase):

    def test_config_mutations_are_persistent_and_select_deterministically(self):
        project = self.root / "project"
        project.mkdir()
        linked = self.root / "linked"
        linked.symlink_to(project, target_is_directory=True)

        first = self.add_repo(path=linked)["data"]["config"]
        self.assertEqual(first, {
            "version": 1,
            "activeRepo": "octo/widgets",
            "repositories": [{"repo": "octo/widgets", "path": str(project)}],
            "access": {"octo": "gh"},
        })
        added = self.add_repo("two/repo")["data"]["config"]
        self.assertEqual(added["activeRepo"], "two/repo")
        selected = self.reply("repo-select", "--repo", "octo/widgets")["data"]["config"]
        self.assertEqual(selected["activeRepo"], "octo/widgets")
        removed = self.reply("repo-remove", "--repo", "two/repo")["data"]["config"]
        self.assertEqual(removed["activeRepo"], "octo/widgets")

        config_file = self.home / ".config" / "omarchy-kanban" / "config.json"
        self.assertEqual(json.loads(config_file.read_text(encoding="utf-8")), removed)
        self.assertEqual(list(config_file.parent.glob(".config.*.tmp")), [])

    def test_duplicate_add_without_path_preserves_existing_path(self):
        project = self.root / "project"
        project.mkdir()
        self.add_repo(path=project)
        self.add_repo("two/repo")
        updated = self.add_repo()["data"]["config"]
        self.assertEqual(updated["repositories"][0]["path"], str(project))
        self.assertEqual(updated["activeRepo"], "two/repo")

    def test_windows_set_persists_open_projects_in_order(self):
        self.add_repo()
        self.add_repo("two/repo")

        saved = self.reply(
            "windows-set", "--repo", "two/repo", "--repo", "octo/widgets"
        )["data"]["config"]
        self.assertEqual(saved["windows"], ["two/repo", "octo/widgets"])
        self.assertEqual(
            json.loads((self.home / ".config" / "omarchy-kanban" / "config.json").read_text(encoding="utf-8"))["windows"],
            ["two/repo", "octo/widgets"],
        )

        cleared = self.reply("windows-set")["data"]["config"]
        self.assertEqual(cleared["windows"], [])

    def test_legacy_config_bytes_and_default_gh_access_are_preserved(self):
        config_file = self.home / ".config" / "omarchy-kanban" / "config.json"
        config_file.parent.mkdir(parents=True)
        legacy = b'{ "version": 1, "activeRepo": "octo/widgets", "repositories": [{"repo":"octo/widgets","path":null}] }\n'
        config_file.write_bytes(legacy)

        response = self.reply("snapshot", FAKE_GH_FIXTURE=FIXTURES / "empty.json")
        self.assertTrue(response["ok"])
        self.assertNotIn("windows", self.reply("config")["data"]["config"])
        self.assertEqual(config_file.read_bytes(), legacy)
        status = self.reply("auth-status", "--owner", "octo")["data"]["auth"]
        self.assertEqual(status, {
            "host": "github.com", "owner": "octo", "mode": "gh", "credential": "github_cli",
            "account": "octocat",
        })
        self.assertFalse(self.secret_log.exists())

    def test_default_gh_access_preserves_effective_ambient_token(self):
        self.add_repo()
        secure_log = self.root / "secure-gh.log"
        response = self.reply(
            "snapshot",
            GH_TOKEN="ambient-gh-token",
            GITHUB_TOKEN="ambient-github-token",
            FAKE_GH_SECURE_LOG=secure_log,
            FAKE_GH_EXPECT_TOKEN="ambient-gh-token",
        )
        self.assertTrue(response["ok"])
        invocations = [json.loads(line) for line in secure_log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(invocations), 3)
        self.assertTrue(all(entry["ghToken"] and entry["githubToken"] for entry in invocations))

    def test_deleted_stored_path_keeps_config_valid_until_open(self):
        project = self.root / "deleted-project"
        project.mkdir()
        self.add_repo(path=project)
        project.rmdir()

        config = self.reply("config")
        self.assertTrue(config["ok"])
        self.assertEqual(config["data"]["config"]["repositories"][0]["path"], str(project))
        selected = self.reply("repo-select", "--repo", "octo/widgets")
        self.assertTrue(selected["ok"])
        opened = self.reply("open-project", "--repo", "octo/widgets")
        self.assertEqual(opened["code"], "invalid_path")

    def test_invalid_repo_path_and_missing_entries_are_domain_errors(self):
        cases = [
            (("repo-add", "--repo", "not-a-repo"), "invalid_repo"),
            (("repo-add", "--repo", "../repo"), "invalid_repo"),
            (("repo-add", "--repo", "ok/repo", "--path", "relative"), "invalid_path"),
            (("repo-add", "--repo", "ok/repo", "--path", str(self.root / "missing")), "invalid_path"),
            (("repo-select", "--repo", "ok/repo"), "not_found"),
            (("snapshot",), "no_repo"),
        ]
        for arguments, code in cases:
            with self.subTest(arguments=arguments):
                response = self.reply(*arguments)
                self.assertFalse(response["ok"])
                self.assertEqual(response["code"], code)
                self.assertFalse(response["retryable"])

    def test_invalid_config_is_visible_and_never_overwritten(self):
        config_file = self.home / ".config" / "omarchy-kanban" / "config.json"
        config_file.parent.mkdir(parents=True)
        invalid = '{"version":1,"activeRepo":"missing/repo","repositories":[]}'
        config_file.write_text(invalid, encoding="utf-8")
        for arguments in (("config",), ("repo-add", "--repo", "ok/repo")):
            with self.subTest(arguments=arguments):
                response = self.reply(*arguments)
                self.assertEqual(response["code"], "config_invalid")
                self.assertEqual(response["message"], f"{config_file} is invalid.")
                self.assertEqual(config_file.read_text(encoding="utf-8"), invalid)

    def test_stored_paths_must_be_absolute_and_canonical(self):
        config_file = self.home / ".config" / "omarchy-kanban" / "config.json"
        config_file.parent.mkdir(parents=True)
        paths = ["relative/project", str(self.root / "parent" / ".." / "project")]
        for path in paths:
            with self.subTest(path=path):
                config_file.write_text(json.dumps({
                    "version": 1,
                    "activeRepo": "octo/widgets",
                    "repositories": [{"repo": "octo/widgets", "path": path}],
                }), encoding="utf-8")
                response = self.reply("config")
                self.assertEqual(response["code"], "config_invalid")

    def test_snapshot_derives_lanes_checks_sorting_and_deduplicates_linked_issue(self):
        self.add_repo()
        response = self.reply("snapshot", FAKE_GH_FIXTURE=FIXTURES / "snapshot.json")
        self.assertTrue(response["ok"])
        data = response["data"]["snapshot"]
        self.assertEqual(data["repo"], "octo/widgets")
        self.assertRegex(data["fetchedAt"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(data["counts"], {"ready": 2, "working": 1, "review": 4, "blocked": 5, "merged": 1})
        self.assertEqual(data["truncated"], {"issues": False, "openPrs": False, "mergedPrs": False})
        cards = {card["id"]: card for card in data["items"]}
        self.assertNotIn("octo/widgets#issue:2", cards)
        self.assertEqual(cards["octo/widgets#pr:10"]["linkedIssues"], [2])
        self.assertEqual(cards["octo/widgets#pr:10"]["url"], "https://github.com/octo/widgets/pull/10")
        self.assertEqual(cards["octo/widgets#pr:10"]["checkState"], "pass")
        self.assertEqual(cards["octo/widgets#pr:11"]["lane"], "working")
        self.assertEqual(cards["octo/widgets#pr:12"]["checkState"], "fail")
        self.assertEqual(cards["octo/widgets#pr:12"]["lane"], "blocked")
        self.assertEqual(cards["octo/widgets#pr:12"]["blockedReason"], "lint failed")
        self.assertEqual(cards["octo/widgets#pr:13"]["checkState"], "pending")
        self.assertEqual(cards["octo/widgets#pr:14"]["checkState"], "unknown")
        self.assertEqual(cards["octo/widgets#pr:15"]["checkState"], "none")
        self.assertEqual(cards["octo/widgets#pr:16"]["reviewState"], "required")
        self.assertTrue(all(cards[f"octo/widgets#pr:{number}"]["lane"] == "review" for number in range(13, 17)))
        self.assertEqual(cards["octo/widgets#pr:17"]["blockedReason"], "changes requested")
        self.assertEqual(cards["octo/widgets#pr:18"]["blockedReason"], "merge conflict")
        self.assertEqual(cards["octo/widgets#pr:9"]["blockedReason"], "")
        self.assertEqual(cards["octo/widgets#pr:9"]["blockedBy"], [])
        self.assertEqual(cards["octo/widgets#pr:9"]["mergeState"], "unknown")
        self.assertEqual(cards["octo/widgets#issue:1"]["lane"], "blocked")
        self.assertEqual(cards["octo/widgets#issue:1"]["blockedReason"], "blocked by #21")
        self.assertEqual(cards["octo/widgets#issue:1"]["blockedBy"], [
            {"number": 21, "state": "open", "title": "Required API change"},
        ])
        self.assertEqual(cards["octo/widgets#issue:4"]["lane"], "ready")
        self.assertEqual(cards["octo/widgets#issue:4"]["blockedReason"], "")
        self.assertEqual(cards["octo/widgets#issue:3"]["lane"], "blocked")
        self.assertEqual(cards["octo/widgets#issue:3"]["blockedReason"], "")
        review_numbers = [card["number"] for card in data["items"] if card["lane"] == "review"]
        self.assertEqual(review_numbers, [16, 15, 14, 13])
        self.assertEqual(cards["octo/widgets#pr:9"]["lane"], "merged")
        invocations = [json.loads(line) for line in self.gh_log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(invocations), 3)
        queries = [next(argument for argument in args if argument.startswith("query=")) for args in invocations]
        self.assertIn("issues(first: 50", queries[0])
        self.assertIn("blockedBy(first: 10)", queries[0])
        self.assertIn("pullRequests(first: 30", queries[1])
        self.assertNotIn("blockedBy(first: 10)", queries[1])

    def test_list_limits_load_more_than_default_page_and_report_bounds(self):
        self.add_repo()
        data = self.reply("snapshot", FAKE_GH_FIXTURE=FIXTURES / "generated.json")["data"]["snapshot"]
        self.assertEqual(len([card for card in data["items"] if card["kind"] == "issue"]), 35)
        self.assertEqual(data["truncated"], {"issues": False, "openPrs": False, "mergedPrs": True})
        invocations = [json.loads(line) for line in self.gh_log.read_text(encoding="utf-8").splitlines()]
        queries = [next(argument for argument in args if argument.startswith("query=")) for args in invocations]
        self.assertEqual(len(queries), 3)
        self.assertIn("issues(first: 50", queries[0])
        self.assertIn("pullRequests(first: 30", queries[1])
        self.assertIn("states: MERGED", queries[2])

        bounded = self.reply("snapshot", FAKE_GH_FIXTURE=FIXTURES / "truncated.json")["data"]["snapshot"]
        self.assertEqual(len(bounded["items"]), 2030)
        self.assertEqual(bounded["truncated"], {"issues": True, "openPrs": True, "mergedPrs": True})

    def test_detail_has_bounded_clean_text_and_explicit_checks(self):
        self.add_repo()
        response = self.reply(
            "detail", "--repo", "octo/widgets", "--kind", "pr", "--number", "10",
            FAKE_GH_FIXTURE=FIXTURES / "detail.json", FAKE_LONG_DETAIL="1",
        )
        item = response["data"]["item"]
        self.assertEqual(len(item["title"]), 500)
        self.assertEqual(len(item["body"]), 20_000)
        self.assertNotIn("\x00", item["title"])
        self.assertNotIn("\x07", item["body"])
        self.assertEqual(item["checks"], [{"name": "test", "state": "pass"}])
        self.assertEqual(item["createdAt"], "2026-09-17T09:00:00Z")

        issue = self.reply(
            "detail", "--repo", "octo/widgets", "--kind", "issue", "--number", "1",
            FAKE_GH_FIXTURE=FIXTURES / "detail.json",
        )["data"]["item"]
        self.assertEqual(issue["checks"], [])
        self.assertEqual(issue["blockedReason"], "blocked by #21")
        self.assertEqual(issue["blockedBy"][1]["state"], "closed")

        merged = self.reply(
            "detail", "--repo", "octo/widgets", "--kind", "pr", "--number", "9",
            FAKE_GH_FIXTURE=FIXTURES / "detail.json",
        )["data"]["item"]
        self.assertEqual(merged["lane"], "merged")

    def test_command_deadlines_precede_qml_timeouts(self):
        with mock.patch.object(BACKEND_MODULE.time, "monotonic", return_value=100.0):
            with mock.patch.object(
                BACKEND_MODULE.subprocess,
                "run",
                side_effect=subprocess.TimeoutExpired(["gh"], 10),
            ) as run:
                with self.assertRaises(BACKEND_MODULE.DomainError) as raised:
                    BACKEND_MODULE.run_gh(["pr", "view"], 110.0, None)
        self.assertEqual(raised.exception.code, "offline")
        self.assertTrue(raised.exception.retryable)
        self.assertEqual(run.call_args.kwargs["timeout"], 10.0)

        deadlines = []

        def empty_page(arguments, deadline, token=None):
            deadlines.append(deadline)
            query = next(argument for argument in arguments if argument.startswith("query="))
            connection = "issues" if "issues(first:" in query else "pullRequests"
            return {"data": {"repository": {connection: {"nodes": [], "pageInfo": {
                "hasNextPage": False, "endCursor": None}}}}}

        with mock.patch.object(BACKEND_MODULE.time, "monotonic", return_value=200.0):
            with mock.patch.object(BACKEND_MODULE, "run_gh", side_effect=empty_page):
                BACKEND_MODULE.snapshot("octo/widgets", 240.0, None)
        self.assertEqual(deadlines, [240.0, 240.0, 240.0])
        self.assertLess(BACKEND_MODULE.SNAPSHOT_BUDGET_SECONDS, 45)
        self.assertLess(BACKEND_MODULE.COMMAND_BUDGET_SECONDS, 15)

        detail_data = json.loads((FIXTURES / "detail.json").read_text(encoding="utf-8"))["pr view 10"]
        with mock.patch.object(BACKEND_MODULE, "run_gh", return_value=detail_data) as request:
            BACKEND_MODULE.detail("octo/widgets", "pr", 10, 310.0, None)
        self.assertEqual(request.call_args.args[1], 310.0)
        self.assertIn("state", request.call_args.args[0][-1])

    def test_selected_access_shares_elapsed_request_budget(self):
        config = {
            "version": 1,
            "activeRepo": "octo/widgets",
            "repositories": [{"repo": "octo/widgets", "path": None}],
            "access": {"octo": "selected"},
        }

        for command, budget in (("snapshot", 40.0), ("detail", 10.0)):
            arguments = [command]
            if command == "detail":
                arguments += ["--repo", "octo/widgets", "--kind", "pr", "--number", "10"]

            def run_child(argv, **kwargs):
                if argv[0] == "secret-tool":
                    return subprocess.CompletedProcess(argv, 0, stdout="token\n", stderr="")
                raise subprocess.TimeoutExpired(argv, kwargs["timeout"])

            with self.subTest(command=command):
                with mock.patch.object(BACKEND_MODULE, "load_config", return_value=config):
                    with mock.patch.object(BACKEND_MODULE.time, "monotonic", side_effect=(100.0, 104.0, 107.0)):
                        with mock.patch.object(BACKEND_MODULE.subprocess, "run", side_effect=run_child) as run:
                            with self.assertRaises(BACKEND_MODULE.DomainError) as raised:
                                BACKEND_MODULE.execute(BACKEND_MODULE.parser().parse_args(arguments))
                self.assertEqual(raised.exception.code, "offline")
                self.assertEqual(run.call_args_list[0].kwargs["timeout"], budget - 4.0)
                self.assertEqual(run.call_args_list[1].kwargs["timeout"], budget - 7.0)

    def test_gh_failures_are_explicit_and_stale_safe(self):
        self.add_repo()
        successful = self.reply("snapshot", FAKE_GH_FIXTURE=FIXTURES / "empty.json")
        self.assertTrue(successful["ok"])
        config_before = (self.home / ".config" / "omarchy-kanban" / "config.json").read_bytes()
        cases = [
            ("authentication required; run gh auth login", "auth_required", False),
            ("could not resolve host: api.github.com", "offline", True),
            ("API rate limit exceeded", "rate_limited", True),
            ("HTTP 403 forbidden", "forbidden", False),
            ("unexpected gh failure", "gh_error", True),
        ]
        for message, code, retryable in cases:
            with self.subTest(code=code):
                failed = self.reply("snapshot", FAKE_GH_ERROR=message)
                self.assertEqual(failed["code"], code)
                self.assertEqual(failed["retryable"], retryable)
                self.assertNotIn("data", failed)
                self.assertNotIn("fetchedAt", failed)
        self.assertEqual((self.home / ".config" / "omarchy-kanban" / "config.json").read_bytes(), config_before)

    def test_graphql_rate_limit_uses_the_failed_graphql_response_reset_header(self):
        self.add_repo()
        response = self.reply(
            "snapshot", FAKE_GH_ERROR="API rate limit exceeded", FAKE_GH_RATE_RESET="1767225660",
        )
        self.assertEqual(response["code"], "rate_limited")
        self.assertEqual(response["retryAt"], "2026-01-01T00:01:00Z")

    def test_open_commands_use_only_validated_canonical_targets(self):
        project = self.root / "a project"
        project.mkdir()
        self.add_repo(path=project)
        opened = self.reply("open-item", "--repo", "octo/widgets", "--kind", "issue", "--number", "7")
        self.assertEqual(opened["data"], {"opened": True})
        self.reply("open-project", "--repo", "octo/widgets")
        targets = [json.loads(line) for line in self.open_log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(targets, [["https://github.com/octo/widgets/issues/7"], [str(project)]])

        invalid = self.reply("open-item", "--repo", "evil/../repo", "--kind", "issue", "--number", "7")
        self.assertEqual(invalid["code"], "invalid_repo")
        self.assertEqual(len(self.open_log.read_text(encoding="utf-8").splitlines()), 2)

    def test_open_merged_list_validates_repository_and_uses_canonical_target(self):
        self.add_repo()
        opened = self.reply("open-list", "--repo", "octo/widgets", "--kind", "merged")
        self.assertEqual(opened["data"], {"opened": True})
        targets = self.open_log.read_text(encoding="utf-8")
        self.assertEqual([json.loads(line) for line in targets.splitlines()],
                         [["https://github.com/octo/widgets/pulls?q=is%3Apr+is%3Amerged"]])
        missing = self.reply("open-list", "--repo", "octo/missing", "--kind", "merged")
        self.assertEqual(missing["code"], "not_found")
        self.assertEqual(self.open_log.read_text(encoding="utf-8"), targets)

    def test_selected_token_page_is_fixed_and_prefilled_without_repository_claims(self):
        response = self.reply("open-token-page", "--owner", "octo")
        self.assertEqual(response["data"], {"opened": True})
        target = json.loads(self.open_log.read_text(encoding="utf-8").splitlines()[-1])[0]
        parsed = urlparse(target)
        self.assertEqual(parsed.scheme + "://" + parsed.netloc + parsed.path,
                         "https://github.com/settings/personal-access-tokens/new")
        query = parse_qs(parsed.query)
        self.assertEqual(query["target_name"], ["octo"])
        self.assertEqual(query["issues"], ["read"])
        self.assertEqual(query["pull_requests"], ["read"])
        self.assertEqual(query["statuses"], ["read"])
        self.assertNotIn("repository", query)

    def test_terminal_actions_use_fixed_argv_and_configured_owner_case(self):
        self.add_repo(settle=False)
        self.reply("auth-set", "--owner", "Octo", "--mode", "selected")
        self.assertTrue(self.reply("gh-login")["ok"])
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline and not self.terminal_log.exists():
            time.sleep(0.01)
        self.assertTrue(self.reply("store-token", "--owner", "octo")["ok"])
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            if self.terminal_log.exists() and len(self.terminal_log.read_text(encoding="utf-8").splitlines()) == 2:
                break
            time.sleep(0.01)
        invocations = [json.loads(line) for line in self.terminal_log.read_text(encoding="utf-8").splitlines()]
        helper = ROOT / "bin" / "omarchy-kanban-store-token"
        self.assertEqual(invocations, [
            ["gh", "auth", "login", "--web", "--hostname", "github.com"],
            [str(helper), "Octo"],
        ])

    def test_missing_project_path_and_launcher_failure_are_explicit(self):
        self.add_repo()
        missing = self.reply("open-project", "--repo", "octo/widgets")
        self.assertEqual(missing["code"], "invalid_path")
        failed = self.reply(
            "open-item", "--repo", "octo/widgets", "--kind", "pr", "--number", "2",
            FAKE_OPEN_EXIT="1",
        )
        self.assertEqual(failed["code"], "backend_error")

    def test_malformed_arguments_exit_nonzero_without_json_reply(self):
        completed = self.run_backend("detail", "--repo", "octo/widgets", expect=2)
        self.assertEqual(completed.stdout, "")
        self.assertIn("required", completed.stderr)


if __name__ == "__main__":
    unittest.main()
