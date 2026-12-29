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
REVISION = "intent-v7"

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
    "schedule": ("Calendar & Scheduling App", "flat-design", "Schedule / Agenda",
                 "Date and resource filters > Time intervals by resource > Item details > Conflict review",
                 "Compare times and resolve overlaps before changing the plan"),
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
    "schedule": "Show the active date and first time intervals at scroll=0. Align resources on one time axis; on 390px use a chronological list with start/end, resource and conflicts visible.",
    "checkout": "Show active step fields, live total and primary Continue/Confirm button at scroll=0; keep full summary compact on 390px.",
    "app": "Lead with the user's primary list, queue or workspace at scroll=0; keep secondary controls, summaries and creation forms compact or toggleable on 390px.",
    "marketing": "Lead with value proposition, real product preview and one clear CTA above the fold; keep nav single-row on 390px.",
}

# English expressions have word boundaries independent of adjoining CJK characters.
TERMS = {
    "marketing": ("landing(?: page)?|marketing (?:site|page|website)|homepage|home page|website|waitlist|promo page|product showcase|pricing page", "官网|网站|介绍页|营销落地页|落地页|宣传页|营销页|产品展示页|推广页|着陆页"),
    "settings": ("settings?|preferences|account configuration", "设置|偏好|配置页"),
    "auth": ("log[ -]?in|sign[ -]?(?:in|up)|registration|authentication|password reset|account recovery", "登录|登陆页|注册|找回密码|账户恢复"),
    "commerce": ("shopping cart|storefront|product listing", "购物车|商品列表|商城"),
    "booking": ("bookings?|appointments?|reservations?|(?:book|reserve) (?:a |an )?(?:time )?slot", "预约|预订|预定时段"),
    "checkout": ("checkout|payment form", "结账|结算页|收银台|支付页"),
    "docs": ("documentation|knowledge base|docs portal", "文档站|开发文档|知识库"),
    "panel": ("plug[ -]?in|add[ -]?in|inspector|property panel|tool panel|dockable|sidebar|side panel", "插件|参数面板|属性面板|侧栏|侧边栏|工具面板|停靠面板"),
    "monitor": ("monitoring|telemetry|hmi|scada|control room|live monitor", "监控|大屏|设备控制台|工业设备|机床|控制面板|监测|中控台"),
    "editor": ("editors?|drawing canvas|cad|ide|rhino|workbench", "编辑器|画布|绘图|画图|绘制工具|建模|工作台|描线"),
    "dashboard": ("dashboards?|analytics|kpi|metrics|data visualization", "看板|仪表盘|数据分析|数据可视化|驾驶舱|报表中心"),
    "admin": ("admin(?:istration)?|back[ -]?office|erp|crm|inventory|internal tool|management system|control panel|console", "后台|管理系统|管理端|库存|进销存|控制台"),
    "chat": ("chat|messaging|chatbot", "聊天|对话界面|即时通讯"),
    "schedule": (r"timetables?|itinerar(?:y|ies)|agenda|(?:shift|resource|event|personal|team|class) (?:planner|schedules?)|schedul(?:ing|er)(?: (?:grid|timetable|board|view))?|calendar (?:view|planner|grid)",
                 "时间表|日程|行程表|行程规划|排期|排班|课表|日历视图"),
    "app": ("mobile app|desktop app|web app|application ui|mobile application|app (?:ui|screen)|productivity tool|self service|kiosk|workspace ui", "应用界面|桌面应用|小程序|移动应用|手机应用|桌面软件|自助终端|自助服务"),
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
# Secondary evidence needs a combination of signals. A subject such as
# "calendar" or one action such as "export" is not a screen specification.
SIGNALS = {
    "intervals": (r"calendar|schedules?|time slots?|time intervals?", "日历|时段|时间段|行程"),
    "start": (r"start(?: time)?", "开始(?:时间)?|起始(?:时间)?"),
    "end_time": (r"(?:end|finish) times?", "结束时间|终止时间"),
    "overlap": (r"overlaps?|overlapping|conflicts?|clashes?", "重叠|冲突|撞期"),
    "records": (r"records?|rows|data table|entries", "记录|台账|数据表|明细表"),
    "find": (r"(?:search|filter|sort)(?:ing)?", "查找|搜索|筛选|过滤|排序"),
    "edit": (r"edit(?:ing)?|updat(?:e|ing)|bulk|batch", "编辑|批量|修改"),
    "remove": (r"(?:remov|archiv|replac|unfavorit)(?:e|ing)|move to trash", "移除|归档|替换|取消收藏|移入回收站"),
    "destroy": (r"permanently delete|delete permanently|irreversible deletion|purge", "永久删除|彻底删除|清空回收站"),
    "undo": (r"undo", "撤销"),
    "capture": (r"collect|capture|upload|scan|attach|fill (?:out|in)", "采集|拍照|上传|扫码|填写|录入"),
    "submit": (r"submit|send|retry|save|publish|sync", "提交|上报|发送|重试|保存|发布|同步"),
    "retain": (r"save|bookmark|favorites?|favourites?|shortlist|pin", "收藏|保存|置顶"),
    "message": (r"messages?|threads?|conversations?", "消息|会话"),
    "compose": (r"compose|reply|forward|resend|retry", "回复|转发|重发|群聊"),
}
NEG = re.compile(r"(?:\b(?:not|without|avoid|no|exclude|never|instead of|rather than|don['’]t (?:use|want))"
                 r"\s+(?:(?:a|an|the|any|be|use|using|want|with|heavy|excessive)\s+)*"
                 r"|(?:不要|不做|不需要|不想要|不希望|不想|不能|不可|不允许|不用|避免|禁用|禁止|拒绝|去掉|排除|并非|不是|非|无|别用)(?:是|用|有|使用|做成|做|采用|带有)?\s*)$")


def clean(text):
    return re.sub(r"[\s_-]+", " ", unicodedata.normalize("NFKC", text).casefold()).strip()


@lru_cache(maxsize=1)
def vocabulary():
    terms = {**TERMS, **SIGNALS}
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


def _matches(text):
    text = clean(text)
    positive, negative = set(), set()
    matches = [(m.start(), m.end(), key) for key, regex in vocabulary().items()
               for m in regex.finditer(text)]
    # Negation continues across a coordinated list, but stops at a new clause.
    last, last_span, negated = -1, (-1, -1), False
    for start, end, key in sorted(matches, key=lambda hit: (hit[0], -hit[1])):
        same_signal_span = (start, end) == last_span and key in SIGNALS
        if start < last and not same_signal_span:
            continue
        if not same_signal_span:
            shared = negated and re.fullmatch(r"\s*(?:(?:模式|主题|背景)?(?:和|或|以及|、)|and|or|nor)\s*",
                                              text[last:start])
            negated = bool(shared or NEG.search(text[:start]))
        (negative if negated else positive).add(key)
        last, last_span = end, (start, end)
        if key == "data-dense-dashboard" and "dashboard" in text[start:end]:
            (negative if negated else positive).add("dashboard")
    return positive, negative


def features(text):
    positive, negative = _matches(text)
    return positive - SIGNALS.keys(), negative - SIGNALS.keys()


def task(positive):
    return next((key for key in TERMS if key in WORKFLOWS and key in positive), None)


# A navigation noun needs a destination relation. Verbs with a direct
# object accept determiners, not arbitrary intervening topic words.
_LINK_PREFIX = re.compile(
    r"(?:\b(?:(?:hyper)?links?|linking|shortcut|button|redirect|navigate|go|back|return)"
    r"(?:\s+back)?\s+(?:to|for|towards?)\s+(?:[\w'’]+\s+){0,5}"
    r"|\b(?:open|visit|access)\s+(?:(?:the|our|their|its|your|this|an?)\s+"
    r"(?:[\w'’]+\s+){0,3})?"
    r"|(?:跳转到?|指向|访问|回到?|返回|前往|跳回|打开|跳至|链接(?:到|至))"
    r"[^的，。；,;]{0,8})$")
_LINK_SUFFIX = re.compile(
    r"^(?:\s+(?:(?:hyper)?links?|shortcut|url|address|button)\b"
    r"|\s*(?:的)?(?:超?链接|入口|网址|地址|快捷方式|(?:跳转)?按钮))")


def _marketing_reference(text):
    """A destination of navigation is not necessarily the requested screen."""
    text = clean(text)
    matches = list(vocabulary()["marketing"].finditer(text))
    return bool(matches) and all(
        _LINK_PREFIX.search(text[max(0, m.start()-80):m.start()]) or
        _LINK_SUFFIX.search(text[m.end():])
        for m in matches)


def _intent(text):
    positive, negative = _matches(text)
    signals = (positive - negative) & SIGNALS.keys()
    suppress_undo = "undo" in negative
    positive -= SIGNALS.keys()
    negative -= SIGNALS.keys()
    if "marketing" in positive and _marketing_reference(text):
        positive.discard("marketing")
    # An explicit target in the leading clause outranks incidental controls
    # elsewhere (e.g. dashboard with a settings flyout). Keep explicit
    # landing-page requests and within-clause precedence intact.
    if len(positive & WORKFLOWS.keys()) > 1 and "marketing" not in positive:
        head = re.split(r"[,;:，；：。]|\b(?:with|including|featuring)\b|(?:包含|带有|附带|并支持|并提供)", clean(text), 1)[0]
        primary = (features(head)[0] & positive & WORKFLOWS.keys()) - {"app"}
        if primary:
            positive -= (WORKFLOWS.keys() - primary)
    # Explicit screen types take priority over operations mentioned inside
    # them. A generic app, however, can be refined by its data and actions.
    if task(positive) in (None, "app"):
        timed = "intervals" in signals or {"start", "end_time"} <= signals
        if timed and "overlap" in signals and "schedule" not in negative:
            positive.add("schedule")
        elif ("records" in signals and signals & {"edit", "remove", "destroy"}
              and "admin" not in negative):
            positive.add("admin")
        elif {"message", "compose"} <= signals and "chat" not in negative:
            positive.add("chat")
        elif (("find" in signals and signals & {"edit", "remove", "destroy", "retain"})
              or {"capture", "submit"} <= signals) and "app" not in negative:
            positive.add("app")
    if suppress_undo:
        signals.discard("remove")
    return positive, negative, signals


def _interaction_tip(signals):
    """Read at most one relevant instruction, only for a requested risky action."""
    if "destroy" in signals:
        issue = "Confirmation Dialogs"
    elif "remove" in signals:
        issue = "Undo for Reversible Actions"
    else:
        return None
    try:
        with (UPSTREAM / "data/ux-guidelines.csv").open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                if row.get("Issue") == issue:
                    advice = " ".join((row.get("Do") or "").split())
                    if advice and len(advice) <= 240:
                        return advice
                    break
    except (OSError, UnicodeError, csv.Error):
        # Optional guidance may be unavailable in another corpus revision.
        return None
    return None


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


def expand_exclusions(negative):
    out = set(negative)
    if "neon" in out:
        out.add("cyberpunk-ui")
    if "glassmorphism" in out:
        out.add("liquid-glass")
    if "motion" in out:
        out.update({"motion-driven", "kinetic-typography", "parallax-storytelling"})
    return out


# Audience and presentation cues can guide composition without naming a product.
# Keep matching on the original brief: translations expand unrelated concepts.
_DIRECTIONS = (
    ("editorial", r"\b(?:editorial|typeface|typography|specimen|print inspired|paper texture)\b|字体发布|试字|字形样张|编辑排版|纸张质感|杂志感",
     "Let the specimen or lead story set the type scale. Use an asymmetric grid, fine rules and a quiet reading column.", "#943A24"),
    ("refined", r"\b(?:luxury|premium|bespoke|exclusive|understated)\b|高端|奢华|精品|私人定制|低调精致",
     "Give one signature image or detail room to breathe. Use restrained type contrast and generous margins.", "#72532C"),
    ("precision", r"\b(?:operators?|technicians?|industrial|high density|control room)\b|操作员|调度员|工程师|工业|高密度|中控",
     "Align units and tabular figures in compact rows. Reserve strong colour for exceptions and keep actions beside readings.", None),
    ("assurance", r"\b(?:trusted|reassuring|clinical|accessible|older adults|seniors|patients?)\b|可信|安心|严谨|适老|老年|患者|无障碍",
     "Use high-contrast labels, spacious controls and plain language. Show the consequence beside each decision.", "#175677"),
    ("welcoming", r"\b(?:residents?|neighbou?rhood|volunteers?|nonprofit|friendly|welcoming|community service)\b|居民|邻里|志愿者|公益|亲切|温暖|社区服务",
     "Use open groups and a human headline. Lead with practical details, legible labels and one clear invitation.", "#225842"),
    ("expressive", r"\b(?:playful|energetic|youthful|festive)\b|俏皮|活泼|富有活力|节庆感",
     "Build rhythm with bold type and one recurring shape. Keep interactive controls quiet and predictable.", "#663AAA"),
)


def visual_direction(raw, route):
    text = clean(raw)
    for name, pattern, guidance, hue in _DIRECTIONS:
        if any(not NEG.search(text[:m.start()]) for m in re.finditer(pattern, text)):
            return name, guidance, hue
    if route in ("monitor", "dashboard", "admin"):
        return _DIRECTIONS[2][0], _DIRECTIONS[2][2], None
    return None


def decide(raw, translated, lookup):
    positive, negative, signals = _intent(raw)
    # Dictionary expansion only fills gaps. It must never resurrect a negated term.
    if not task(positive) and not negative.intersection(WORKFLOWS):
        translated_tasks = features(translated)[0].intersection(WORKFLOWS)
        if _marketing_reference(raw) or _marketing_reference(translated):
            translated_tasks.discard("marketing")
        positive.update(translated_tasks)
    route = task(positive)
    def candidates(subject):
        result = lookup(subject)
        if isinstance(result, str):
            return [result]
        return result or ()

    def best(subject):
        return next(iter(candidates(subject)), None)
    mode = {m for m in ("light", "dark") if m in positive}
    mode.update({"light": "dark", "dark": "light"}[m] for m in negative if m in ("light", "dark"))
    styles = positive - WORKFLOWS.keys() - {"dark", "light", "motion", "gradient", "neon"}
    if len(mode) > 1 or positive & negative or len(styles) > 1:
        raise ValueError("conflicting requirements. Specify one appearance and one target style.")
    preferred = next(iter(styles), None)
    negative = expand_exclusions(negative)
    if preferred in negative:
        raise ValueError("conflicting style and effect requirements.")
    def strip_negated(text):
        cleaned = text
        vocab = vocabulary()
        for key in sorted(negative):
            pat = vocab.get(key)
            if pat:
                cleaned = pat.sub(" ", cleaned)
        return re.sub(r"\s+", " ", cleaned).strip()

    def norm_words(text):
        return {
            w[:-1] if len(w) >= 5 and w.endswith("s") and not w.endswith("ss") else w
            for w in re.findall(r"[a-z]{4,}", clean(text))
        }

    # A shared audience, delivery channel or form field is weak evidence.
    # A single distinctive product noun (hotel, patient...) still matters.
    weak = norm_words("social media community online local service public people group team "
                      "form builder portal website site content form input name field link "
                      "product project design system tool platform page mobile desktop "
                      "login sign user screen application landing marketing text editor "
                      "sample interface personal live data information dashboard management "
                      "open source update event account detail volunteer resident")

    def grounded(subject, words):
        best_match, score = None, 0
        for label in candidates(subject) if subject and words else ():
            common = words & norm_words(label)
            strength = len(common - weak)
            if strength and strength > score:
                best_match, score = label, strength
        return best_match

    industry = industry_seed(clean(raw))
    evidence = "workflow" if route else "catalog"
    if route:
        seed = WORKFLOWS[route][0]
        if route == "schedule":
            # Anchor the catalog to time planning even if a prominent
            # industry word scores higher in free-text product search.
            evidence = "workflow + time intervals"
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
                             r"booking|bookings|appointment|appointments|reservation|reservations|"
                             r"chat|messaging|account|page|screen|mobile|desktop|app|application)\b",
                             " ", clean(translated)).strip()
            generic_words = {"dashboard", "management", "system", "platform",
                             "tool", "app", "service", "general", "online",
                             "record", "records", "rows", "entries", "table",
                             "data", "search", "filter", "archive", "edit",
                             "booking", "appointment", "reservation", "chat", "messaging"}
            generic_norm = norm_words(" ".join(generic_words))
            lookup_subject = strip_negated(subject or translated)
            candidate = grounded(lookup_subject, norm_words(lookup_subject) - generic_norm)
            if candidate and candidate.lower() != seed.lower():
                seed, evidence = candidate, "workflow + catalog"
        elif route == "marketing" and "schedule" in positive:
            seed = WORKFLOWS["schedule"][0]
            evidence = "workflow + time intervals"
        elif route == "marketing":
            # Remove delivery format before matching the industry (a website
            # about a dashboard still needs a landing layout).
            subject = strip_negated(vocabulary()["marketing"].sub(" ", clean(translated)))
            candidate = grounded(subject, norm_words(subject))
            if candidate:
                seed = candidate
                evidence = "workflow + catalog"
    else:
        seed = industry or best(translated)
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
    plan = dict(route=route, seed=seed, style=style, explicit=bool(preferred),
                evidence=evidence,
                mismatch=bool(generic and content and route not in ("settings", "auth", "panel", "editor", "docs")),
                mode=next(iter(mode), None), avoid=sorted(negative))
    direction = visual_direction(raw, route)
    if direction:
        name, guidance, hue = direction
        plan["direction"] = f"{name.title()} — {guidance}"
        # Only colour an unanchored recommendation. A supplied brand, named
        # style, industry match or colour instruction always wins.
        if route == "marketing" and not preferred and evidence == "workflow":
            styles = ("flat-design", "minimalism-and-swiss-style")
            plan["style"] = next((s for s in styles if s not in negative), None)
        if (hue and evidence == "workflow" and not preferred and
                not re.search(r"#[\da-f]{3,8}\b|\b(?:colou?r|palette|red|orange|blue|green|yellow|purple|pink|gold|teal|cyan|indigo|monochrome)\b|配色|红|橙|黄|绿|青|蓝|紫|金色|单色|黑白", raw, re.I)):
            plan["suggested_ink"] = hue
            if not plan["mode"]:
                plan["mode"] = "light"
    if route in ("app", "admin", "schedule", "booking", "commerce", "editor", "chat"):
        tip = _interaction_tip(signals)
        if tip:
            plan["interaction"] = tip
    return plan


