import json

from tests.backend_test_support import FIXTURES, BackendTestCase


class PendingAccessTest(BackendTestCase):

    def test_new_owner_pending_survives_reopen_without_gh_or_keyring_calls(self):
        added = self.reply("repo-add", "--repo", "octo/widgets")["data"]["config"]
        self.assertEqual(added["access"], {"octo": "pending"})
        config_file = self.home / ".config" / "omarchy-kanban" / "config.json"
        saved = config_file.read_bytes()

        reopened = self.reply("config")["data"]["config"]
        self.assertEqual(reopened["access"], {"octo": "pending"})
        self.assertEqual(config_file.read_bytes(), saved)

        for arguments in (
            ("snapshot",),
            ("detail", "--repo", "octo/widgets", "--kind", "pr", "--number", "1"),
            ("auth-status", "--owner", "octo"),
        ):
            with self.subTest(arguments=arguments):
                response = self.reply(*arguments)
                self.assertEqual(response["code"], "access_pending")
        self.assertFalse(self.gh_log.exists())
        self.assertFalse(self.secret_log.exists())

    def test_both_owner_choices_are_persisted_explicitly(self):
        self.reply("repo-add", "--repo", "octo/widgets")
        cli = self.reply("auth-set", "--owner", "octo", "--mode", "gh")["data"]["config"]
        self.assertEqual(cli["access"], {"octo": "gh"})
        self.assertTrue(self.reply("snapshot", FAKE_GH_FIXTURE=FIXTURES / "empty.json")["ok"])

        self.reply("repo-add", "--repo", "other/widgets")
        selected = self.reply(
            "auth-set", "--owner", "other", "--mode", "selected"
        )["data"]["config"]
        self.assertEqual(selected["access"], {"octo": "gh", "other": "selected"})
        response = self.reply(
            "snapshot", "--repo", "other/widgets", FAKE_SECRET_VALUE="restricted",
            FAKE_GH_FIXTURE=FIXTURES / "empty.json",
        )
        self.assertTrue(response["ok"])
        saved = json.loads(
            (self.home / ".config" / "omarchy-kanban" / "config.json").read_text(encoding="utf-8")
        )
        self.assertEqual(saved["access"], {"octo": "gh", "other": "selected"})
