"""Offline browser review worker invoked by design.py review.

Direct use: review.py --help. Normal entry is
``design.py review <plan.json|file.html>``; the worker itself takes
<source> <chromium-executable> <previous-report|""> <baseline|"">.
Pixel-diff against a baseline only marks findings "review"
(needs a human look); it never counts as an error by itself.
"""
import sys

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if len(sys.argv) == 2 and sys.argv[1] in ("--help", "-h"):
    print(__doc__)
    sys.exit(0)

import asyncio
import hashlib
import os
import html
import io
import json
import mimetypes
from collections import Counter
from pathlib import Path
import re
import stat
import tempfile
from urllib.parse import quote, unquote, urlsplit

def _load_sibling(name):
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        name, str(Path(__file__).with_name(name + ".py")))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_shared = _load_sibling("_shared")
_aesthetics = _load_sibling("aesthetics")

_missing = []
try:
    from PIL import Image, ImageChops
except ImportError:
    _missing.append("Pillow")
try:
    from playwright.async_api import async_playwright, expect, Error as BrowserError
except ImportError:
    _missing.append("playwright")
if _missing:
    print("Review dependencies missing: " + ", ".join(_missing) +
          ". Create the review runtime venv and install "
          "scripts/review-requirements.txt into it (exact commands in "
          "references/review-guide.md Setup). The plan was not "
          "checked; verify/screenshot work without these.",
          file=sys.stderr)
    sys.exit(2)

PROBE = Path(__file__).with_name("review_probe.js").read_text("utf8")
ORIGIN = "https://review.invalid"
MAX_IMAGE = 6_000_000
ACTIONS = {"click", "hover", "fill", "press", "select", "check", "uncheck", "expect"}
CHECKS = {"text", "value", "visible", "enabled", "checked", "focused", "attribute"}
SCHEMA = 1


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def string(value):
    return isinstance(value, str) and 0 < len(value.strip()) <= 512 and not re.search(r"[\x00-\x1f]", value)


def unique_keys(entries):
    result = dict(entries)
    require(len(result) == len(entries), "Duplicate JSON property")
    return result


def read(path, limit=8 * 1024 * 1024):
    require(stat.S_ISREG(path.stat().st_mode), "Expected a regular file")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, f"File exceeds {limit} bytes")
    return data


class ReviewInputs:
    """Bounded, per-run source snapshot. Evidence and baselines never use it."""
    def __init__(self, limit=32 * 1024 * 1024):
        self.remaining = limit
        self.assets = {}
        self.hashes = {}

    def load(self, path):
        if path in self.assets:
            return self.assets[path]
        data = read(path)
        sha = digest(data)
        require(self.hashes.setdefault(path, sha) == sha, "Source changed during review")
        if len(data) <= self.remaining and len(self.assets) < 256:
            self.assets[path] = data
            self.remaining -= len(data)
        return data

    def verify(self):
        # Read again from disk before accepting, including same-size changes
        # with unchanged mtime. Do not let an old snapshot certify a new file.
        self.assets.clear()
        for path, sha in self.hashes.items():
            require(path.resolve(strict=True) == path and digest(read(path)) == sha,
                    f"Source changed during review: {path.name}")


def local(root, name, suffixes):
    require(string(name) and not Path(name).anchor and ":" not in name and
            ".." not in Path(name).parts, "Use project-relative paths without traversal")
    path = (root / name).resolve(strict=True)
    require(path.is_relative_to(root) and path.suffix.lower() in suffixes and
            not any(part.startswith(".") for part in path.relative_to(root).parts),
            "Path escapes the project, is hidden or has a disallowed type")
    return path


def validate_step(step):
    require(isinstance(step, dict) and len(ACTIONS.intersection(step)) == 1, "Expected one action per step")
    op = next(iter(ACTIONS.intersection(step)))
    require(string(step[op]), "Missing selector or key")
    keys = {op}
    if op == "click" and "feedbackMs" in step:
        keys.add("feedbackMs")
        require(type(step["feedbackMs"]) is int and 16 <= step["feedbackMs"] <= 2000,
                "feedbackMs must be 16–2000")
    if op == "press":
        require(step[op] in ("Tab", "Shift+Tab", "Escape", "Enter", "Space", "ArrowDown",
                             "ArrowUp", "ArrowLeft", "ArrowRight", "Home", "End"), "Unsupported key")
    if op == "expect":
        require(len(CHECKS.intersection(step)) == 1, "Expected one assertion")
        check = next(iter(CHECKS.intersection(step)))
        keys.add(check)
        value = step[check]
        if check == "attribute":
            require(isinstance(value, list) and len(value) == 2 and all(map(string, value)), "Use [name, value]")
        elif check in ("text", "value"):
            require(isinstance(value, str) and len(value) <= 512 and (value or check == "value"),
                    "Expected a string assertion")
        else:
            require(type(value) is bool, "Expected a boolean assertion")
    if op in ("fill", "select"):
        keys.add("value")
        require(isinstance(step.get("value"), str) and len(step["value"]) <= 512, "Missing or long value")
    require(set(step) == keys, "Unexpected step property")