def page_text(page, plan, original):
    positive, _, _ = _intent(page)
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
    # The CLI calls this field Sections, persisted MASTER uses Section Order.
    notes = []
    if plan.get("direction") and "- **Direction:**" not in text:
        notes.append("- **Direction:** " + plan["direction"])
    if route and route in FIRST_SCREEN and "- **First Screen:**" not in text:
        notes.append("- **First Screen:** " + FIRST_SCREEN[route])
    if plan.get("interaction") and "- **UX (ux-guidelines.csv):**" not in text:
        notes.append("- **UX (ux-guidelines.csv):** " + plan["interaction"])
    if notes:
        text = re.sub(r"(?m)^(- \*\*Section(?:s| Order):\*\* .*)$",
                      lambda m: "\n".join([m.group(1), *notes]), text, count=1)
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
    if opts.get("brand") or plan.get("suggested_ink"):
        scripts_dir = str(Path(__file__).resolve().parent)
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import color_science
        resolved_mode = mode or ("dark" if ds._palette_is_dark({"Background": colors["background"]}) else "light")
        derived = color_science.derive_brand_palette(opts.get("brand") or plan["suggested_ink"], mode=resolved_mode)
        states, tonal = derived.pop("states"), derived.pop("tonal")
        if opts.get("brand"):
            system["brand_states"], system["brand_tonal"] = states, tonal
        else:
            derived["notes"] = "Suggested colours from the visual direction. Keep existing brand tokens."
            # One brand hue for both links and actions, retaining semantic colours.
            derived["accent"] = derived["cta"] = derived["primary"]
            derived["on_accent"] = derived["on_cta"] = derived["on_primary"]
        system["colors"].update(derived)
        system["color_mode"] = resolved_mode
    return ds, system


