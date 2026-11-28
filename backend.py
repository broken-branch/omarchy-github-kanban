#!/usr/bin/env python3
"""JSON command adapter between the Quickshell hosts and GitHub's gh CLI."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
from typing import Any
from urllib.parse import urlencode

from backend_cards import (
    BODY_LIMIT,
    canonical_url,
    checks,
    clean_text,
    issue_card,
    login,
    pr_card,
    required_string,
)
from backend_config import (
    DomainError,
    VERSION,
    config_invalid,
    configured_entry,
    load_config,
    validate_owner,
    validate_path,
    validate_repo,
    write_config,
)


ISSUE_LIMIT = 1_000
OPEN_PR_LIMIT = 1_000
MERGED_PR_LIMIT = 30
SNAPSHOT_BUDGET_SECONDS = 40
COMMAND_BUDGET_SECONDS = 10
TOKEN_PAGE = "https://github.com/settings/personal-access-tokens/new"

def rate_limit_retry_at(output: str) -> str | None:
    """Read GitHub's GraphQL reset header from an included failed response."""
    match = re.search(r"(?im)^x-ratelimit-reset:\s*(\d+)\s*$", output)
    if not match:
        return None
    try:
        return dt.datetime.fromtimestamp(int(match.group(1)), dt.timezone.utc).isoformat(
            timespec="seconds").replace("+00:00", "Z")
    except (OverflowError, OSError, ValueError):
        return None


def classify_gh_error(stderr: str, selected: bool, output: str = "") -> DomainError:
    text = (stderr + "\n" + output).lower()
    if any(term in text for term in ("authenticat", "not logged", "bad credentials", "http 401", "token expired")):
        if selected:
            return DomainError("credential_invalid", "The selected-repository credential was denied or has expired.")
        return DomainError("auth_required", "GitHub authentication is required.")
    if any(term in text for term in ("rate limit", "rate_limit", "secondary rate")):
        error = DomainError("rate_limited", "GitHub rate limit reached.", True)
        error.retry_at = rate_limit_retry_at(output)
        return error
    if any(term in text for term in ("could not resolve host", "network is unreachable", "connection refused", "connection timed out", "no such host", "offline")):
        return DomainError("offline", "GitHub request could not be completed.", True)
    if any(term in text for term in ("forbidden", "http 403", "resource not accessible")):
        return DomainError("forbidden", "GitHub denied access to this repository.")
    if any(term in text for term in ("not found", "could not resolve to a repository", "http 404")):
        return DomainError("not_found", "GitHub item or repository was not found.")
    return DomainError("gh_error", "GitHub request failed.", True)

