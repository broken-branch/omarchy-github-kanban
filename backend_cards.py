"""Shape validated GitHub issue and pull request data into board cards."""

from __future__ import annotations

from typing import Any

from backend_config import DomainError


TITLE_LIMIT = 500
BODY_LIMIT = 20_000
FAIL_CHECKS = {"FAILURE", "ERROR", "TIMED_OUT", "CANCELLED", "ACTION_REQUIRED", "STARTUP_FAILURE", "STALE"}
PENDING_CHECKS = {"EXPECTED", "PENDING", "QUEUED", "IN_PROGRESS", "WAITING", "REQUESTED"}
PASS_CHECKS = {"SUCCESS", "NEUTRAL", "SKIPPED"}


def clean_text(value: Any, limit: int, multiline: bool = False) -> str:
    if not isinstance(value, str):
        value = "" if value is None else str(value)
    allowed = {"\n", "\t"} if multiline else set()
    cleaned = "".join(
        char for char in value
        if char in allowed or (ord(char) >= 32 and ord(char) != 127 and not 128 <= ord(char) <= 159)
    )
    return cleaned[:limit]


def required_string(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value:
        raise DomainError("gh_error", f"GitHub returned an invalid {field}.", True)
    return value


def item_number(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise DomainError("gh_error", "GitHub returned an invalid item number.", True)
    return value


def login(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, dict):
        value = value.get("login")
    if value is None:
        return None
    return clean_text(value, 200)


def names(values: Any, key: str) -> list[str]:
    if values is None:
        return []
    if not isinstance(values, list):
        raise DomainError("gh_error", "GitHub returned invalid list data.", True)
    result = []
    for value in values:
        if not isinstance(value, dict) or not isinstance(value.get(key), str):
            raise DomainError("gh_error", "GitHub returned invalid list data.", True)
        result.append(clean_text(value[key], 200))
    return result


def one_check(check: Any) -> tuple[str, str]:
    if not isinstance(check, dict):
        return ("", "unknown")
    name = clean_text(check.get("name", check.get("context", "")), 500)
    status = str(check.get("status") or "").upper()
    conclusion = str(check.get("conclusion") or check.get("state") or "").upper()
    if conclusion in FAIL_CHECKS:
        state = "fail"
    elif status in PENDING_CHECKS or conclusion in PENDING_CHECKS:
        state = "pending"
    elif conclusion in PASS_CHECKS:
        state = "pass"
    else:
        state = "unknown"
    return (name, state)


def checks(value: Any) -> list[dict[str, str]]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise DomainError("gh_error", "GitHub returned invalid check data.", True)
    return [{"name": name, "state": state} for name, state in map(one_check, value)]


def aggregate_check_state(check_list: list[dict[str, str]]) -> str:
    states = {entry["state"] for entry in check_list}
    for state in ("fail", "pending", "unknown", "pass"):
        if state in states:
            return state
    return "none"


def review_state(value: Any) -> str:
    if value is None or value == "":
        return "none"
    return {
        "APPROVED": "approved",
        "REVIEW_REQUIRED": "required",
        "CHANGES_REQUESTED": "changes_requested",
    }.get(str(value).upper(), "unknown")


def issue_lane(labels: list[str], blocked_by: list[dict[str, Any]]) -> str:
    lowered = {value.casefold() for value in labels}
    has_open_blocker = any(blocker["state"] == "open" for blocker in blocked_by)
    return "blocked" if has_open_blocker or lowered & {"blocked", "status:blocked"} else "ready"


def pr_lane(merged: bool, draft: bool, check: str, review: str, merge: str) -> str:
    if merged:
        return "merged"
    if draft:
        return "working"
    if check == "fail" or review == "changes_requested" or merge == "dirty":
        return "blocked"
    if check == "pass" and review in {"approved", "none"} and merge == "clean":
        return "ready"
    return "review"


def canonical_url(repo: str, kind: str, number: int) -> str:
    segment = "issues" if kind == "issue" else "pull"
    return f"https://github.com/{repo}/{segment}/{number}"


def blockers(value: Any) -> list[dict[str, Any]]:
    if value is None:
        return []
    if isinstance(value, dict):
        value = value.get("nodes")
    if not isinstance(value, list):
        raise DomainError("gh_error", "GitHub returned invalid dependency data.", True)
    result = []
    for entry in value[:10]:
        if not isinstance(entry, dict):
            raise DomainError("gh_error", "GitHub returned invalid dependency data.", True)
        state = str(entry.get("state") or "").lower()
        if state not in {"open", "closed"}:
            raise DomainError("gh_error", "GitHub returned invalid dependency data.", True)
        result.append({
            "number": item_number(entry.get("number")),
            "state": state,
            "title": clean_text(entry.get("title"), TITLE_LIMIT),
        })
    return result


def issue_card(repo: str, raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise DomainError("gh_error", "GitHub returned invalid issue data.", True)
    number = item_number(raw.get("number"))
    labels = names(raw.get("labels"), "name")
    blocked_by = blockers(raw.get("blockedBy"))
    open_numbers = [f"#{blocker['number']}" for blocker in blocked_by if blocker["state"] == "open"]
    return {
        "id": f"{repo}#issue:{number}", "repo": repo, "kind": "issue", "number": number,
        "title": clean_text(raw.get("title"), TITLE_LIMIT), "url": canonical_url(repo, "issue", number),
        "lane": issue_lane(labels, blocked_by), "isDraft": False, "checkState": "none",
        "checksAvailable": True, "reviewState": "none", "mergeState": "unknown",
        "author": login(raw.get("author")), "labels": labels,
        "assignees": names(raw.get("assignees"), "login"),
        "updatedAt": required_string(raw.get("updatedAt"), "updatedAt"), "linkedIssues": [],
        "blockedBy": blocked_by,
        "blockedReason": "blocked by " + ", ".join(open_numbers) if open_numbers else "",
    }


def linked_issues(value: Any) -> list[int]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise DomainError("gh_error", "GitHub returned invalid linked issue data.", True)
    result = []
    for entry in value:
        if not isinstance(entry, dict):
            raise DomainError("gh_error", "GitHub returned invalid linked issue data.", True)
        result.append(item_number(entry.get("number")))
    return sorted(set(result))


def pr_card(repo: str, raw: Any, merged: bool = False) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise DomainError("gh_error", "GitHub returned invalid pull request data.", True)
    number = item_number(raw.get("number"))
    check_list = checks(raw.get("statusCheckRollup"))
    check = aggregate_check_state(check_list) if "statusCheckRollup" in raw else "unknown"
    review = review_state(raw.get("reviewDecision"))
    merge = {"CLEAN": "clean", "DIRTY": "dirty", "BLOCKED": "blocked"}.get(
        str(raw.get("mergeStateStatus") or "").upper(), "unknown")
    draft = bool(raw.get("isDraft", False))
    blocked_reason = ""
    if not merged and not draft:
        failed_checks = [entry for entry in check_list if entry["state"] == "fail"]
        if check == "fail":
            blocked_reason = (
                failed_checks[0]["name"] + " failed"
                if len(failed_checks) == 1 and failed_checks[0]["name"] else "checks failed"
            )
        elif review == "changes_requested":
            blocked_reason = "changes requested"
        elif merge == "dirty":
            blocked_reason = "merge conflict"
    return {
        "id": f"{repo}#pr:{number}", "repo": repo, "kind": "pr", "number": number,
        "title": clean_text(raw.get("title"), TITLE_LIMIT), "url": canonical_url(repo, "pr", number),
        "lane": pr_lane(merged, draft, check, review, merge), "isDraft": draft,
        "checkState": check, "checksAvailable": "statusCheckRollup" in raw,
        "reviewState": review, "mergeState": merge,
        "author": login(raw.get("author")), "labels": names(raw.get("labels"), "name"),
        "assignees": names(raw.get("assignees"), "login"),
        "updatedAt": required_string(raw.get("updatedAt"), "updatedAt"),
        "linkedIssues": linked_issues(raw.get("closingIssuesReferences")),
        "blockedBy": [], "blockedReason": blocked_reason,
    }
