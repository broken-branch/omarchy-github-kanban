#!/usr/bin/env python3
"""Controlled backend for the plugin and standalone probes."""
import json
import os
import datetime as dt
from pathlib import Path
import sys
import time


ONE = "fixture/one"
TWO = "fixture/two"
THREE = "alternate/three"


def card(repo, number, title):
    return {
        "id": f"{repo}#issue:{number}", "repo": repo, "kind": "issue",
        "number": number, "title": title, "url": f"https://example.test/{repo}/{number}",
        "lane": "ready", "isDraft": False, "checkState": "none",
        "checksAvailable": True, "reviewState": "none", "mergeState": "unknown",
        "author": "fixture", "labels": [], "assignees": [],
        "updatedAt": "2026-01-01T00:00:00Z", "linkedIssues": [],
        "blockedBy": [], "blockedReason": "",
    }


def snapshot(repo, items):
    return {
        "repo": repo, "fetchedAt": "2026-01-01T00:00:00Z", "items": items,
        "counts": {"ready": len(items), "working": 0, "review": 0, "blocked": 0, "merged": 0},
        "truncated": {"issues": False, "openPrs": False, "mergedPrs": False},
    }


ONE_SNAPSHOT = snapshot(ONE, [card(ONE, 1, "Older repository card")])
TWO_SNAPSHOT = snapshot(TWO, [card(TWO, 1, "Detail A"), card(TWO, 2, "Detail B"), card(TWO, 99, "Hanging detail")])
THREE_SNAPSHOT = snapshot(THREE, [card(THREE, 1, "Surviving repository card")])


def state_path(name):
    return Path(os.environ[f"KANBAN_PROBE_{name}"])


def trace(command, arguments):
    with state_path("TRACE").open("a", encoding="utf-8") as output:
        output.write(json.dumps([command, arguments]) + "\n")


def reply(command, data=None, code=None, message=None, retry_at=None):
    payload = {"version": 1, "ok": code is None, "command": command}
    if code is None:
        payload["data"] = data
    else:
        payload.update(code=code, message=message, retryable=False)
        if retry_at:
            payload["retryAt"] = retry_at
    print(json.dumps(payload), flush=True)


def config(repo):
    repositories = [{"repo": ONE, "path": None}, {"repo": TWO, "path": None}]
    if state_path("THREE").exists():
        repositories.append({"repo": THREE, "path": None})
    value = {
        "version": 1, "activeRepo": repo,
        "repositories": repositories,
        "access": {"fixture": "gh"},
    }
    windows = state_path("WINDOWS")
    if windows.exists():
        value["windows"] = json.loads(windows.read_text(encoding="utf-8"))
    return value


command = sys.argv[1] if len(sys.argv) > 1 else ""
arguments = sys.argv[2:]
trace(command, arguments)
if command == "config":
    calls = state_path("CONFIG_CALLS")
    count = int(calls.read_text(encoding="utf-8")) if calls.exists() else 0
    calls.write_text(str(count + 1), encoding="utf-8")
    if count == 0:
        reply(command, code="config_invalid", message="Fixture config failed")
    else:
        reply(command, {"config": config(ONE)})
elif command == "repo-select":
    repositories = {entry["repo"] for entry in config(ONE)["repositories"]}
    if len(arguments) != 2 or arguments[0] != "--repo" or arguments[1] not in repositories:
        reply(command, code="backend_error", message="Fixture repo-select arguments invalid")
    else:
        reply(command, {"config": config(arguments[1])})
elif command == "windows-set":
    repos = [arguments[index + 1] for index, argument in enumerate(arguments) if argument == "--repo"]
    if state_path("WINDOWS_DELAY").exists():
        time.sleep(1)
    if state_path("WINDOWS_FAIL").exists():
        reply(command, code="backend_error", message="Fixture windows-set failed")
    else:
        state_path("WINDOWS").write_text(json.dumps(repos), encoding="utf-8")
        reply(command, {"config": config(ONE)})
elif command == "snapshot":
    repo = arguments[arguments.index("--repo") + 1]
    time.sleep(1)
    if state_path("RATE").exists():
        retry_at = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=1)).isoformat(
            timespec="seconds").replace("+00:00", "Z")
        reply(command, code="rate_limited", message="GitHub rate limit reached.", retry_at=retry_at)
        raise SystemExit(0)
    snapshots = {ONE: ONE_SNAPSHOT, TWO: TWO_SNAPSHOT, THREE: THREE_SNAPSHOT}
    reply(command, {"snapshot": snapshots[repo]})
elif command == "detail":
    number = int(arguments[arguments.index("--number") + 1])
    if number in (1, 2):
        time.sleep(1)
    elif number == 99:
        state_path("CHILD").write_text(str(os.getpid()), encoding="utf-8")
        time.sleep(60)
    item = TWO_SNAPSHOT["items"][1 if number == 2 else 0]
    item = dict(item, body=f"Fixture detail {number}", createdAt="2026-01-01T00:00:00Z", checks=[])
    reply(command, {"item": item})
elif command in ("open-token-page", "open-item", "open-list", "open-project"):
    reply(command, {"opened": True})
elif command in ("store-token", "gh-login"):
    reply(command, {"launched": True})
else:
    reply(command, code="backend_error", message="Fixture command unsupported")
