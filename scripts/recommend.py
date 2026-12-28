"""Intent matching and local generation adapter.

Internal worker: design.py loads it as a module and also runs it
with a JSON payload on stdin ({plan, opts, ...}). Direct use:
recommend.py --help; with no piped payload it prints this help
instead of waiting on stdin.
"""
import sys

for _stream in (sys.stdout, sys.stderr, sys.stdin):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if len(sys.argv) == 2 and sys.argv[1] in ("--help", "-h"):
    print(__doc__)
    sys.exit(0)

import csv
from functools import lru_cache
import json
from pathlib import Path
import re
import unicodedata

UPSTREAM = Path(__file__).resolve().parents[1] / "upstream/ui-ux-pro-max"
# Revision is part of the persist fingerprint. Changing a layout must not silently
# mix old masters and overrides with new ones.
REVISION = "intent-v2"

# Each task supplies a catalog search seed, a default catalog style and a workflow.
# Industry and visual adjectives alone should never select an application layout.
WORKFLOWS = {
    "dashboard": ("analytics dashboard", "data-dense-dashboard", "Analytics Dashboard",
                  "Filters > KPI summary > Trends and breakdowns > Data table > Drill-down", "Filter or export the current view"),
    "admin": ("inventory stock management", "flat-design", "Back Office / Records",
              "Navigation > Search and filters > Records table > Details and edit form", "Create, edit or bulk update records"),
    "settings": ("productivity tool", "minimalism-and-swiss-style", "Settings / Preferences",
                 "Settings navigation > Grouped fields > Validation > Save and cancel", "Save changes beside the edited group"),
    "auth": ("productivity tool", "minimalism-and-swiss-style", "Authentication",
             "Identity > Credentials > Validation > Submit > Account recovery", "Submit form with accessible error feedback"),
    "panel": ("developer tool ide", "fluent-2", "Plugin Panel / Property Inspector",
              "Selection context > Grouped parameters > Preview > Apply and reset", "Keep apply and reset reachable in a narrow dock"),
    "monitor": ("smart home iot dashboard", "data-dense-dashboard", "Live Monitoring",
                "Live status > Telemetry > Alarms by severity > Event history", "Inspect and acknowledge alarms with timestamps"),
    "editor": ("developer tool ide", "spectrum-design-system", "Editor Workspace",
               "Tool strip > Canvas > Layers > Property inspector > Status bar", "Keep undo, zoom and export near the canvas"),
    "chat": ("chat messaging app", "flat-design", "Conversation Workspace",
             "Threads > Message history > Composer > Send status", "Send, retry or cancel a message"),
    "docs": ("knowledge base documentation", "minimalism-and-swiss-style", "Documentation",
             "Search > Navigation tree > Article > Related topics", "Search or copy a code sample"),
    "commerce": ("e-commerce", "flat-design", "Storefront / Shopping Cart",
                 "Browse > Product details > Cart items > Quantity and totals > Checkout", "Review items and update quantities"),
    "booking": ("booking appointment app", "minimalism-and-swiss-style", "Appointment Booking",
                "Service > Availability > Time slot > Contact details > Confirmation", "Confirm or reschedule an appointment"),
    "checkout": ("e-commerce", "flat-design", "Checkout",
                 "Order summary > Delivery > Payment > Review > Confirmation", "Confirm order with the full price visible"),
    "app": ("productivity tool", "flat-design", "Application Workspace",
            "Task navigation > Main content > Contextual actions > Feedback", "Place the main action beside its content"),
    "marketing": ("saas", "minimalism-and-swiss-style", "Product Landing Page",
                  "Hero > Product demonstration > Benefits > Social proof > Call to action", "One primary action near the value proposition"),
}

