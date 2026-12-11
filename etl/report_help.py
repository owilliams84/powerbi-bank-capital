"""report_help - an About page and a How to use page for a generated Power BI report.

Pilot for the Milestone library (milestone_pbir.py), kept generic so it can move there as is:
every report-specific fact comes in as arguments, and the parts that would otherwise go stale
are read at build time:

* the glossary and the colour key come from the model's own measure descriptions (TMDL), so a
  renamed measure or a changed RAG band changes the guide on the next build;
* the "what's on this page" lists come from the titles of the visuals the generator just built;
* the data coverage line is a measure, so it is right after every refresh;
* the interaction notes live next to the page code that creates those interactions.

Uses milestone_pbir's report helpers (pass the module in as `mp`) with whatever colour tokens
the report set on it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path


# ---------------------------------------------------------------------------------- model text
@dataclass
class MeasureDoc:
    name: str
    folder: str
    description: str
    hidden: bool


def measure_docs(tmdl: Path | list[Path]) -> list[MeasureDoc]:
    """Measures in file order with their description, display folder and hidden flag. Pass one
    TMDL table file or several (they are read in the order given)."""
    if isinstance(tmdl, (list, tuple)):
        return [m for t in tmdl for m in measure_docs(t)]
    out: list[MeasureDoc] = []
    doc: list[str] = []
    cur: MeasureDoc | None = None
    for raw in tmdl.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("///"):
            doc.append(line[3:].strip())
            continue
        m = re.match(r"measure ('(?:[^']|'')+'|[^ =]+)\s*=", line)
        if m and raw.startswith("\tmeasure"):
            name = m.group(1).strip("'").replace("''", "'")
            cur = MeasureDoc(name, "", " ".join(doc), False)
            out.append(cur)
        elif cur and raw.startswith("\t\t") and not raw.startswith("\t\t\t"):
            if line == "isHidden":
                cur.hidden = True
            elif line.startswith("displayFolder:"):
                cur.folder = line.split(":", 1)[1].strip()
        doc = []          # a description belongs only to the line straight after it
    return out


def split_columns(groups: list[tuple[str, list]], n: int) -> list[list[tuple[str, list]]]:
    """Folders in order, cut into at most n columns of about the same number of lines (a folder
    heading counts as a line). A folder is never split across columns."""
    target = sum(len(g[1]) + 1 for g in groups) / n
    cols: list[list] = [[]]
    size = 0
    for g in groups:
        lines = len(g[1]) + 1
        if cols[-1] and size + lines / 2 > target and len(cols) < n:
            cols.append([])
            size = 0
        cols[-1].append(g)
        size += lines
    return cols


def chart_titles(visuals: list[dict]) -> list[str]:
    """Titles of the data visuals on a page, in reading order (top to bottom, left to right)."""
    data_types = {"lineChart", "barChart", "columnChart", "donutChart", "scatterChart", "pivotTable", "tableEx"}
    rows = []
    for v in visuals:
        if v["visual"]["visualType"] not in data_types:
            continue
        t = v["visual"].get("visualContainerObjects", {}).get("title", [{}])[0].get("properties", {}).get("text", {})
        lit = t.get("expr", {}).get("Literal", {}).get("Value")
        if lit:
            rows.append((v["position"]["y"] // 40, v["position"]["x"], lit.strip("'")))
    return [r[2] for r in sorted(rows)]


# ---------------------------------------------------------------------------------- visuals
@dataclass
class Theme:
    text: str
    muted: str
    rule: str
    card: str
    primary: str
    on_primary: str
    soft: str
    good: str
    neutral: str
    bad: str


def run(text, size=9.5, color=None, bold=False, theme: Theme | None = None):
    return {"text": text, "size": size, "color": color or (theme.text if theme else "#1F2937"), "bold": bold}


def panel(mp, theme: Theme, name, x, y, w, h, z, paragraphs, background=None):
    """A white card holding paragraphs of runs, with the report's border and radius."""
    node = mp.textbox(name, x, y, w, h, z, paragraphs, background=background or theme.card)
    vco = node["visual"]["visualContainerObjects"]
    vco["border"] = mp.obj(show=mp.lit(True), color=mp.colour(theme.rule), radius=mp.lit(8))
    vco["padding"] = mp.obj(top=mp.lit(12.0), bottom=mp.lit(10.0), left=mp.lit(16.0), right=mp.lit(16.0))
    return node


def link_button(mp, theme: Theme, name, x, y, w, h, z, text, *, page=None, url=None, filled=True):
    """A button that opens a report page or a web address."""
    node = mp.action_button(name, x, y, w, h, z, text, None,
                            fill=theme.primary if filled else theme.card,
                            text_colour=theme.on_primary if filled else theme.primary,
                            outline=theme.primary)
    link = {"show": mp.lit(True)}
    if page:
        link.update(type=mp.lit("PageNavigation"), navigationSection=mp.lit(page))
    else:
        link.update(type=mp.lit("WebUrl"), webUrl=mp.lit(url))
    node["visual"]["visualContainerObjects"]["visualLink"] = [{"properties": link}]
    return node