def remaining_time(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise DomainError("offline", "GitHub request could not be completed.", True)
    return remaining

def keyring_token(owner: str, deadline: float) -> str:
    try:
        completed = subprocess.run(
            ["secret-tool", "lookup", "service", "github.com", "owner", owner],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=remaining_time(deadline),
        )
    except FileNotFoundError:
        raise DomainError("keyring_unavailable", "secret-tool is required for selected-repository access.") from None
    except (subprocess.TimeoutExpired, OSError):
        raise DomainError("keyring_unavailable", "The system keyring is unavailable.") from None
    if completed.returncode != 0:
        if completed.stderr.strip():
            raise DomainError("keyring_unavailable", "The system keyring is unavailable.")
        raise DomainError("credential_missing", f"No selected-repository credential is stored for {owner}.")
    token = completed.stdout.strip()
    if not token:
        raise DomainError("credential_missing", f"No selected-repository credential is stored for {owner}.")
    return token

def access_entry(config: dict[str, Any], owner: str) -> str | None:
    return next(
        (value for value in config.get("access", {}) if value.casefold() == owner.casefold()), None
    )

def configured_access(config: dict[str, Any], owner: str) -> tuple[str, str]:
    configured_owner = access_entry(config, owner)
    return (configured_owner, config["access"][configured_owner]) if configured_owner else (owner, "gh")

def require_resolved_access(mode: str) -> None:
    if mode == "pending":
        raise DomainError("access_pending", "Choose how Kanban should access this owner's repositories.")

def repo_token(config: dict[str, Any], repo: str, deadline: float) -> str | None:
    owner = repo.split("/", 1)[0]
    credential_owner, mode = configured_access(config, owner)
    require_resolved_access(mode)
    return keyring_token(credential_owner, deadline) if mode == "selected" else None

def parse_gh_json(output: str) -> Any:
    """Accept a JSON body optionally preceded by gh --include response headers."""
    body = output
    if body.startswith("HTTP/"):
        separator = "\r\n\r\n" if "\r\n\r\n" in body else "\n\n"
        if separator not in body:
            raise json.JSONDecodeError("missing response body", body, 0)
        body = body.split(separator, 1)[1]
    return json.loads(body)


def run_gh(arguments: list[str], deadline: float, token: str | None) -> Any:
    environment = os.environ.copy()
    environment["GH_HOST"] = "github.com"
    if token is not None:
        environment["GH_TOKEN"] = token
    try:
        completed = subprocess.run(
            ["gh", *arguments],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=remaining_time(deadline),
            env=environment,
        )
    except FileNotFoundError:
        raise DomainError("gh_unavailable", "GitHub CLI is unavailable.") from None
    except (subprocess.TimeoutExpired, OSError):
        raise DomainError("offline", "GitHub request could not be completed.", True) from None
    if completed.returncode != 0:
        error = classify_gh_error(completed.stderr, token is not None, completed.stdout)
        error.source_stderr = completed.stderr
        raise error
    try:
        return parse_gh_json(completed.stdout)
    except json.JSONDecodeError:
        raise DomainError("gh_error", "GitHub returned invalid data.", True) from None

def effective_account(deadline: float, token: str | None) -> str:
    value = run_gh(["api", "user", "--hostname", "github.com"], deadline, token)
    if not isinstance(value, dict):
        raise DomainError("gh_error", "GitHub returned invalid account data.", True)
    account = login(value.get("login"))
    if not account:
        raise DomainError("gh_error", "GitHub returned invalid account data.", True)
    return account

CARD_FIELDS = "number,title,author,labels,assignees,updatedAt"
ISSUE_FIELDS = CARD_FIELDS + ",blockedBy"
PR_FIELDS = CARD_FIELDS + ",isDraft,statusCheckRollup,reviewDecision,mergeStateStatus,closingIssuesReferences"
def graphql_query(collection: str, include_checks: bool) -> str:
    check_field = "" if not include_checks else """
      commits(last: 1) { nodes { commit { statusCheckRollup { contexts(first: 20) { nodes {
        __typename
        ... on CheckRun { name status conclusion }
        ... on StatusContext { context state }
      } } } } } }"""
    if collection == "issues":
        connection = "issues(first: 50, after: $cursor, states: OPEN, orderBy: {field: UPDATED_AT, direction: DESC})"
        nodes = """
          number title updatedAt author { login }
          labels(first: 10) { nodes { name } }
          assignees(first: 5) { nodes { login } }
          blockedBy(first: 10) { nodes { number state title } }"""
    else:
        state = "OPEN" if collection == "openPrs" else "MERGED"
        connection = f"pullRequests(first: 30, after: $cursor, states: {state}, orderBy: {{field: UPDATED_AT, direction: DESC}})"
        nodes = f"""
          number title updatedAt isDraft reviewDecision mergeStateStatus author {{ login }}
          labels(first: 10) {{ nodes {{ name }} }}
          assignees(first: 5) {{ nodes {{ login }} }}
          closingIssuesReferences(first: 10) {{ nodes {{ number }} }}
          {check_field}"""
    return f"""query($owner: String!, $name: String!, $cursor: String) {{
      repository(owner: $owner, name: $name) {{
        {connection} {{ nodes {{ {nodes} }} pageInfo {{ hasNextPage endCursor }} }}
      }}
      rateLimit {{ cost resetAt }}
    }}"""


def graph_nodes(raw: Any, collection: str) -> tuple[list[Any], dict[str, Any]]:
    if not isinstance(raw, dict) or not isinstance(raw.get("data"), dict):
        raise DomainError("gh_error", "GitHub returned invalid data.", True)
    errors = raw.get("errors", [])
    if errors:
        error = DomainError("gh_error", "GitHub request failed.", True)
        error.source_stderr = json.dumps(errors)
        raise error
    repository = raw["data"].get("repository")
    key = "issues" if collection == "issues" else "pullRequests"
    if not isinstance(repository, dict) or not isinstance(repository.get(key), dict):
        raise DomainError("gh_error", "GitHub returned invalid data.", True)
    connection = repository[key]
    nodes = connection.get("nodes")
    page_info = connection.get("pageInfo")
    if not isinstance(nodes, list) or not isinstance(page_info, dict):
        raise DomainError("gh_error", "GitHub returned invalid data.", True)
    return nodes, page_info


def normalize_graphql_node(raw: Any) -> Any:
    if not isinstance(raw, dict):
        return raw
    result = dict(raw)
    for key in ("labels", "assignees", "closingIssuesReferences", "blockedBy"):
        value = result.get(key)
        if isinstance(value, dict) and "nodes" in value:
            result[key] = value["nodes"]
    rollup = result.get("statusCheckRollup")
    if isinstance(rollup, dict):
        contexts = rollup.get("contexts")
        if isinstance(contexts, dict) and "nodes" in contexts:
            result["statusCheckRollup"] = contexts["nodes"]
    commits = result.pop("commits", None)
    if isinstance(commits, dict) and isinstance(commits.get("nodes"), list) and commits["nodes"]:
        commit = commits["nodes"][-1]
        rollup = commit.get("commit", {}).get("statusCheckRollup") if isinstance(commit, dict) else None
        contexts = rollup.get("contexts") if isinstance(rollup, dict) else None
        if isinstance(contexts, dict) and isinstance(contexts.get("nodes"), list):
            result["statusCheckRollup"] = contexts["nodes"]
    return result


def graphql_list(collection: str, repo: str, limit: int, deadline: float,
                 token: str | None, include_checks: bool) -> list[Any]:
    owner, name = repo.split("/", 1)
    result: list[Any] = []
    cursor = "null"
    while len(result) < limit:
        try:
            raw = run_gh([
                "api", "graphql", "--include", "-f", "query=" + graphql_query(collection, include_checks),
                "-F", "owner=" + owner, "-F", "name=" + name, "-F", "cursor=" + cursor,
            ], deadline, token)
            nodes, page_info = graph_nodes(raw, collection)
        except DomainError as error:
            if token is not None and include_checks and checks_permission_error(getattr(error, "source_stderr", "")):
                raise ChecksPermissionDenied from None
            raise
        result.extend(normalize_graphql_node(node) for node in nodes[:limit - len(result)])
        has_next = page_info.get("hasNextPage")
        next_cursor = page_info.get("endCursor")
        if not isinstance(has_next, bool) or (has_next and not isinstance(next_cursor, str)):
            raise DomainError("gh_error", "GitHub returned invalid page data.", True)
        if not has_next or len(result) >= limit:
            break
        cursor = next_cursor
    return result


class ChecksPermissionDenied(Exception):
    pass

def checks_permission_error(stderr: str) -> bool:
    text = stderr.lower()
    permission = any(term in text for term in ("resource not accessible", "forbidden", "permission"))
    field = any(term in text for term in ("statuscheckrollup", "status check rollup", "checks api", "check suites"))
    return permission and field

def gh_read(arguments: list[str], fields: str, deadline: float, token: str | None) -> Any:
    try:
        return run_gh([*arguments, "--json", fields], deadline, token)
    except DomainError as error:
        stderr = getattr(error, "source_stderr", "")
        if token is None or "statusCheckRollup" not in fields or not checks_permission_error(stderr):
            raise
        fallback_fields = ",".join(field for field in fields.split(",") if field != "statusCheckRollup")
        return run_gh([*arguments, "--json", fallback_fields], deadline, token)

def snapshot(repo: str, deadline: float, token: str | None) -> dict[str, Any]:
    try:
        raw_issues = graphql_list("issues", repo, ISSUE_LIMIT, deadline, token, True)
        raw_open_prs = graphql_list("openPrs", repo, OPEN_PR_LIMIT, deadline, token, True)
        raw_merged_prs = graphql_list("mergedPrs", repo, MERGED_PR_LIMIT, deadline, token, True)
    except ChecksPermissionDenied:
        raw_issues = graphql_list("issues", repo, ISSUE_LIMIT, deadline, token, False)
        raw_open_prs = graphql_list("openPrs", repo, OPEN_PR_LIMIT, deadline, token, False)
        raw_merged_prs = graphql_list("mergedPrs", repo, MERGED_PR_LIMIT, deadline, token, False)
    open_prs = [pr_card(repo, raw) for raw in raw_open_prs]
    linked = {number for card in open_prs for number in card["linkedIssues"]}
    issue_cards = [issue_card(repo, raw) for raw in raw_issues]
    items = [card for card in issue_cards if card["number"] not in linked]
    items.extend(open_prs)
    items.extend(pr_card(repo, raw, merged=True) for raw in raw_merged_prs)
    lane_order = {"ready": 0, "working": 1, "review": 2, "blocked": 3, "merged": 4}
    items.sort(key=lambda card: (lane_order[card["lane"]], _descending_timestamp(card["updatedAt"]), card["kind"], card["number"]))
    counts = {lane: 0 for lane in lane_order}
    for card in items:
        counts[card["lane"]] += 1
    return {
        "repo": repo,
        "fetchedAt": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "items": items,
        "counts": counts,
        "truncated": {
            "issues": len(raw_issues) >= ISSUE_LIMIT,
            "openPrs": len(raw_open_prs) >= OPEN_PR_LIMIT,
            "mergedPrs": len(raw_merged_prs) >= MERGED_PR_LIMIT,
        },
    }

def _descending_timestamp(value: str) -> tuple[int, ...]:
    # ISO-8601 timestamps sort lexically when normalized; invert code points for descending order.
    return tuple(-ord(char) for char in value)

def detail(repo: str, kind: str, number: int, deadline: float, token: str | None) -> dict[str, Any]:
    fields = ISSUE_FIELDS + ",body,createdAt" if kind == "issue" else PR_FIELDS + ",state,body,createdAt"
    raw = gh_read([kind, "view", str(number), "--repo", repo], fields, deadline, token)
    if not isinstance(raw, dict):
        raise DomainError("gh_error", "GitHub returned invalid item data.", True)
    if kind == "issue":
        card = issue_card(repo, raw)
    else:
        state = required_string(raw.get("state"), "state")
        card = pr_card(repo, raw, merged=state.upper() == "MERGED")
    card["body"] = clean_text(raw.get("body"), BODY_LIMIT, multiline=True)
    card["createdAt"] = required_string(raw.get("createdAt"), "createdAt")
    card["checks"] = [] if kind == "issue" else checks(raw.get("statusCheckRollup"))
    return card

def launch(target: str, message: str) -> None:
    try:
        completed = subprocess.run(["xdg-open", target], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        raise DomainError("backend_error", message) from None
    if completed.returncode != 0:
        raise DomainError("backend_error", message)

def launch_terminal(arguments: list[str]) -> None:
    try:
        subprocess.Popen(
            ["omarchy-launch-terminal", *arguments],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        raise DomainError("backend_error", "Could not open the Omarchy terminal.") from None

def selected_token_url(owner: str) -> str:
    query = urlencode({
        "name": "Kanban",
        "description": "Read issues, pull requests, and commit statuses in Kanban",
        "target_name": owner,
        "issues": "read",
        "pull_requests": "read",
        "statuses": "read",
    })
    return f"{TOKEN_PAGE}?{query}"

def positive_number(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("number must be a positive integer") from None
    if number < 1:
        raise argparse.ArgumentTypeError("number must be a positive integer")
    return number

def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(prog="backend.py")
    subparsers = result.add_subparsers(dest="command", required=True)
    subparsers.add_parser("config")
    add = subparsers.add_parser("repo-add")
    add.add_argument("--repo", required=True)
    add.add_argument("--path")
    select = subparsers.add_parser("repo-select")
    select.add_argument("--repo", required=True)
    remove = subparsers.add_parser("repo-remove")
    remove.add_argument("--repo", required=True)
    windows_set = subparsers.add_parser("windows-set")
    windows_set.add_argument("--repo", action="append", default=[])
    auth_set = subparsers.add_parser("auth-set")
    auth_set.add_argument("--owner", required=True)
    auth_set.add_argument("--mode", choices=("selected", "gh"), required=True)
    auth_status = subparsers.add_parser("auth-status")
    auth_status.add_argument("--owner", required=True)
    for command in ("open-token-page", "store-token"):
        action = subparsers.add_parser(command)
        action.add_argument("--owner", required=True)
    subparsers.add_parser("gh-login")
    snap = subparsers.add_parser("snapshot")
    snap.add_argument("--repo")
    for command in ("detail", "open-item"):
        item = subparsers.add_parser(command)
        item.add_argument("--repo", required=True)
        item.add_argument("--kind", choices=("issue", "pr"), required=True)
        item.add_argument("--number", required=True, type=positive_number)
    listing = subparsers.add_parser("open-list")
    listing.add_argument("--repo", required=True)
    listing.add_argument("--kind", choices=("merged",), required=True)
    project = subparsers.add_parser("open-project")
    project.add_argument("--repo", required=True)
    return result

def execute(args: argparse.Namespace) -> Any:
    config = load_config()
    if args.command == "config":
        return config
    if args.command == "repo-add":
        repo = validate_repo(args.repo)
        path = validate_path(args.path) if args.path is not None else None
        existing = next((entry for entry in config["repositories"] if entry["repo"] == repo), None)
        if existing is None:
            owner = repo.split("/", 1)[0]
            known_owner = any(
                entry["repo"].split("/", 1)[0].casefold() == owner.casefold()
                for entry in config["repositories"]
            )
            config["repositories"].append({"repo": repo, "path": path})
            config["activeRepo"] = repo
            configured_owner = access_entry(config, owner)
            if not known_owner and configured_owner is None:
                config.setdefault("access", {})[owner] = "pending"
        elif args.path is not None:
            existing["path"] = path
        write_config(config)
        return config
    if args.command == "repo-select":
        repo = configured_entry(config, args.repo)["repo"]
        config["activeRepo"] = repo
        write_config(config)
        return config
    if args.command == "repo-remove":
        repo = configured_entry(config, args.repo)["repo"]
        config["repositories"] = [entry for entry in config["repositories"] if entry["repo"] != repo]
        if "windows" in config:
            config["windows"] = [window_repo for window_repo in config["windows"] if window_repo != repo]
        if config["activeRepo"] == repo:
            config["activeRepo"] = config["repositories"][0]["repo"] if config["repositories"] else None
        write_config(config)
        return config
    if args.command == "windows-set":
        windows = [configured_entry(config, repo)["repo"] for repo in args.repo]
        if len({repo.casefold() for repo in windows}) != len(windows):
            raise config_invalid()
        config["windows"] = windows
        write_config(config)
        return config
    if args.command == "auth-set":
        owner = validate_owner(args.owner)
        access = config.setdefault("access", {})
        existing_owner = access_entry(config, owner)
        if existing_owner is not None and existing_owner != owner:
            del access[existing_owner]
        access[owner] = args.mode
        write_config(config)
        return config
    if args.command == "auth-status":
        owner = validate_owner(args.owner)
        credential_owner, mode = configured_access(config, owner)
        require_resolved_access(mode)
        credential = "environment" if os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") else "github_cli"
        deadline = time.monotonic() + COMMAND_BUDGET_SECONDS
        token = None
        if mode == "selected":
            token = keyring_token(credential_owner, deadline)
            credential = "available"
        account = effective_account(deadline, token)
        return {
            "host": "github.com", "owner": credential_owner, "mode": mode,
            "credential": credential, "account": account,
        }
    if args.command == "open-token-page":
        owner = validate_owner(args.owner)
        launch(selected_token_url(owner), "Could not open GitHub token creation.")
        return {"opened": True}
    if args.command == "store-token":
        owner = validate_owner(args.owner)
        credential_owner, _ = configured_access(config, owner)
        helper = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bin", "omarchy-kanban-store-token")
        launch_terminal([helper, credential_owner])
        return {"launched": True}
    if args.command == "gh-login":
        launch_terminal(["gh", "auth", "login", "--web", "--hostname", "github.com"])
        return {"launched": True}
    if args.command == "snapshot":
        if args.repo is None and config["activeRepo"] is None:
            raise DomainError("no_repo", "No repository is selected.")
        repo = configured_entry(config, args.repo or config["activeRepo"])["repo"]
        deadline = time.monotonic() + SNAPSHOT_BUDGET_SECONDS
        return snapshot(repo, deadline, repo_token(config, repo, deadline))
    if args.command == "detail":
        repo = configured_entry(config, args.repo)["repo"]
        deadline = time.monotonic() + COMMAND_BUDGET_SECONDS
        return detail(repo, args.kind, args.number, deadline, repo_token(config, repo, deadline))
    if args.command == "open-list":
        repo = configured_entry(config, args.repo)["repo"]
        launch(f"https://github.com/{repo}/pulls?q=is%3Apr+is%3Amerged", "Could not open the GitHub list.")
        return {"opened": True}
    if args.command == "open-item":
        repo = configured_entry(config, args.repo)["repo"]
        launch(canonical_url(repo, args.kind, args.number), "Could not open the GitHub item.")
        return {"opened": True}
    if args.command == "open-project":
        entry = configured_entry(config, args.repo)
        if entry["path"] is None:
            raise DomainError("invalid_path", "Repository has no project path.")
        path = validate_path(entry["path"])
        launch(path, "Could not open the project folder.")
        return {"opened": True}

def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        result = execute(args)
        data_key = {
            "config": "config",
            "repo-add": "config",
            "repo-select": "config",
            "repo-remove": "config",
            "windows-set": "config",
            "auth-set": "config",
            "auth-status": "auth",
            "snapshot": "snapshot",
            "detail": "item",
        }.get(args.command)
        data = {data_key: result} if data_key else result
        reply = {"version": VERSION, "ok": True, "command": args.command, "data": data}
    except DomainError as error:
        reply = {
            "version": VERSION, "ok": False, "command": args.command,
            "code": error.code, "message": error.message, "retryable": error.retryable,
        }
        if getattr(error, "retry_at", None):
            reply["retryAt"] = error.retry_at
    json.dump(reply, sys.stdout, ensure_ascii=False, separators=(",", ":"))
    sys.stdout.write("\n")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