def marked_page(text, name, fingerprint):
    """Use the same marker format for new pages and existing raw drafts."""
    text = re.sub(r"(?m)^<!-- design-(page|generation): .* -->\n?", "", text)
    label = name.replace("-->", "-- >")
    return (text.rstrip("\n") + f"\n\n<!-- design-page: {label} -->\n"
            f"<!-- design-generation: {fingerprint} -->\n")


def _brand_css_block(system):
    states = system.get("brand_states") or {}
    tonal = system.get("brand_tonal") or {}
    if not states and not tonal:
        return ""
    lines = ["/* Brand tonal ramp and interaction state tokens (OKLCH, WCAG verified) */", ":root {"]
    for key, val in states.items():
        lines.append(f"  --color-{key.replace('_', '-')}: {val};")
    for stop, val in tonal.items():
        lines.append(f"  --color-brand-{stop}: {val};")
    lines.append("}")
    return "\n".join(lines)


def render(plan, opts, *, cached=None, share=False, warnings=False, fingerprint=None):
    ds, system = generate(plan, opts, cached)
    fmt = opts.get("tokens")
    tokens = ds.build_design_tokens(system) if fmt else None
    if tokens is not None and (system.get("brand_states") or system.get("brand_tonal")):
        color_group = tokens.setdefault("color", {})
        if system.get("brand_tonal"):
            color_group["brand"] = {
                stop: {"$value": val, "$type": "color"}
                for stop, val in system["brand_tonal"].items()
            }
        if system.get("brand_states"):
            color_group["state"] = {
                key.replace("_", "-"): {"$value": val, "$type": "color"}
                for key, val in system["brand_states"].items()
            }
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
        brand_css = _brand_css_block(system)
        if brand_css:
            output = output.rstrip("\n") + "\n\n" + brand_css + "\n"
    elif fmt == "dtcg":
        output = ds.format_tokens_dtcg(tokens)
    else:
        output = tune_text(ds.format_markdown(system), plan)
    persist_css = fmt == "css" and opts.get("persist") and opts.get("brand")
    if share or warnings or persist_css:
        packet = {"output": output}
        if persist_css:
            packet["brand_css"] = brand_css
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