def bullets(items: list[str], theme: Theme, size=9.5) -> list[list[dict]]:
    return [[run("•  ", size, theme.primary, True, theme), run(t, size, theme.text, False, theme)] for t in items]


def heading(text: str, theme: Theme, size=11.0) -> list[dict]:
    return [run(text, size, theme.text, True, theme)]


def blank(size=5.0) -> list[dict]:
    return [{"text": " ", "size": size, "color": "#FFFFFF"}]


def text_height(paragraphs: list[list[dict]], width: int) -> int:
    """A generous estimate of the height a panel's paragraphs need at `width` px (padding
    included), calibrated on Desktop renders: a character is about 0.53 x its point size wide, a
    line about 1.55 x its point size tall, and an empty spacer paragraph still takes about 13px
    whatever size it is given. Errs high (about 15%), since Power BI clips text silently and a
    word that will not fit wraps whole."""
    usable = width - 32
    total = 24.0
    for para in paragraphs:
        size = max(r.get("size", 9.5) for r in para)
        text = "".join(r["text"] for r in para)
        if not text.strip():
            total += 13
            continue
        lines = max(1, -(-int(len(text) * 0.53 * size * 1.15) // usable))
        total += lines * 1.55 * size
    return int(total * 1.15)


@dataclass
class PageInfo:
    """What the About page says about one report page, and what the guide says about using it."""
    name: str            # PBIR page name, for the navigation button
    title: str           # display name
    ref: str             # e.g. "01"
    question: str        # the question the page answers
    audience: str
    visuals: list[str]   # titles of the visuals on it (chart_titles)
    how_to: list[str] = field(default_factory=list)   # interactions on this page


@dataclass
class ReportInfo:
    purpose: str                 # one sentence: what the report is for
    audience: str
    data_notes: list[str]        # what the data is (source, currency, definitions, caveats)
    built_from: str              # one sentence on how it was made
    links: list[tuple[str, str]] # (label, url) shown as buttons
    coverage_measure: str        # measure returning the data coverage line
    getting_around: list[str]
    filtering: list[str]
    colour_notes: list[str]      # added after the RAG bands read from the model


def about_page(mp, theme: Theme, masthead, page_name, guide_name, info: ReportInfo,
               pages: list[PageInfo], fields=None, *, width: int | None = None,
               definitions_page: str | None = None) -> tuple[dict, list[dict]]:
    """Page 00: what the report answers, a card per page with a button to it, the data, and links.

    Up to four pages get tall cards that also list the visuals on the page; five or more get two
    rows of short cards (question, audience and the button). `width` is the canvas width (default
    milestone_pbir's). With `definitions_page`, a second button next to "How to use" opens it."""
    W = width or mp.CANVAS_W
    inner = W - 48                    # 24px margins
    s = "About"
    v = masthead(s, "About this report", "00 / ABOUT", period_measure=info.coverage_measure, period_width=900)
    v.append(mp.textbox(f"vPurpose{s}", 16, 128, 900, 50, 95,
                        [[run(info.purpose, 11.0, theme.text, False, theme)]]))
    v.append(link_button(mp, theme, f"vToGuide{s}", W - 244, 74, 220, 40, 96, "How to use this report →", page=guide_name))
    if definitions_page:
        v.append(link_button(mp, theme, f"vToDefs{s}", W - 244, 122, 220, 36, 97, "Definitions →",
                             page=definitions_page, filled=False))

    n, gap, x0, top = len(pages), 21, 24, 196
    compact = n > 4
    per_row = (n + 1) // 2 if compact else n
    w = (inner - gap * (per_row - 1)) // per_row
    h = 162 if compact else 330
    for i, p in enumerate(pages):
        row, col = divmod(i, per_row)
        x, y = x0 + col * (w + gap), top + row * (h + 16)
        paras = [[run(p.ref + "  ", 9.0, theme.primary, True, theme), run(p.title.upper(), 9.0, theme.muted, True, theme)],
                 blank(4),
                 [run(p.question, 11.5 if compact else 13.0, theme.text, True, theme)],
                 blank(4),
                 [run("For: ", 9.5, theme.muted, True, theme), run(p.audience, 9.5, theme.muted, False, theme)]]
        if not compact:
            paras += [blank(6), heading("On this page", theme, 9.5)] + bullets(p.visuals, theme, 9.5)
        v.append(panel(mp, theme, f"vCard{p.ref}{s}", x, y, w, h, 100 + i, paras))
        bw, bh = (130, 30) if compact else (160, 36)
        v.append(link_button(mp, theme, f"vGo{p.ref}{s}", x + w - bw - 14 if compact else x + 16, y + h - bh - 14 if compact else y + h - 52,
                             bw, bh, 120 + i, "Open page →", page=p.name, filled=False))

    low = 552 if compact else 542
    low_h = 876 - low
    built_w = 476
    data_w = inner - built_w - 16
    data = [heading("The data", theme)] + [blank(5)] + bullets(info.data_notes, theme, 10.5)
    v.append(panel(mp, theme, f"vData{s}", 24, low, data_w, low_h, 140, data))
    built = [heading("How it was built", theme), blank(5), [run(info.built_from, 10.5, theme.text, False, theme)]]
    bx = 24 + data_w + 16
    v.append(panel(mp, theme, f"vBuilt{s}", bx, low, built_w, low_h, 141, built))
    for i, (label, url) in enumerate(info.links):   # in the order given, stacked from the panel's middle down
        ly = low + 178 + i * 48
        v.append(link_button(mp, theme, f"vLink{i}{s}", bx + 16, ly, 260, 36, 150 + i, label + " ↗",
                             url=url, filled=False))
    pg = mp.page(page_name, "About")
    pg["width"] = W
    return pg, v


def guide_page(mp, theme: Theme, masthead, page_name, info: ReportInfo, pages: list[PageInfo],
               measures: list[MeasureDoc], rag_folder="RAG", *, width: int | None = None,
               definitions_page: str | None = None) -> tuple[dict, list[dict]]:
    """Page 00b: getting around, filtering, each page's interactions, the colour key and, when the
    report has no Definitions page of its own, a glossary read from the measure descriptions.

    With `definitions_page` the glossary is left out (the Definitions page is the glossary), the
    four blocks run the full height and a button opens Definitions."""
    W = width or mp.CANVAS_W
    inner = W - 48
    s = "Guide"
    v = masthead(s, "How to use this report", "00 / HOW TO USE", period_measure=None)
    intro = ("Everything on this page is generated with the report. Every measure is defined on the Definitions page, "
             "read from the model itself." if definitions_page else
             "Everything on this page is generated with the report: the colour key and the glossary are read "
             "from the model's own measure descriptions.")
    v.append(mp.textbox(f"vIntro{s}", 16, 100, 1100, 30, 95, [[run(intro, 9.5, theme.muted, False, theme)]]))
    if definitions_page:
        v.append(link_button(mp, theme, f"vToDefs{s}", W - 244, 92, 220, 36, 96, "Definitions →",
                             page=definitions_page, filled=False))

    # widths share the inner width less three 16px gaps; the per-page notes get the most room.
    # With no glossary below, the text is a size larger and the blocks are only as tall as the
    # longest needs, rather than boxes running the page's full height half empty.
    top, gap = 140, 16
    fs = 10.0 if definitions_page else 9.0
    base = [300, 340, 400, 304]
    widths = [b * (inner - 3 * gap) // sum(base) for b in base]
    widths[2] += (inner - 3 * gap) - sum(widths)
    rag = [m for m in measures if m.folder == rag_folder and not m.hidden]
    colour = [heading("What the colours mean", theme), blank(4)]
    for m in rag:
        bands = re.findall(r"(\d) (Green|Amber|Red) \(([^)]*)\)", m.description)
        if not bands:
            continue
        colour.append([run(m.name.replace(" RAG", ""), 9.5, theme.text, True, theme)])
        colour.append([run(f"{w_} {b}   ", fs, {"Green": theme.good, "Amber": theme.neutral, "Red": theme.bad}[w_], True, theme)
                       for _, w_, b in bands])
        colour.append(blank(3))
    colour += bullets(info.colour_notes, theme, fs)
    per_page = [heading("On each page", theme), blank(4)]
    for p in pages:
        per_page.append([run(f"{p.ref}  {p.title}", 9.5, theme.primary, True, theme)])
        per_page += bullets(p.how_to, theme, fs)
        per_page.append(blank(3))
    blocks = [
        [heading("Getting around", theme), blank(4)] + bullets(info.getting_around, theme, fs),
        [heading("Filtering", theme), blank(4)] + bullets(info.filtering, theme, fs),
        per_page,
        colour,
    ]
    if definitions_page:
        h = min(876 - top, max(text_height(b, w) for b, w in zip(blocks, widths)) + 24)
    else:
        h = 420
    x = 24
    for i, (paras, w) in enumerate(zip(blocks, widths)):
        v.append(panel(mp, theme, f"vBlock{i}{s}", x, top, w, h, 100 + i, paras))
        x += w + gap

    if not definitions_page:
        gloss = [m for m in measures if not m.hidden and m.folder != rag_folder and m.description]
        groups: dict[str, list[MeasureDoc]] = {}
        for m in gloss:
            groups.setdefault(m.folder or "Other", []).append(m)
        columns = split_columns(list(groups.items()), 3)
        g_top, g_h = top + h + 16, 876 - (top + h + 16)
        gw = (inner - gap * 2) // 3
        for i, col in enumerate(columns):
            paras = [heading("Glossary" if i == 0 else " ", theme), blank(4)]
            for folder, ms in col:
                paras.append([run(folder.upper(), 8.5, theme.muted, True, theme)])
                for m in ms:
                    paras.append([run(m.name + "  ", 9.0, theme.text, True, theme), run(m.description, 9.0, theme.text, False, theme)])
                paras.append(blank(3))
            v.append(panel(mp, theme, f"vGloss{i}{s}", 24 + i * (gw + gap), g_top, gw, g_h, 200 + i, paras))
    pg = mp.page(page_name, "How to use")
    pg["width"] = W
    return pg, v