# General above-the-fold priority guidance per workflow archetype.
FIRST_SCREEN = {
    "dashboard": "Show primary KPI and main trend chart at scroll=0; collapse secondary filters into a compact bar on 390px.",
    "admin": "Keep search/filter compact and show data rows above the fold; on 390px keep each row's primary identifier and key status/metric visible without horizontal scroll (or stack into compact summary rows/cards), opening full details in a drawer or below.",
    "settings": "Show active group heading, first editable fields and reachable Save action above the fold; collapse section nav on 390px.",
    "auth": "Keep identity, credential fields, inline error slot and primary submit button visible without scrolling.",
    "panel": "Show active selection context, primary parameters and reachable Apply/Reset actions inside a narrow dock without horizontal scroll.",
    "monitor": "Show live status summary and highest-severity alarms above the fold; keep historical logs below.",
    "editor": "Maximize canvas area at scroll=0; dock layers/inspector compactly or toggle them on 390px.",
    "chat": "Keep active conversation messages and composer visible inside the viewport; make thread list collapsible on 390px.",
    "docs": "Show article title, first section and search trigger above the fold; collapse navigation tree into a drawer on 390px.",
    "commerce": "Show product/cart items and clear total/CTA above the fold; avoid tall promotional headers pushing items down.",
    "booking": "Prioritize the availability/schedule grid or time slots at scroll=0 on 390px and 1280px; keep confirmation/details panel compact, collapsible, or below/docked without covering slots.",
    "checkout": "Show active step fields, live total and primary Continue/Confirm button at scroll=0; keep full summary compact on 390px.",
    "app": "Lead with the user's primary list, queue or workspace at scroll=0; keep secondary controls, summaries and creation forms compact or toggleable on 390px.",
    "marketing": "Lead with value proposition, real product preview and one clear CTA above the fold; keep nav single-row on 390px.",
}

# English expressions have word boundaries independent of adjoining CJK characters.
TERMS = {
    "marketing": ("landing(?: page)?|marketing (?:site|page|website)|homepage|home page|website|waitlist|promo page|product showcase|pricing page", "官网|网站|介绍页|营销落地页|落地页|宣传页|营销页|产品展示页|推广页|着陆页"),
    "settings": ("settings?|preferences|account configuration", "设置|偏好|配置页"),
    "auth": ("log[ -]?in|sign[ -]?(?:in|up)|registration|authentication|password reset", "登录|登陆页|注册|找回密码"),
    "commerce": ("shopping cart|storefront|product listing", "购物车|商品列表|商城"),
    "booking": ("booking(?: (?:form|app|system|timetable|grid|calendar))?|appointment(?: (?:app|booking))?|reservation(?: (?:form|system|grid))?|schedul(?:ing|er)(?: (?:grid|timetable|board|view))?", "预约|预订|排期|排班|日程表"),
    "checkout": ("checkout|payment form", "结账|结算页|收银台|支付页"),
    "docs": ("documentation|knowledge base|docs portal", "文档站|开发文档|知识库"),
    "panel": ("plug[ -]?in|add[ -]?in|inspector|property panel|tool panel|dockable|sidebar|side panel", "插件|参数面板|属性面板|侧栏|侧边栏|工具面板|停靠面板"),
    "monitor": ("monitoring|telemetry|hmi|scada|control room|live monitor", "监控|大屏|设备控制台|工业设备|机床|控制面板|监测|中控台"),
    "editor": ("editors?|drawing canvas|cad|ide|rhino|workbench", "编辑器|画布|绘图|画图|绘制工具|建模|工作台|描线"),
    "dashboard": ("dashboards?|analytics|kpi|metrics|data visualization", "看板|仪表盘|数据分析|数据可视化|驾驶舱|报表中心"),
    "admin": ("admin(?:istration)?|back[ -]?office|erp|crm|inventory|internal tool|management system|control panel|console", "后台|管理系统|管理端|库存|进销存|控制台"),
    "chat": ("chat|messaging|chatbot", "聊天|对话界面|即时通讯"),
    "app": ("mobile app|desktop app|web app|application ui|mobile application|app (?:ui|screen)|productivity tool", "应用界面|桌面应用|小程序|移动应用|手机应用|桌面软件"),
    "dark": ("dark(?: (?:mode|theme|background))?|oled", "深色|暗色|暗黑|黑底|夜间|黑色背景"),
    "light": ("light(?: (?:mode|theme|background))?|bright theme", "浅色|亮色|白底|明亮模式|白色背景"),
    "motion": ("animations?|motion|animated", "动效|动画"),
    "gradient": ("gradients?", "渐变"),
    "neon": ("neon", "霓虹"),
    "minimalism-and-swiss-style": ("minimal(?:ist|ism)?|swiss style", "极简|简约|简洁|瑞士风"),
    "flat-design": ("flat(?: design)?", "扁平"),
    "cyberpunk-ui": ("cyberpunk", "赛博朋克"),
    "glassmorphism": ("glass(?:morphism)?|frosted glass", "玻璃拟态|毛玻璃|玻璃风"),
    "neumorphism": ("neumorphism", "新拟态"),
    "fluent-2": ("fluent(?: ui| 2)?", "微软流畅"),
    "brutalism": ("brutalism|brutalist", "粗野主义"),
    "bento-box-grid": ("bento(?: grid)?", "便当盒"),
}
NEG = re.compile(r"(?:\b(?:not|without|avoid|no|exclude|never|instead of|rather than|don['’]t (?:use|want))"
                 r"\s+(?:(?:a|an|the|any|be|use|using|want|with|heavy|excessive)\s+)*"
                 r"|(?:不要|不做|不需要|不想要|不希望|不想|不能|不可|不允许|不用|避免|禁用|禁止|拒绝|去掉|排除|并非|不是|非|无|别用)(?:是|用|有|使用|做成|做|采用|带有)?\s*)$")