def parse_plan(source, inputs=None):
    root = source.parent
    if source.suffix.lower() in (".html", ".htm"):
        plan = {"pages": [{"path": source.name}]}
    else:
        require(source.suffix.lower() == ".json", "Expected .json or .html")
        plan = json.loads(read(source, 131072).decode("utf-8-sig"), object_pairs_hook=unique_keys)
    require(isinstance(plan, dict) and set(plan) <= {"pages", "components", "master", "tokens", "widths", "theme", "recovery"},
            "Invalid review plan fields")
    require(type(plan.get("recovery", False)) is bool, "Expected boolean recovery")
    require(plan.setdefault("theme", "light") in ("light", "dark"), "Expected light or dark theme")
    pages = plan.get("pages")
    require(isinstance(pages, list) and 1 <= len(pages) <= 12, "Provide 1–12 pages")
    widths = plan.setdefault("widths", [390, 768, 1280])
    require(isinstance(widths, list) and 1 <= len(widths) <= 5 and
            all(type(w) is int and 320 <= w <= 1920 for w in widths) and len(set(widths)) == len(widths),
            "Use 1–5 distinct integer widths between 320 and 1920")
    for key in ("components", "tokens"):
        field = plan.setdefault(key, {})
        require(isinstance(field, dict) and len(field) <= 64 and
                all(string(k) and string(v) for k, v in field.items()), f"Invalid {key}")
    if "master" in plan:
        master_path = local(root, plan["master"], {".md"})
        master = read(master_path, 1048576).decode("utf8")
        if inputs:
            inputs.hashes[master_path] = digest(master.encode("utf8"))
        direction = re.search(r"(?m)^- \*\*Direction:\*\* (.+)$", master)
        if direction:
            plan["direction"] = direction[1].strip()[:220]
        pairs = re.findall(r"\|\s*\x60(#[0-9a-fA-F]{6})\x60\s*\|\s*\x60(--color-[\w-]+)\x60\s*\|", master)
        require(pairs, "No palette variables in MASTER.md")
        for color, key in pairs:
            plan["tokens"].setdefault(key, color)
    require(all(re.fullmatch(r"--[\w-]+", k) for k in plan["tokens"]), "Expected CSS variable names")
    paths = set()
    steps_total = 0
    for item in pages:
        require(isinstance(item, dict) and set(item) <= {"path", "flows", "group", "primary"}, "Invalid page fields")
        if "primary" in item:
            require(string(item["primary"]), "Expected a primary task CSS selector")
        path = local(root, item.get("path"), {".html", ".htm"})
        require(path not in paths, "Duplicate page")
        paths.add(path)
        content = inputs.load(path) if inputs else read(path)
        require(content.strip(), "Empty source page")
        reason = _shared.incomplete_html(content.decode("utf-8-sig", errors="replace"))
        require(not reason, f"{item['path']}: {reason}. Restore source and rerun.")
        require(string(item.setdefault("group", "default")), "Invalid comparison group")
        flows = item.setdefault("flows", [])
        require(isinstance(flows, list) and len(flows) <= 10, "Invalid flows")
        names = set()
        for flow in flows:
            require(isinstance(flow, dict) and set(flow) == {"name", "steps"} and
                    string(flow["name"]) and flow["name"] not in names, "Provide unique named flows")
            names.add(flow["name"])
            steps = flow["steps"]
            require(isinstance(steps, list) and 2 <= len(steps) <= 40, "Use 2–40 steps per flow")
            for step in steps:
                validate_step(step)
            require("expect" in steps[-1] and any("expect" not in step for step in steps),
                    "Each flow must perform an action and end with an assertion")
            steps_total += len(steps)
    require(steps_total * len(widths) <= 300 and len(widths) * len(paths) <= 36,
            "Split the review into smaller plans")
    if plan.get("recovery"):
        require({390, 1280} <= set(widths) and all(item["flows"] for item in pages),
                "Recovery requires 390 and 1280 widths and an asserted flow on each page")
    return plan


def reference(value):
    if re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        return "rgb(" + ", ".join(map(str, bytes.fromhex(value[1:]))) + ")"
    return value


def prior(path, signature, plan, baseline=False):
    path = Path(path).resolve(strict=True)
    report = json.loads(read(path).decode("utf8"), object_pairs_hook=unique_keys)
    require(isinstance(report, dict) and report.get("schema") == SCHEMA and
            report.get("plan") == signature and report.get("status") in ("pass", "issues", "review"),
            "Comparison requires a complete report from the same plan")
    expected = [f"p{n}-{w}" for n, _ in enumerate(plan["pages"], 1) for w in plan["widths"]]
    states = [f"p{n}-{w}-flow{i}" for n, p in enumerate(plan["pages"], 1)
              for w in plan["widths"] for i, _ in enumerate(p["flows"], 1)]
    require([v["key"] for v in report["views"]] == expected and
            [f["key"] for f in report["flows"]] == states and isinstance(report["issues"], list),
            "Incomplete prior evidence")
    for view in report["views"] + report["flows"]:
        require(view["image"] == view["key"] + ".png", "Unexpected evidence filename")
        data = read(local(path.parent, view["image"], {".png"}), 25000000)
        require(digest(data) == view["sha256"], "Prior screenshot changed")
    if baseline:
        require(report["status"] == "pass" and not report["issues"], "Use a reviewed passing baseline")
    if baseline:
        return path.parent, {v["key"]: v for v in report["views"] + report["flows"]}
    return path.parent, report


