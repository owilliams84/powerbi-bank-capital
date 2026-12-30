"""Pages drawn by HTML Content Secure, the certified AppSource visual, with movement in CSS.

A page keeps one copy of its markup, as templates with {slots}. dax() turns a template into a DAX
string expression for the measure; fill() completes the same template in Python, so the page can be
drawn and checked without Power BI. check() holds the finished HTML to the visual's published
rules: https://html-content.com/docs/sanitization, version 2.0.

The visual allows no scripts and nothing from outside. Movement is CSS keyframes that only say
where things start, so the finished picture is the default and "reduce motion" gets it at once.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser

from milestone_pbir import CARD, RULE, Fields, colour, lit, no_chrome, obj, visual

# HTML Content Secure (HTML Content (lite) before version 2.0). Certified, free, from AppSource.
HTML_VISUAL = "htmlContent443BE3AD55E043BF878BED274D3A6865"

# Only what these pages use is listed.
ALLOWED_TAGS = {"div", "h1", "h2", "p", "span", "b", "i", "br", "svg", "polyline", "text"}
ALLOWED_ATTRS = {"class", "style", "title", "role", "aria-label",
                 "width", "height", "viewbox", "points", "x", "y"}
ALLOWED_AT_RULES = {"media", "keyframes"}
BLOCKED_CSS = re.compile(r"url\(|expression\(|attr\(|behavior\s*:|javascript:|vbscript:|data:|progid:", re.I)

BASE_CSS = """
* { box-sizing: border-box; }
#htmlContent { font-family: "Segoe UI", sans-serif; color: #3A3A3C; }
h1, h2, p { margin: 0; }
h1 { font-size: 28px; line-height: 1.25; font-weight: 600; color: #000000; }
.sub { margin-top: 4px; font-size: 15px; line-height: 1.4; }
.panel { position: relative; padding: 12px 18px; }
h2 { font-size: 17px; line-height: 1.35; font-weight: 600; color: #000000; }
.note { margin: 1px 0 8px; font-size: 13px; line-height: 1.4; color: #636366; }
.row { display: flex; align-items: center; height: 27px; font-size: 14px; }
.row span { flex: 1; }
.row span i { display: block; height: 14px; background: #C7C7CC; }
.row b { text-align: right; font-weight: 600; color: #000000; }
""".strip()
STILL = "@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }"


def dax(template: str, **expr: str) -> str:
    """The template as one DAX string expression, each {slot} replaced by the DAX given for it."""
    out, used = [], set()
    for i, part in enumerate(re.split(r"\{(\w+)\}", template)):
        if i % 2:
            out.append(expr[part])
            used.add(part)
        elif part:
            assert '"' not in part, part
            out.append(f'"{part}"')
    assert used == set(expr), f"unused {set(expr) - used}"
    return " & ".join(out)


def fill(template: str, **value) -> str:
    """The template as finished HTML."""
    return re.sub(r"\{(\w+)\}", lambda m: str(value[m[1]]), template)


# en-US is pinned in every FORMAT so a width can never come out as "80,1" on another locale.
def fmt(e: str, pattern: str = "0") -> str:
    return f'FORMAT({e}, "{pattern}", "en-US")'


def rounded(x: float, places: int = 0) -> str:
    """FORMAT's rounding, halves away from zero, without the comma. Refuses a value so close to a
    half that the two engines could round it differently."""
    scaled = abs(x) * 10 ** places
    assert abs(scaled % 1 - 0.5) > 1e-9 or scaled * 2 == int(scaled * 2), x
    n = int(scaled + 0.5) / 10 ** places
    return ("-" if x < 0 and n else "") + f"{n:.{places}f}"


def html(name, x, y, w, h, z, entity: str, measure: str, css: str, alt: str, empty: str, card: bool = True) -> dict:
    # One line, and no single quotes: the setting is stored as a quoted literal in visual.json.
    css = " ".join(css.split("\n"))
    assert "'" not in css
    chrome = no_chrome()
    if card:
        chrome["background"] = obj(show=lit(True), color=colour(CARD), transparency=lit(0.0))
        chrome["border"] = obj(show=lit(True), color=colour(RULE), radius=lit(4))
    chrome["general"] = obj(altText=lit(alt))
    return visual(
        name, HTML_VISUAL, x, y, w, h, z,
        query={"queryState": {"content": {"projections": [Fields(entity).m(measure)]}}},
        objects={
            "stylesheet": obj(stylesheet=lit(css)),
            "contentFormatting": obj(noDataMessage=lit(empty)),
            # Without this the visual treats the report as one made in version 1.6 and applies the
            # old version's default styles.
            "compatibility": obj(legacyRendering=lit(False)),
        },
        container=chrome)


class _Rules(HTMLParser):
    def __init__(self):
        super().__init__()
        self.open: list[str] = []

    def handle_starttag(self, tag, attrs):
        assert tag in ALLOWED_TAGS, f"<{tag}> is not one of the tags checked against the rules"
        for name, value in attrs:
            assert name in ALLOWED_ATTRS and not BLOCKED_CSS.search(value or ""), (tag, name, value)
        if tag != "br":
            self.open.append(tag)

    def handle_endtag(self, tag):
        assert self.open and self.open.pop() == tag, f"unbalanced </{tag}>"


def check(html_text: str) -> None:
    p = _Rules()
    p.feed(html_text)
    p.close()
    assert not p.open, p.open


def check_css(css: str) -> None:
    assert not BLOCKED_CSS.search(css)
    assert set(re.findall(r"@([\w-]+)", css)) <= ALLOWED_AT_RULES


def checks_query(heading: str, rows: list[tuple[str, str, str]]) -> str:
    """A DAX query comparing each (label, expression) with the text worked out in Python."""
    lines = []
    for label, expression, text in rows:
        literal = text.replace('"', '""')
        lines.append(f'ROW("Check", "{label}", "Pass", {expression} == "{literal}")')
    return heading + "\nEVALUATE\nUNION(\n    " + ",\n    ".join(lines) + "\n)\n"


def preview(nodes: list[dict], text: dict[str, str]) -> str:
    """The page's HTML visuals in place on a 1440 x 900 canvas, for looking at in a browser."""
    boxes = []
    for v in nodes:
        if v["visual"]["visualType"] != HTML_VISUAL:
            continue
        pos, name = v["position"], v["visual"]["query"]["queryState"]["content"]["projections"][0]["nativeQueryRef"]
        css = v["visual"]["objects"]["stylesheet"][0]["properties"]["stylesheet"]["expr"]["Literal"]["Value"][1:-1]
        card = "border" in v["visual"]["visualContainerObjects"] and \
            v["visual"]["visualContainerObjects"]["border"][0]["properties"]["show"]["expr"]["Literal"]["Value"] == "true"
        page = ("<!doctype html><style>body{margin:0}#htmlViewer{width:100vw;height:100vh;overflow:auto}</style>"
                f"<style>{css}</style><div id='htmlViewer'><div id='htmlContent'><div>{text[name]}</div></div></div>")
        boxes.append(f'<iframe title="{name}" srcdoc="{page.replace("&", "&amp;").replace(chr(34), "&quot;")}" '
                     f'style="position:absolute;left:{pos["x"]}px;top:{pos["y"]}px;width:{pos["width"]}px;'
                     f'height:{pos["height"]}px;box-sizing:border-box;border:{"1px solid #E5E5EA" if card else "0"};'
                     f'border-radius:4px;background:{"#fff" if card else "transparent"}"></iframe>')
    return ("<!doctype html><meta charset='utf-8'><body style='margin:0;width:1440px;height:900px;background:#F5F5F7;"
            "position:relative'><div style='height:60px;background:#000'></div>" + "".join(boxes))