def clean(text):
    return re.sub(r"[\s_-]+", " ", unicodedata.normalize("NFKC", text).casefold()).strip()


@lru_cache(maxsize=1)
def vocabulary():
    terms = dict(TERMS)
    with (UPSTREAM / "data/styles.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            ident = row["Style ID"]
            if row["Status"] != "active" or ident == "dark-mode-oled":
                continue
            english, zh = terms.get(ident, ("", ""))
            names = [row["Style Category"], ident, *row["Aliases"].split("|")]
            aliases = [re.escape(clean(n)) for n in names if len(n) >= 5]
            terms[ident] = ("|".join(filter(None, [english, *aliases])), zh)
    return {key: re.compile("|".join(filter(None, (
        rf"(?<![a-z0-9])(?:{en})(?![a-z0-9])" if en else "", zh))))
            for key, (en, zh) in terms.items()}


def features(text):
    text = clean(text)
    positive, negative = set(), set()
    matches = [(m.start(), m.end(), key) for key, regex in vocabulary().items()
               for m in regex.finditer(text)]
    # Negation continues across a coordinated list, but stops at a new clause.
    last, negated = -1, False
    for start, end, key in sorted(matches, key=lambda hit: (hit[0], -hit[1])):
        if start < last:
            continue
        shared = negated and re.fullmatch(r"\s*(?:(?:模式|主题|背景)?(?:和|或|以及|、)|and|or|nor)\s*",
                                          text[last:start])
        negated = bool(shared or NEG.search(text[:start]))
        (negative if negated else positive).add(key)
        last = end
        if key == "data-dense-dashboard" and "dashboard" in text[start:end]:
            (negative if negated else positive).add("dashboard")
    return positive, negative


def task(positive):
    return next((key for key in TERMS if key in WORKFLOWS and key in positive), None)


def industry_seed(text):
    # Only select a nearby catalog entry when the product is named. A
    # product's website and its in-app page can share a palette and fonts.
    for expression, product in (
        (r"金融科技|\bfintech\b", "fintech crypto"),
        (r"健身|运动记录|\bfitness\b", "fitness gym app"),
        (r"医疗|健康|医院|\b(?:medical|healthcare|hospital|health)\b", "healthcare app"),
        (r"咖啡|烘焙|\b(?:bakery|cafe|coffee shop)\b", "bakery cafe"),
        (r"教育|学习|\b(?:educational|education|learning)\b", "educational app"),
        (r"银行|\bbanking\b", "banking traditional finance"),
        (r"餐饮|餐厅|\brestaurant\b", "restaurant food service"),
        (r"电商|购物|\be ?commerce\b", "e-commerce"),
        (r"游戏|\b(?:gaming|game)\b", "gaming"),
        (r"设计师|作品集|\bportfolio\b", "portfolio personal"),
        (r"\bsaas\b", "saas"),
    ):
        if re.search(expression, text):
            return product
    return None


def decide(raw, translated, lookup):
    positive, negative = features(raw)
    # Dictionary expansion only fills gaps. It must never resurrect a negated term.
    if not task(positive) and not negative.intersection(WORKFLOWS):
        positive.update(features(translated)[0].intersection(WORKFLOWS))
    route = task(positive)
    mode = {m for m in ("light", "dark") if m in positive}
    mode.update({"light": "dark", "dark": "light"}[m] for m in negative if m in ("light", "dark"))
    styles = positive - WORKFLOWS.keys() - {"dark", "light", "motion", "gradient", "neon"}
    if len(mode) > 1 or positive & negative or len(styles) > 1:
        raise ValueError("conflicting requirements. Specify one appearance and one target style.")
    preferred = next(iter(styles), None)
    if "neon" in negative:
        negative.add("cyberpunk-ui")
    if "glassmorphism" in negative:
        negative.add("liquid-glass")
    if "motion" in negative:
        negative.update({"motion-driven", "kinetic-typography", "parallax-storytelling"})
    if preferred in negative:
        raise ValueError("conflicting style and effect requirements.")
    industry = industry_seed(clean(raw))
    evidence = "workflow" if route else "catalog"
    if route:
        seed = WORKFLOWS[route][0]
        if route == "dashboard" and re.search(r"financ|bank|财务|金融", raw, re.I):
            seed = "financial dashboard"
        if route == "admin":
            seed = ("crm client management" if re.search("crm|客户", raw, re.I) else
                    "inventory stock management" if re.search("stock|inventory|warehouse|库存|进销存", raw, re.I)
                    else "productivity tool")
        if industry and route in ("marketing", "auth", "app", "settings", "booking", "admin", "dashboard", "chat", "commerce", "checkout"):
            seed = industry
            evidence = "workflow + industry"
        elif route in ("app", "settings", "auth", "booking", "dashboard", "chat", "admin"):
            # Generic workflow seeds (productivity tool etc.) erase the
            # industry: food delivery and settings shared one palette.
            # Let the catalog name the industry when a query word really
            # appears in the matched product type; workflow pattern and
            # style still come from the route. Token overlap guards
            # against BM25 near-misses (saas landing -> link-in-bio).
            subject = re.sub(r"\b(dashboard|analytics|admin|settings|preferences|"
                             r"account|page|screen|mobile|desktop|app|application)\b",
                             " ", clean(translated)).strip()
            candidate = lookup(subject or translated) if not negative else None
            if candidate and candidate.lower() != seed.lower():
                generic_words = {"dashboard", "management", "system", "platform",
                                 "tool", "app", "service", "general", "online"}
                words = {w for w in re.findall(r"[a-z]{4,}", clean(translated))} - generic_words
                if words & (set(re.findall(r"[a-z]{4,}", clean(candidate))) - generic_words):
                    seed = candidate
                    evidence = "workflow + catalog"
        elif route == "marketing":
            # Remove delivery format before matching the industry (a website
            # about a dashboard still needs a landing layout).
            subject = vocabulary()["marketing"].sub(" ", clean(translated)).strip()
            candidate = lookup(subject) if subject and not negative else None
            if candidate:
                seed = candidate
                evidence = "workflow + catalog"
    else:
        seed = industry or lookup(translated)
        if not seed or ("marketing" in negative and not route):
            raise ValueError("no match for a product or workflow. Name the product and screen, e.g. inventory dashboard.")
        if re.search(r"\b(app|tool|platform|workspace|tracker|manager|builder)\b", seed, re.I):
            route = "app"
    style = preferred or (WORKFLOWS[route][1] if route and route != "marketing" else None)
    if style in negative:
        style = None
    if not preferred and route == "marketing" and "gradient" in negative:
        style = next((s for s in ("flat-design", "minimalism-and-swiss-style") if s not in negative), None)
    if "dark" in mode and style == "e-ink-paper":
        raise ValueError("conflict between dark mode and a light-only style.")
    if "light" in mode and style in ("cyberpunk-ui", "dark-mode-oled"):
        raise ValueError("conflict between light mode and a dark-only style.")
    generic = seed in ("productivity tool", "saas", "e-commerce") or evidence == "workflow"
    content = [w for w in re.findall(r"[a-z]{4,}", clean(translated))
               if w not in seed.lower()
               and w not in ("page", "screen", "mobile", "desktop", "application",
                            "settings", "preferences", "account", "dashboard",
                            "analytics", "admin", "management", "system", "tool",
                            "platform", "workspace", "landing", "website", "with",
                            "dark", "light", "mode", "theme", "modern", "clean",
                            "minimal", "simple", "design", "interface", "user", "storefront",
                            "commerce", "checkout", "booking", "chat", "messaging",
                            "saas", "general", "online", "service", "product")]
    return dict(route=route, seed=seed, style=style, explicit=bool(preferred),
                evidence=evidence,
                mismatch=bool(generic and content and route not in ("settings", "auth", "panel", "editor", "docs")),
                mode=next(iter(mode), None), avoid=sorted(negative))


def page_text(page, plan, original):
    positive, _ = features(page)
    route = task(positive) or plan["route"]
    if not route:
        return original
    _, _, title, sections, action = WORKFLOWS[route]
    first = FIRST_SCREEN.get(route, "")
    first_line = f"- **First Screen:** {first}\n" if first else ""
    return (f"# {page} Page Overrides\n\n> **Page Type:** {title}\n\n"
            f"## Layout\n\n- **Sections:** {sections}\n- **Primary action:** {action}\n{first_line}\n"
            "Inherit typography, palette, interaction constraints and spacing from MASTER.md.\n")


def tune_text(text, plan):
    if plan["mode"] == "dark":
        text = text.replace("Light mode: text contrast", "Dark mode: text contrast")
    route = plan["route"]
    if route and route in FIRST_SCREEN and "- **First Screen:**" not in text:
        text = re.sub(
            r"(?m)^(- \*\*Sections:\*\* .*)$",
            lambda m: m.group(1) + f"\n- **First Screen:** {FIRST_SCREEN[route]}",
            text,
            count=1,
        )
    if route and route != "marketing":
        text = text.replace("Hero padding", "Large section padding").replace("Hero images, featured cards", "Floating panels")
    if "motion" in plan["avoid"]:
        text = re.sub(r"(?m)^.*Always use transitions.*\n?", "", text)
        text = text.replace("Hover states with smooth transitions (150-300ms)", "Static feedback without animation")
        text = re.sub(r"(?m)^  transition: .*?;", "  transition: none;", text)
        text = re.sub(r"(?m)^  transform: translateY.*?;\n", "", text)
    return text


def generate(plan, opts, cached=None):
    # Runs only in the isolated worker. Keep upstream catalog, typography,
    # color derivation, renderers and exclusive-create persistence intact.
    sys.path.insert(0, str(UPSTREAM / "scripts"))
    import design_system as ds
    if cached is not None:
        return ds, cached
    gen = ds.DesignSystemGenerator()
    route, mode, avoid = plan["route"], plan["mode"], set(plan["avoid"])
    dials = {key: int(opts[key]) for key in ("variance", "density", "motion") if key in opts}
    if "motion" in avoid:
        dials.pop("motion", None)
    system = gen.generate(plan["seed"], opts.get("project"), lang=opts.get("lang"), **dials)
    if route:
        _, _, name, sections, action = WORKFLOWS[route]
        system["pattern"] = dict(name=name, sections=sections, cta_placement=action,
                                 conversion="", color_strategy="")
        if route != "marketing":
            system["category"] = name
        # Preserve relevant upstream advice, dropping conversion-only rules for tools.
        if route != "marketing":
            system["anti_patterns"] = " + ".join(clause for clause in system["anti_patterns"].split(" + ")
                if not re.search(r"hero|marketing|landing|conversion|\bcta\b", clause, re.I))
    current = system["style"]["id"]
    style = plan["style"] or current
    row = gen._resolve_style(style)
    if (not row or style in avoid or
            (mode and row.get(mode.title() + " Mode ✓") == "not-recommended")):
        if plan["explicit"]:
            raise ValueError("conflict between style and appearance")
        style = next(s for s in ("minimalism-and-swiss-style", "flat-design", "fluent-2") if s not in avoid)
        row = gen._resolve_style(style)
    if style != current or plan["explicit"]:
        fields = {"name": "Style Category", "type": "Type", "effects": "Effects & Animation",
                  "keywords": "Keywords", "best_for": "Best For", "performance": "Performance",
                  "accessibility": "Accessibility", "light_mode": "Light Mode ✓", "dark_mode": "Dark Mode ✓"}
        system["style"] = {"id": style, **{k: row[v] for k, v in fields.items()}}
        system["anti_patterns"] = ""
        system["dial_conflicts"] = []
    if not mode and row.get("Light Mode ✓") == "not-recommended":
        mode = "dark"
    if not mode and row.get("Dark Mode ✓") == "not-recommended":
        mode = "light"
    colors = system["colors"]
    if mode:
        system["anti_patterns"] = ds._filter_anti_patterns_for_mode(
            system["anti_patterns"], mode, explicit_light=mode == "light")
        system["color_mode"] = mode
        if ds._palette_is_dark({"Background": colors["background"]}) != (mode == "dark"):
            surface = {k.replace("_", " ").title(): v for k, v in colors.items()}
            palette = ds._derive_dark_palette(surface) if mode == "dark" else ds._derive_light_palette(surface)
            colors.update({k: palette[k.replace("_", " ").title()] for k in colors})
            colors["text"] = colors["foreground"]
            colors["notes"] = f"{mode.title()} surfaces with product accent colors"
    effects = system["style"]["effects"]
    if "motion" in avoid:
        system["motion_snippet"] = {}
        effects = "Static feedback only. No animation or transitions."
    if "gradient" in avoid or "neon" in avoid:
        effects = "Static feedback with solid surfaces. No animation or transitions." if "motion" in avoid else "Solid surfaces and clear focus indicators."
    if avoid.intersection({"gradient", "neon"}):
        system["style"]["keywords"] = ", ".join(
            word.strip() for word in system["style"]["keywords"].split(",")
            if not any(x in word.lower() for x in avoid))
    system["key_effects"] = effects
    restrictions = [s.replace("-", " ") for s in sorted(avoid)
                    if s not in WORKFLOWS and s not in ("dark", "light")]
    if restrictions:
        system["anti_patterns"] = " + ".join(filter(None, [system["anti_patterns"], *restrictions]))
    return ds, system


def marked_page(text, name, fingerprint):
    """Use the same marker format for new pages and existing raw drafts."""
    text = re.sub(r"(?m)^<!-- design-(page|generation): .* -->\n?", "", text)
    label = name.replace("-->", "-- >")
    return (text.rstrip("\n") + f"\n\n<!-- design-page: {label} -->\n"
            f"<!-- design-generation: {fingerprint} -->\n")


def render(plan, opts, *, cached=None, share=False, warnings=False, fingerprint=None):
    ds, system = generate(plan, opts, cached)
    fmt = opts.get("tokens")
    tokens = ds.build_design_tokens(system) if fmt else None
    if opts.get("persist"):
        page = opts.get("page")
        # Avoid three extra domain searches for an override the local
        # workflow has already resolved. Unknown pages retain the upstream path.
        content = page_text(page, plan, None) if page else None
        if page and fingerprint:
            if content is None:
                content = ds.format_page_override_md(system, page, plan["seed"])
            # Let the text writer apply native line endings exactly once.
            content = marked_page(content, page, fingerprint)
        ds.persist_design_system(system, page, opts["output"], plan["seed"],
                                 force=bool(opts.get("force")), token_format=fmt,
                                 tokens=tokens, page_content=content)
    if fmt == "css":
        output = ds.format_tokens_css(tokens)
    elif fmt == "dtcg":
        output = ds.format_tokens_dtcg(tokens)
    else:
        output = tune_text(ds.format_markdown(system), plan)
    if share or warnings:
        packet = {"output": output}
        if share:
            packet["system"] = system
        if warnings:
            packet["markdown"] = tune_text(ds.format_markdown(system), plan)
        return json.dumps(packet, ensure_ascii=False)
    return output


if __name__ == "__main__":
    if len(sys.argv) > 1 or sys.stdin.isatty():
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    try:
        print(render(**json.load(sys.stdin)))
    except (ValueError, OSError, RuntimeError, TypeError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)