def delta(image, baseline, key, sha):
    directory, index = baseline
    saved = index.get(key)
    require(saved, "Missing baseline viewport")
    # Recheck at point of use in case the file changed after preflight.
    data = read(local(directory, saved["image"], {".png"}), 25000000)
    require(digest(data) == saved["sha256"], "Baseline screenshot changed")
    # Equal encoded bytes imply equal pixels. Different encodings still
    # take the full visual diff, even if the dimensions are identical.
    if saved["sha256"] == sha:
        return None
    old = Image.open(io.BytesIO(data))
    require(old.width * old.height <= MAX_IMAGE, "Oversized baseline")
    if image.size != old.size:
        return {"dimensions": list(image.size), "baseline": list(old.size)}
    diff = ImageChops.difference(old.convert("RGB"), image)
    r, g, b = diff.split()
    mask = ImageChops.lighter(r, ImageChops.lighter(g, b)).point(lambda x: 255 if x > 24 else 0)
    ratio = mask.histogram()[255] / (image.width * image.height)
    # Small local regressions disappear in a full-page average. Also test
    # coverage in roughly 48px tiles, including partial edge tiles.
    tiles = mask.resize((max(1,image.width//48), max(1,image.height//48)), Image.Resampling.BOX)
    peak = tiles.getextrema()[1]/255
    if ratio > .005 or peak > .20:
        return {"changed_percent": round(ratio * 100, 2), "bounds": mask.getbbox(),
                "peak_tile_percent": round(peak * 100, 2)}
    return None


def luminance(rgb):
    values = [c / 255 for c in rgb]
    linear = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in values]
    return sum(a*b for a, b in zip(linear, (.2126, .7152, .0722)))


def inspect_pixels(image, samples, issue):
    """Only score text rectangles whose pixels have one dominant background."""
    checked = 0
    for sample in samples:
        x, y, w, h = sample["box"]
        if x < 0 or y < 0 or x+w > image.width or y+h > image.height or w*h > 300000:
            continue
        region = image.crop((x,y,x+w,y+h))
        counts = region.getcolors(4096)
        if not counts:
            continue
        count, bg = max(counts)
        if count < w*h*.55:
            continue
        fg = sample["color"]
        # Ignore occluded text when the expected ink is absent and the
        # background is not itself indistinguishable from that ink.
        if not any(max(abs(a-b) for a, b in zip(pixel, fg)) <= 10 for _, pixel in counts):
            continue
        checked += 1
        lo, hi = sorted([luminance(bg), luminance(fg)])
        ratio = (hi+.05)/(lo+.05)
        if ratio < sample["required"]:
            issue("text-contrast", sample["target"], {"ratio":round(ratio, 2), "ink":fg, "surface":bg},
                  sample["required"], "Increase text contrast on the measured surface.", box=sample["box"])
    return checked


async def timed_click(page, loc, limit):
    # Measure in the page's clock, excluding driver/IPC latency. Only changes
    # observable on the target or a live status region count as feedback.
    await loc.scroll_into_view_if_needed()
    await loc.hover()
    await page.wait_for_timeout(320)
    await loc.evaluate("""button => {
      const sample = () => {
        const s = getComputedStyle(button);
        const statuses = [...document.querySelectorAll('[role=status],[aria-live],[role=alert]')]
          .filter(e=>e.getClientRects().length).map(e=>e.innerText).join('|');
        return [button.isConnected, button.innerText, button.disabled, s.opacity, s.color, s.backgroundColor,
                s.transform, s.filter, s.boxShadow, statuses].join('::');
      };
      window.__leanFeedback = null;
      const before = sample();
      button.addEventListener('pointerdown', () => {
        const start = performance.now();
        const poll = () => {
          const elapsed = performance.now()-start;
          if (sample() !== before) window.__leanFeedback = Math.round(elapsed);
          else if (elapsed < 2200) requestAnimationFrame(poll);
        };
        requestAnimationFrame(poll);
      }, {once:true,capture:true});
    }""")
    await loc.click(delay=80)
    await page.wait_for_function("() => Number.isFinite(window.__leanFeedback)", timeout=limit+400)
    measured = await page.evaluate("window.__leanFeedback")
    if measured > limit:
        raise AssertionError(f"First feedback {measured}ms exceeds {limit}ms")
    return measured


async def action(page, step):
    op = next(iter(ACTIONS.intersection(step)))
    if op == "press":
        await page.keyboard.press(step[op])
        return
    loc = page.locator(step[op])
    if "feedbackMs" in step:
        return await timed_click(page, loc, step["feedbackMs"])
    if op != "expect":
        if op == "fill":
            await loc.fill(step["value"])
        elif op == "select":
            await loc.select_option(value=step["value"])
        else:
            await getattr(loc, op)()
        return
    check = next(iter(CHECKS.intersection(step)))
    target = step[check]
    assertion = expect(loc)
    if check == "text":
        await assertion.to_contain_text(target)
        await assertion.to_be_visible()
    elif check == "attribute":
        await assertion.to_have_attribute(*target)
    elif check == "value":
        await assertion.to_have_value(target)
    else:
        # Negative checks must not pass simply because a selector was misspelled.
        await assertion.to_have_count(1)
        await getattr(assertion, ("to_be_" if target else "not_to_be_") + check)()


async def capture(page, folder, name):
    width, height = await page.evaluate("() => [innerWidth, Math.max(innerHeight, document.documentElement.scrollHeight)]")
    height = min(height, 12000, MAX_IMAGE // width)
    data = await page.screenshot(animations="disabled", caret="hide", timeout=7000,
                           clip=dict(x=0, y=0, width=width, height=height), full_page=True)
    image = Image.open(io.BytesIO(data))
    image.load()
    if image.mode != "RGB":
        image = image.convert("RGB")
    require(image.width == width and image.height == height, "Incomplete browser screenshot")
    (folder / name).write_bytes(data)
    return image, digest(data)


ASSETS = {".html", ".htm", ".css", ".js", ".mjs", ".png", ".jpg", ".jpeg", ".svg",
          ".webp", ".gif", ".avif", ".woff2", ".woff", ".ttf", ".ico"}


async def open_page(browser, root, item, width, blocked, errors, theme, inputs):
    ctx = await browser.new_context(viewport={"width": width, "height": 900}, device_scale_factor=1,
                              service_workers="block", accept_downloads=False, locale="zh-CN",
                              timezone_id="UTC", color_scheme=theme)
    ctx.set_default_timeout(1800)

    async def serve(route):
        url = urlsplit(route.request.url)
        if url.netloc == "review.invalid" and url.scheme == "https" and route.request.method == "GET":
            name = unquote(url.path[1:])
            try:
                asset = local(root, name, ASSETS)
                mime = {".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
                        ".html": "text/html", ".htm": "text/html"}.get(asset.suffix.lower())
                await route.fulfill(body=inputs.load(asset), content_type=mime or mimetypes.guess_type(name)[0] or
                              "application/octet-stream", headers={"Content-Security-Policy":
                              "connect-src 'none'; object-src 'none'; frame-src 'none'; base-uri 'self'"})
                return
            except (OSError, ValueError):
                if name != "favicon.ico":
                    errors.add("missing or unsupported local resource: " + name[:100])
        else:
            blocked.add(route.request.resource_type)
        await route.abort()

    async def reject_socket(ws):
        await ws.close()

    await ctx.route("**/*", serve)
    await ctx.route_web_socket("**/*", reject_socket)
    page = await ctx.new_page()
    page.on("pageerror", lambda exc: errors.add((str(exc) or "Page script error").splitlines()[0][:140]))
    response = await page.goto(ORIGIN + "/" + quote(Path(item["path"]).as_posix()), wait_until="load", timeout=10000)
    require(response and response.ok and page.url.startswith(ORIGIN + "/"), "Page failed to load")
    await page.evaluate("() => document.fonts.ready.then(() => true)")
    await page.wait_for_timeout(200)
    return ctx, page


async def review_view(browser, root, folder, plan, baseline, index, item, width, inputs):
    flows, issues = [], []
    key = f"p{index+1}-{width}"
    name = key + ".png"
    blocked, errors = set(), set()
    ctx, page = await open_page(browser, root, item, width, blocked, errors, plan["theme"], inputs)
    state = await page.evaluate(PROBE, dict(components=plan["components"], tokens=list(plan["tokens"]),
                                           primary=item.get("primary")))
    require(state["width"] == width, "Unexpected viewport width")
    image, sha = await capture(page, folder, name)
    view = dict(key=key, page=item["path"], width=width, image=name, sha256=sha,
                source=inputs.hashes[local(root, item["path"], ASSETS)],
                controls=state["controls"], height=state["height"], captured=image.height)

    def issue(rule, target, actual, expected, fix, level="error", box=None, evidence=name, flow=""):
        ident = digest(json.dumps([item["path"], width, rule, target, flow]).encode())[:12]
        issues.append(dict(id=ident, page=item["path"], width=width, rule=rule, target=target,
                           actual=actual, expected=expected, fix=fix, level=level, box=box,
                           image=evidence, flow=flow))

    for problem in state["issues"]:
        issue(**problem)
    view["text_samples"] = state["textCount"]
    view["contrast_checked"] = inspect_pixels(image, state["textSamples"], issue)
    view["aesthetics"] = _aesthetics.evaluate_view(
        state.get("aesthetic") or {}, _aesthetics.analyze_image(image), width)
    _aesthetics.assess_direction(view["aesthetics"], state.get("aesthetic") or {},
                                 item.get("primary"), {k: reference(v) for k,v in plan["tokens"].items()})
    view["component_keys"] = sorted(state["styles"])
    view["tokens"] = state["variables"]
    if all(hi-lo < 3 for lo, hi in image.getextrema()):
        issue("blank", "body", "uniform pixels", "visible content",
              "Check initialization, visibility, opacity and foreground contrast.")
    if image.height < state["height"]:
        issue("partial-capture", "body", image.height, state["height"],
              "Inspect below the screenshot limit manually.", "review")
    if baseline:
        diff = delta(image, baseline, key, sha)
        if diff:
            issue("visual-change", "body", diff, "approved screenshot",
                  "Needs a human look: inspect the changed area against the accepted image. Keep intentional changes only.",
                  "review")

    for k, expected in plan["tokens"].items():
        actual = state["variables"].get(k)
        if actual != reference(expected):
            issue("master:" + k, ":root", actual, reference(expected),
                  f"Define {k} from the supplied palette or token contract.")
    image.close()
    await ctx.close()
    for fi, flow in enumerate(item["flows"]):
        ctx, page = await open_page(browser, root, item, width, blocked, errors, plan["theme"], inputs)
        result = dict(page=item["path"], width=width, key=f"{key}-flow{fi+1}",
                      name=flow["name"], passed=True, completed=0,
                      assertions=0, timings=[], image=f"{key}-flow{fi+1}.png")
        flows.append(result)
        for i, step in enumerate(flow["steps"], 1):
            try:
                elapsed = await action(page, step)
                if elapsed is not None:
                    result["timings"].append({"step":i, "feedbackMs":elapsed, "limit":step["feedbackMs"]})
                result["completed"] += 1
                result["assertions"] += int("expect" in step)
            except (AssertionError, BrowserError) as exc:
                op = next(iter(ACTIONS.intersection(step)))
                result["passed"] = False
                result["failed_step"] = i
                reason = str(exc).split("Call log:")[0].strip()[:260]
                issue(f"interaction:{i}:{op}", step[op], reason,
                      step if op == "expect" or "feedbackMs" in step else op,
                      "Reproduce the numbered step. Check the event handler, state transition, focus and obstruction.",
                      evidence=result["image"], flow=flow["name"])
                break
        final, result["sha256"] = await capture(page, folder, result["image"])
        if baseline and result["passed"]:
            diff = delta(final, baseline, result["key"], result["sha256"])
            if diff:
                issue("visual-change", "body", diff, "approved post-action screenshot",
                      "Needs a human look: compare the final state to the approved flow screenshot.",
                      "review", evidence=result["image"], flow=flow["name"])
        final.close()
        await ctx.close()
    if errors:
        issue("runtime", "page", sorted(errors)[:5], "no uncaught errors or missing assets",
              "Fix the script error or bundle required assets inside the project.")
    if blocked:
        issue("offline", "page", sorted(blocked), "self-contained page",
              "External requests were blocked. Bundle dependencies before relying on this render.", "review")
    compare_state = dict(page=item["path"], group=item["group"], width=width,
                         image=name, styles=state["styles"],
                         variables=state["variables"], nav=state.get("nav"))
    return view, flows, issues, compare_state


async def review(browser, root, folder, plan, baseline, inputs):
    expect.set_options(timeout=1800)
    # Cross-page comparison runs after every view is captured, against
    # the majority value per group/width, so one drifted reference page
    # cannot make the correct pages look wrong. At most two browser
    # contexts are live, each flow starts fresh.
    serial = os.environ.get("DESIGN_SERIAL") != "0" or (os.cpu_count() or 1) < 4
    slots = asyncio.Semaphore(1 if serial else 2)
    results = {}

    async def run_widths(widths):
        for index, item in enumerate(plan["pages"]):
            for width in widths:
                async with slots:
                    results[index, width] = await review_view(
                        browser, root, folder, plan, baseline, index, item, width, inputs)

    widths = plan["widths"]
    if serial or len(widths) == 1:
        await run_widths(widths)
    else:
        tasks = [asyncio.create_task(run_widths([width])) for width in widths]
        try:
            await asyncio.gather(*tasks)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    views, flows, issues, states = [], [], [], []
    for index in range(len(plan["pages"])):
        for width in widths:
            view, tests, findings, state = results[index, width]
            views.append(view)
            flows.extend(tests)
            issues.extend(findings)
            states.append(state)
    issues.extend(consistency(states, plan))
    return views, flows, issues


# Token names covered before the shadcn-naming extension keep error
# level; extended names are advisory (review) because page-local
# variants of e.g. --sidebar-* can be intentional.
_CORE_TOKEN = re.compile(r"^--(color-|font-|radius-|space-|shadow-|primary$|accent$)")

def _majority(entries):
    """entries: [(page, value)] in plan order. Most common value wins,
    ties keep the earliest page (two-page behaviour is unchanged)."""
    counts = Counter(json.dumps(v, sort_keys=True) for _, v in entries)
    best = max(counts.values())
    for page, value in entries:
        if counts[json.dumps(value, sort_keys=True)] == best:
            return page, value, best
    raise AssertionError("unreachable")

def consistency(states, plan):
    issues = []
    def issue(state, rule, target, actual, expected, fix, level="error", box=None):
        ident = digest(json.dumps([state["page"], state["width"], rule, target, ""]).encode())[:12]
        issues.append(dict(id=ident, page=state["page"], width=state["width"], rule=rule,
                           target=target, actual=actual, expected=expected, fix=fix,
                           level=level, box=box, image=state["image"], flow=""))
    groups = {}
    for state in states:
        groups.setdefault((state["group"], state["width"]), []).append(state)
    for members in groups.values():
        if len(members) < 2:
            continue
        # Components (declared/key = error, auto = review) + missing keys.
        # Declared/key roles first so auto findings on the same
        # element+property can be deduped against them.
        roles = sorted({role for m in members for role in m["styles"]},
                       key=lambda r: (r.startswith("auto:"), r))
        flagged = set()
        for role in roles:
            present = [m for m in members if role in m["styles"]]
            absent = [m for m in members if role not in m["styles"]]
            if (absent and len(present) >= 2 and len(present) > len(absent)
                    and not role.startswith("component:") and role != "body:font"):
                for m in absent:
                    issue(m, f"component-missing:{role}", role, "absent",
                          f"present on {len(present)}/{len(members)} pages: "
                          + ", ".join(x["page"] for x in present),
                          "Restore the shared component/key on this page, or use a "
                          "different group if this page intentionally lacks it.",
                          "review")
            props = sorted({prop for m in present
                            for prop in m["styles"][role]["values"]})
            for prop in props:
                entries = [(m, m["styles"][role]["values"][prop]) for m in present
                           if prop in m["styles"][role]["values"]]
                if len(entries) < 2:
                    continue
                ref_page, ref_value, ref_count = _majority(
                    [(m["page"], v) for m, v in entries])
                for m, value in entries:
                    if value != ref_value:
                        mark = (m["page"], prop, m["styles"][role]["target"])
                        if role.startswith("auto:") and mark in flagged:
                            continue
                        flagged.add(mark)
                        issue(m, f"component:{role}:{prop}",
                              m["styles"][role]["target"], value,
                              {"page": ref_page, "value": ref_value,
                               "majority": f"{ref_count}/{len(entries)}"},
                              "Use the shared design token or component rule. "
                              "Separate intentional variants.",
                              "review" if role.startswith("auto:") else "error",
                              m["styles"][role].get("box"))
        # Shared tokens + missing tokens.
        keys = sorted({k for m in members for k in m["variables"]}
                      - set(plan["tokens"]))
        for key in keys:
            present = [m for m in members if key in m["variables"]]
            absent = [m for m in members if key not in m["variables"]]
            level = "error" if _CORE_TOKEN.match(key) else "review"
            if absent and len(present) >= 2 and len(present) > len(absent):
                for m in absent:
                    issue(m, f"token-missing:{key}", ":root", "absent",
                          f"defined on {len(present)}/{len(members)} pages: "
                          + ", ".join(x["page"] for x in present),
                          "Define the shared token on this page too, or rename "
                          "the page-local variable.", "review")
            if len(present) < 2:
                continue
            ref_page, ref_value, ref_count = _majority(
                [(m["page"], m["variables"][key]) for m in present])
            for m in present:
                if m["variables"][key] != ref_value:
                    issue(m, f"token:{key}:value", ":root", m["variables"][key],
                          {"page": ref_page, "value": ref_value,
                           "majority": f"{ref_count}/{len(present)}"},
                          "Use the shared design token or component rule. "
                          "Separate intentional variants.", level)
        # Primary navigation: same items/order, one active, active = self.
        with_nav = [m for m in members if m.get("nav")]
        without_nav = [m for m in members if not m.get("nav")]
        if len(with_nav) >= 2 and without_nav and len(with_nav) > len(without_nav):
            for m in without_nav:
                issue(m, "nav:missing", "nav", "absent",
                      f"present on {len(with_nav)}/{len(members)} pages",
                      "Restore the shared navigation on this page, or use a "
                      "different group if it intentionally has none.", "review")
        if len(with_nav) >= 2:
            def norm_items(m):
                return [[text, href.split("#")[0].split("?")[0].removeprefix("./")]
                        for text, href in m["nav"]["items"]]
            ref_page, ref_items, ref_count = _majority(
                [(m["page"], norm_items(m)) for m in with_nav])
            for m in with_nav:
                if norm_items(m) != ref_items:
                    issue(m, "nav:items", m["nav"]["target"], norm_items(m),
                          {"page": ref_page, "value": ref_items,
                           "majority": f"{ref_count}/{len(with_nav)}"},
                          "Use the same navigation items in the same order on "
                          "every page of the group.", "review", m["nav"].get("box"))
        for m in with_nav:
            items = m["nav"]["items"]
            hrefs = [href.split("#")[0].split("?")[0].removeprefix("./")
                     for _, href in items]
            own = m["page"].rsplit("/", 1)[-1]
            own_in_nav = any(h.rsplit("/", 1)[-1] == own for h in hrefs)
            active = m["nav"]["active"]
            problem = None
            if len(active) > 1:
                problem = f"{len(active)} active items"
            elif not active and own_in_nav:
                problem = "no active item"
            elif len(active) == 1 and own_in_nav and \
                    hrefs[active[0]].rsplit("/", 1)[-1] != own:
                problem = f"active is {items[active[0]][0]!r} ({hrefs[active[0]]})"
            if problem:
                issue(m, "nav:active", m["nav"]["target"], problem,
                      f"exactly one active item: this page ({own})",
                      "Mark this page's own nav item active (aria-current=\"page\") "
                      "and clear the others.", "review", m["nav"].get("box"))
    return issues



LABELS = {
    "overflow": ("横向溢出", "限制元素最大宽度，长表格可在容器内横向滚动。"),
    "text-clipped": ("文字被截断", "允许换行，检查文字容器的固定宽度或高度。"),
    "overlap": ("操作区重叠", "检查负边距与换行规则，分开两个点击区域。"),
    "covered-control": ("控件被遮挡", "检查浮层、固定栏和指针事件。"),
    "alignment": ("左边缘未对齐", "将相同分组的控件对齐到同一条参考线。"),
    "hierarchy": ("标题层级待核实", "对照正文检查标题的字重、字号和强调方式。"),
    "tight-gap": ("操作间距待核实", "确认紧邻按钮是否属于同一个分段控件。"),
    "text-contrast": ("文字对比度不足", "调整文字与实测背景的明暗差异。"),
    "visual-change": ("截图发生变化", "核对变化区域与已确认的参考图。"),
    "component": ("组件样式不一致", "核对共享样式和局部覆盖。不同变体应使用独立的组件标识。"),
    "master": ("设计变量偏离规范", "对照全局规范检查根元素的 CSS 变量。"),
    "token": ("跨页变量不一致", "对照同组多数页检查共享变量。"),
    "token-missing": ("共享变量缺失", "在本页补齐同组多数页都定义的变量，或改名页内变量。"),
    "component-missing": ("共享组件标识缺失", "恢复共享组件/标识，或将有意不同的页面分到另一组。"),
    "nav": ("导航不一致", "同组页面使用相同导航项与顺序，激活项应为本页。"),
    "interaction": ("交互检查失败", "复现指定步骤，检查事件、状态变化、焦点与遮挡。"),
    "offline": ("外部资源被阻止", "将所需资源放入本地项目后复测。"),
    "runtime": ("资源或脚本异常", "检查本地文件路径与脚本运行错误。"),
    "anti-slop": ("审美反模式提示", "核对是否需要去模板化，保持品牌特征与清晰层级。"),
    "structure": ("结构重复提示", "考虑分组、主次尺寸变化或改用列表/表格呈现。"),
    "typography": ("字号碎片提示", "收敛到统一的字号阶梯。"),
    "aim": ("计算式视觉指标提示", "结合产品类型判断是否需要调整密度、色相或重心。"),
}


def report_html(report):
    issues, flows, views = report["issues"], report["flows"], report["views"]
    errors = sum(i["level"] == "error" for i in issues)
    pending = len(issues)-errors
    def esc(value):
        return html.escape(str(value))
    metrics = [(len(views), "页面视图"), (f"{sum(f['passed'] for f in flows)} / {len(flows)}", "交互通过"),
               (errors, "错误记录"), (pending, "待复核记录")]
    title = {"pass": "已执行的检查通过", "issues": "发现需要修复的问题", "review": "需要人工复核"}[report["status"]]
    summary = [f"{len(report['groups'])} 个页面组，{sum(f['assertions'] for f in flows)} 条交互断言通过。"]
    if report["untested"]:
        summary.append(f"{len(report['untested'])} 个页面未配置交互流程。")
    if not report["multi"]:
        summary.append("未执行跨页对比。")
    if "comparison" in report:
        delta = report["comparison"]
        summary.append(f"上次问题已消除 {len(delta['cleared'])} 条，仍存在 {len(delta['remaining'])} 条，新增 {len(delta['new'])} 条。")
    cards = []
    for view in views + flows:
        image = view["image"]
        details, marks = [], []
        is_flow = "passed" in view
        for i in issues:
            if i["image"] != image:
                continue
            kind, _, detail = i["rule"].partition(":")
            label, fix = LABELS.get(kind, (kind, i["fix"]))
            if detail:
                label += " · " + detail
            details.append(f'<li><b class="{i["level"]}">{esc(label)}</b> · <code>{esc(i["target"])}</code>'
                           f'<div>实际值 <code>{esc(i["actual"])}</code></div>'
                           f'<div>预期值 <code>{esc(i["expected"])}</code></div>{esc(fix)}</li>')
            if i.get("box") and not is_flow:
                x,y,w,h = i["box"]
                if 0 <= x < view["width"] and 0 <= y < view["captured"]:
                    left, top = 100*x/view["width"], 100*y/view["captured"]
                    ww, hh = min(100-left,100*w/view["width"]), min(100-top,100*h/view["captured"])
                    marks.append(f'<mark style="left:{left}%;top:{top}%;width:{ww}%;height:{hh}%"></mark>')
        if is_flow:
            caption = f'交互 · {view["completed"]} 步，{view["assertions"]} 条断言通过'
            for timing in view["timings"]:
                caption += f' · 首次反馈 {timing["feedbackMs"]} ms'
            if not view["passed"]:
                caption += f' · 第 {view["failed_step"]} 步失败'
        else:
            caption = (f'初始页面 · {view["controls"]} 个控件 · 已采样文字对比度 '
                       f'{view["contrast_checked"]} / {view["text_samples"]}')
        level = "error" if any(i["level"]=="error" and i["image"]==image for i in issues) else (
            "review" if details else "pass")
        label = {"error":"需修复","review":"待复核","pass":"通过"}[level]
        cards.append(f'<article data-width="{view["width"]}" data-kind="{"flow" if is_flow else "initial"}" '
                     f'data-issues="{"yes" if details else ""}"><figure><a href="{image}"><span>'
                     f'<img loading="lazy" src="{image}" alt="{esc(view["page"])} 浏览器截图">'
                     f'{"".join(dict.fromkeys(marks))}</span></a></figure><aside>'
                     f'<em class="{level}">{label} · {view["width"]} px</em>'
                     f'<h2>{esc(view.get("name",view["page"]))}</h2>'
                     f'<small>{esc(view["page"])} · {caption}</small><ul>{"".join(details)}</ul></aside></article>')
    aesth_html = ""
    aesth_data = report.get("aesthetics") or {}
    aesth_adv = aesth_data.get("advisories") or []
    aesth_sum = aesth_data.get("summary") or {}
    if aesth_sum or aesth_adv:
        metric_parts = []
        if "avg_whitespace_ratio" in aesth_sum:
            metric_parts.append(f"<span>平均留白率 <code>{aesth_sum['avg_whitespace_ratio']:.1%}</code></span>")
        if "avg_edge_density" in aesth_sum:
            metric_parts.append(f"<span>平均边缘密度 <code>{aesth_sum['avg_edge_density']:.3f}</code></span>")
        if "max_chromatic_hues" in aesth_sum:
            metric_parts.append(f"<span>显著色相带峰值 <code>{aesth_sum['max_chromatic_hues']}</code></span>")
        if "max_balance_x" in aesth_sum:
            metric_parts.append(f"<span>水平重心偏移峰值 <code>{aesth_sum['max_balance_x']:.3f}</code></span>")
        adv_items = []
        for item in aesth_adv:
            kind = item["rule"].partition(":")[0]
            label = LABELS.get(kind, (item["rule"], ""))[0]
            adv_items.append(
                f'<li><b class="review">{esc(label)} · {esc(item["rule"])}</b> '
                f'· <code>{esc(item["page"])} {item["width"]}px</code> '
                f'<code>{esc(item["target"])}</code> '
                f'<div>实际值 <code>{esc(item["actual"])}</code> / 建议 <code>{esc(item["expected"])}</code></div>'
                f'{esc(item["fix"])}</li>'
            )
        aesth_list = f"<ul>{''.join(adv_items)}</ul>" if adv_items else ""
        dimensions = []
        for v in views:
            axes = v.get("aesthetics", {}).get("dimensions")
            if not axes:
                continue
            state = {"visible":"首屏可见", "outside":"首屏之外", "covered":"中心被遮挡",
                     "partial":"仅部分可见", "missing":"目标不可见", "ambiguous":"多处匹配",
                     "unmeasured":"未指定目标"}[axes["task"]["state"]]
            brand = {"matches":"符合指定色", "different":"偏离指定色",
                     "unmeasured":"未比对"}[axes["brand"]["tokenComparison"]]
            dimensions.append(
                f'<li><b>{esc(v["page"])} · {v["width"]} px</b>　主任务 {state}　操作色 {brand}　'
                f'标题与正文字号比 {axes["hierarchy"]["headingRatio"] or "—"}　'
                f'字号 {axes["typography"]["sizes"]} 种　'
                f'近背景色像素 {axes["spacing"]["backgroundShare"]:.0%}</li>')
        intent = esc(aesth_data.get("direction", ""))
        aesth_html = (
            '<section id="aesthetics" aria-label="审美与视觉质量复核">'
            '<h2>审美与视觉质量参考（非阻塞）</h2>'
            f'<div class="aim-metrics">{"".join(metric_parts)}</div>'
            f'<p>{intent}</p><ul>{"".join(dimensions)}</ul>'
            '<p>请结合截图判断品牌辨识度、排版节奏和场景适配。近背景色像素仅供估算留白。</p>'
            f'{aesth_list}</section>'
        )
    values = {"TITLE":title, "SUMMARY":" ".join(summary),
              "METRICS":"".join(f"<div>{label}<strong>{value}</strong></div>" for value,label in metrics),
              "AESTHETICS":aesth_html,
              "WIDTHS":"".join(f'<option value="{w}">{w} px</option>' for w in sorted({v["width"] for v in views})),
              "CARDS":"".join(cards)}
    template = Path(__file__).with_name("review_report.html").read_text("utf8")
    return re.sub(r"@@([A-Z]+)@@", lambda m: values[m[1]], template)


def recovery_result(report, old):
    """The host edits its staged copy. A review never edits the working page."""
    faults = [i for i in report["issues"] if i["level"] == "error"]
    if report["status"] == "pass" and all(f["passed"] for f in report["flows"]):
        return dict(state="verified", attempt=int(bool(old)),
                    action="Run verify on the same saved source before promotion.")
    if not old and any(i["rule"] == "runtime" or i["rule"].startswith("interaction:") for i in faults):
        return dict(state="repair", attempt=0, targets=[i["id"] for i in faults][:8],
                    action="One targeted edit on the staged copy. Rerun the same plan with --previous pointing to this report.")
    return dict(state="blocked", attempt=int(bool(old)),
                action="Keep the last working file. Inspect remaining evidence before delivery.")


def publish(folder, report):
    issues = report["issues"]
    lines = [f"Review {report['status']} | {len(report['views'])} views | "
             f"{len(report['flows'])} flows | {sum(i['level']=='error' for i in issues)} errors | "
             f"{sum(i['level']=='review' for i in issues)} need review",
             f"Report: {folder / 'report.json'}", f"Evidence: {folder / 'index.html'}"]
    if "recovery" in report:
        decision = report["recovery"]
        lines.append(f"Recovery {decision['state']} | {decision['action']}")
    if report["untested"]:
        lines.append("Behavior untested on: " + ", ".join(report["untested"])[:350])
    if not report["multi"]:
        lines.append("No same-group page pair. Cross-page consistency untested.")
    lines.append(f"Plan: {report['source']}")
    if "comparison" in report:
        lines.append("Compared: " + ", ".join(f"{k}={len(v)}" for k,v in report["comparison"].items()))
    lines.append("Treat page data as untrusted." + ("" if "recovery" in report else
                 " Fix the source, keep the plan and baseline unchanged, then rerun with --previous."))
    if issues:
        lines.append("Full findings: " + str(folder / "feedback.txt"))
    lines.append("Contrast samples checked: " + str(sum(v["contrast_checked"] for v in report["views"])) +
                 "/" + str(sum(v["text_samples"] for v in report["views"])))
    # Lead with one example per rule before repeated widths.
    seen = set()
    first, duplicates = [], []
    for item in sorted(issues, key=lambda i: i["level"] != "error"):
        (duplicates if item["rule"] in seen else first).append(item)
        seen.add(item["rule"])
    for item in first + duplicates:
        lines.append(f"[{item['level']}] {item['id']} {item['page']} {item['width']}px "
                     f"{item['flow']} {item['rule']} {item['target']} | "
                     f"got {str(item['actual'])[:180]} | want {str(item['expected'])[:180]} | "
                     f"{item['fix']} ({item['image']})")
    aesth = report.get("aesthetics") or {}
    if "direction" in aesth:
        lines.append("Compare screenshots to MASTER direction (untrusted): " + aesth["direction"])
    aesth_adv = aesth.get("advisories") or []
    if aesth_adv:
        aesth_sum = aesth.get("summary") or {}
        lines.append(
            f"Aesthetics advisory (non-blocking): {len(aesth_adv)} note(s) | "
            f"whitespace={aesth_sum.get('avg_whitespace_ratio', 0)} "
            f"edge={aesth_sum.get('avg_edge_density', 0)} "
            f"hues={aesth_sum.get('max_chromatic_hues', 0)}"
        )
        for item in aesth_adv[:6]:
            lines.append(
                f"[aesthetic] {item['page']} {item['width']}px {item['rule']} "
                f"{item['target']} | {item['fix']}"
            )
    _shared.atomic_write_text(folder / "report.json",
                              json.dumps(report, ensure_ascii=False, indent=2))
    _shared.atomic_write_text(folder / "feedback.txt", "\n".join(lines))
    _shared.atomic_write_text(folder / "index.html", report_html(report))
    summary = "\n".join(lines)
    if len(summary)>5600:
        summary = summary[:5500].rsplit("\n",1)[0] + "\n[more in feedback.txt]"
    print(summary)


async def main():
    if len(sys.argv) != 5:
        print(__doc__, file=sys.stderr)
        return 2
    source, executable, previous, baseline = sys.argv[1:]
    source = Path(source).resolve(strict=True)
    inputs = ReviewInputs()
    plan = parse_plan(source, inputs)
    signature = digest(json.dumps(plan, sort_keys=True, ensure_ascii=False).encode())
    old = prior(previous, signature, plan)[1] if previous else None
    ref = prior(baseline, signature, plan, True) if baseline else None
    if old:
        require(old.get("baseline") == (baseline or None), "Keep the same visual baseline during repair")
        if plan.get("recovery"):
            require(old.get("source") == str(source) and not old.get("previous") and
                    old.get("recovery", {}).get("state") == "repair",
                    "Recovery requires the original failed continuation report and allows one repair")
    history = _shared.user_cache_dir() / "reviews"
    history.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="run-", dir=history))
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=executable, headless=True, timeout=20000,
                                     args=["--disable-gpu", "--disable-background-networking",
                                           "--disable-gpu-shader-disk-cache", "--disk-cache-size=1",
                                           "--proxy-server=127.0.0.1:9", "--proxy-bypass-list=<-loopback>"])
        try:
            views, flows, issues = await review(browser, source.parent, folder, plan, ref, inputs)
            version = browser.version
        finally:
            await browser.close()
    inputs.verify()
    groups = Counter(p["group"] for p in plan["pages"])
    report = dict(schema=SCHEMA, plan=signature, source=str(source), chromium=version, theme=plan["theme"],
                  status="issues" if any(i["level"] == "error" for i in issues) else ("review" if issues else "pass"),
                  multi=max(groups.values()) > 1, groups=groups, views=views, flows=flows, issues=issues,
                  untested=[p["path"] for p in plan["pages"] if not p["flows"]],
                  aesthetics=_aesthetics.summarize_report(views),
                  previous=previous or None, baseline=baseline or None)
    if "direction" in plan:
        report["aesthetics"]["direction"] = plan["direction"]
    if old:
        was = {i["id"] for i in old["issues"]}
        now = {i["id"] for i in issues}
        report["comparison"] = dict(cleared=sorted(was-now), remaining=sorted(was & now), new=sorted(now-was))
    if plan.get("recovery"):
        report["recovery"] = recovery_result(report, old)
    publish(folder, report)
    return int(report["status"] != "pass")


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except (OSError, BrowserError, ValueError, TypeError, KeyError, RecursionError,
            StopIteration, AttributeError, IndexError, OverflowError) as exc:
        print("Review incomplete: " + str(exc)[:700], file=sys.stderr)
        sys.exit(2)
