"""Acceptance runner only. Validate a single response before promoting a page.

The SEARCH/REPLACE markers follow https://aider.chat/docs/more/edit-formats.html
but no fuzzy edits or partial batches are allowed. No filesystem operations.
"""
import json
import re


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate patch field")
    return result


def _patches(reply):
    text = reply.strip()
    if text == "NO_CHANGE":
        return []
    # Keep replay support for older runs. Do not invent missing quotes or
    # reinterpret JavaScript backslashes in malformed model JSON.
    if text.startswith("{"):
        obj = json.loads(text, object_pairs_hook=_unique)
        if set(obj) != {"patches"} or type(obj["patches"]) is not list:
            raise ValueError("invalid patch envelope")
        return obj["patches"]
    parts = []
    lines = iter(text.split("\n"))

    def until(marker):
        body = []
        for line in lines:
            if line == marker:
                return "\n".join(body)
            if line in ("<<<<<<< SEARCH", "=======", ">>>>>>> REPLACE"):
                raise ValueError("unexpected delimiter")
            body.append(line)
        raise ValueError("unfinished patch")

    for line in lines:
        if not line.strip():
            continue
        if line != "<<<<<<< SEARCH":
            raise ValueError("expected SEARCH marker")
        parts.append({"old": until("======="), "new": until(">>>>>>> REPLACE")})
    if not parts:
        raise ValueError("empty repair")
    return parts


def candidate(original, reply, *, continuation, incomplete):
    """Return (proposed HTML, edit count). Reject the entire invalid batch."""
    if continuation:
        marker = "CONTINUE\n"
        if not reply.startswith(marker) or not reply[len(marker):].strip():
            raise ValueError("missing continuation")
        suffix = reply[len(marker):]
        if re.search(r"(?i)<!doctype\s+html|<html(?:\s|>)", suffix):
            raise ValueError("unexpected new document")
        html, count = original + suffix, 1
    else:
        changes = _patches(reply)
        if len(changes) > 12:
            raise ValueError("too many patches")
        html, count = original, len(changes)
        for change in changes:
            if type(change) is not dict or set(change) != {"old", "new"}:
                raise ValueError("invalid patch fields")
            old, new = change["old"], change["new"]
            if not isinstance(old, str) or not old.strip() or not isinstance(new, str) or old == new:
                raise ValueError("invalid or ineffective edit")
            start = html.find(old)
            if start < 0 or html.find(old, start + 1) >= 0:
                raise ValueError("original must match exactly once")
            html = html[:start] + new + html[start + len(old):]
            if len(html) > 8 * 1024 * 1024:
                raise ValueError("oversized candidate")
        if count and original == html:
            raise ValueError("no net change")
    if len(html.encode("utf8")) > 8 * 1024 * 1024 or not html.strip():
        raise ValueError("empty or oversized candidate")
    if not re.search(r"</html\s*>\s*$", html, re.I):
        raise ValueError("missing requested document terminator")
    reason = incomplete(html)
    if reason:
        raise ValueError(reason)
    return html, count


def regressions(before, after):
    """Check each assertion by name, never let a new pass mask a regression."""
    if not before or before.keys() != after.keys():
        return ["missing or extra viewport"]
    problems = []
    for width, old in before.items():
        new = after[width]

        def results(view):
            pairs = [(r["name"], r["passed"]) for r in view["checks"]]
            if not pairs or len(dict(pairs)) != len(pairs) or any(type(v) is not bool for _, v in pairs):
                raise ValueError("invalid assertion data")
            return dict(pairs)

        prior, current = results(old), results(new)
        if prior.keys() != current.keys():
            problems.append(f"{width} changed assertion set")
        problems.extend(f"{width} {key}" for key in prior if prior[key] and not current.get(key))
        if set(new["errors"]) - set(old["errors"]):
            problems.append(f"{width} new page error")
        if new["viewport"]["overflow"] > old["viewport"]["overflow"]:
            problems.append(f"{width} increased horizontal overflow")
    return problems


def recover(original, continuation, *, incomplete, probe, fix, verify):
    """Replay the continued page and at most one exact repair, without promotion.

    The runner owns the isolated browser, immutable observations and model call.
    Return the HTML only after the same checks and compliance pass. A rejected
    continuation never becomes the fallback for a failed patch.
    """
    history = []
    if not incomplete(original):
        raise ValueError("expected a truncated draft")
    draft = probe(original)
    if set(draft) != {"390", "1280"}:
        raise ValueError("expected both mobile and desktop probes")
    html, _ = candidate(original, continuation, continuation=True, incomplete=incomplete)
    for attempt in range(2):
        views = probe(html)
        problems = regressions(draft, views)
        if views.keys() != draft.keys():
            raise ValueError("missing viewport")
        for width, view in views.items():
            problems.extend(f"{width} {c['name']}" for c in view["checks"] if not c["passed"])
            problems.extend(f"{width} {e}" for e in view["errors"][:5])
            if view["viewport"]["overflow"] > 0:
                problems.append(f"{width} overflow")
        code = verify(html)
        history.append(dict(attempt=attempt, problems=list(dict.fromkeys(problems)), verify=code))
        if type(code) is not int or code not in (0, 1):
            return None, history
        if not problems and code == 0:
            return html, history
        if attempt == 0:
            reply = fix(html, history[-1].copy())
            try:
                html, edits = candidate(html, reply, continuation=False, incomplete=incomplete)
                if not edits:
                    raise ValueError("empty repair")
            except ValueError as exc:
                history.append(dict(attempt=1, rejected=str(exc)))
                break
    return None, history

