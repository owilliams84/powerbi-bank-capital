"""milestone_dictionary - a Metric definitions page any Milestone report can install.

The page is a data dictionary the model writes about itself. Three calculated tables read
INFO.VIEW.MEASURES() at refresh, so the page lists every measure with the description stored on
it, its formula line by line, what it is built from and what calls it - and cannot drift from the
model. First built on Superstore-Sales (etl/dictionary_model.py); this is that page as a kit.

    import milestone_dictionary as md
    DICTIONARY = md.Config(ref="07 / DEFINITIONS", default_item="Sales", descriptions=DESCRIPTIONS)

    md.install_model(DEFN, DICTIONARY, tag)        # after the project's own TMDL writers
    pg, visuals = md.build_page(DICTIONARY)        # in build_report.py

install_model works on the TMDL already on disk, so it suits a generated model and a hand-written
one alike. It (1) writes each description in Config.descriptions above any measure that has none
and fails if a measure is still undocumented, (2) writes the three tables and the page's own
measure table, (3) registers them in model.tmdl and relationships.tmdl. Safe to run again.

What the engine allows (Desktop 2.160): a calculated table over INFO.VIEW.MEASURES() may read
Name, Table, Description, Expression, DisplayFolder and DataCategory. [FormatString] comes back
empty, and [DataType] or [FormatStringDefinition] fail the refresh with an internal error
(XMStringStore::StringByIndex) although the same expression runs as a query. PATHLENGTH returns
blank for an empty formula, and GENERATESERIES refuses a blank, hence the guard in Model Code.
INFO.USERDEFINEDFUNCTIONS() is refused in a calculated table, so a model with DAX functions
passes them in Config.functions and their rows are written into the table expression.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import milestone_pbir as mb
from milestone_pbir import BODY, CARD, INK, LIGHT, MUTED, colour, column, lit, sort_by

VERSION = "1.0.0"

ENTITY = "Dictionary Metrics"
DICT, CODE, LINEAGE = "Model Dictionary", "Model Code", "Model Lineage"
NBSP4 = "REPT(UNICHAR(160), 4)"
# Stands in for a real '|' while PATHITEM splits on '|'. UNICHAR(7) is refused by the engine.
HOLD = "UNICHAR(8214)"
CODE_FONT = "Consolas"


@dataclass
class Config:
    ref: str = "07 / DEFINITIONS"
    default_item: str = "Sales"                 # the measure selected when the page opens
    descriptions: dict = field(default_factory=dict)   # measure name -> text, for measures with none
    functions: dict = field(default_factory=dict)      # DAX UDFs: name -> (params, body, description)
    slug: str = "Def"
    page_name: str = "pgDefinitions"
    page_display: str = "Definitions"
    title: str = "Metric definitions"


# ================================================================================================
# MODEL
# ================================================================================================


def _indent(text: str, n: int = 1) -> str:
    return "\n".join(("    " * n + line) if line else line for line in text.strip("\n").split("\n"))


def _dax_text(text: str) -> str:
    """A DAX string literal for multi-line text: quotes doubled, line breaks as UNICHAR(10) so
    the literal never spans lines inside TMDL."""
    return " & UNICHAR(10) & ".join('"' + line.replace('"', '""') + '"' for line in text.split("\n"))


def _occurrences(text: str, token: str) -> str:
    return f'DIVIDE(LEN({text}) - LEN(SUBSTITUTE({text}, {token}, "")), LEN({token}))'


def _items(cfg: Config) -> str:
    """Every measure (and function) in one shape. Repeated in each table: a calculated table
    cannot read another one's variable, and reading the metadata three times costs nothing."""
    measures = """
SELECTCOLUMNS(
    INFO.VIEW.MEASURES(),
    "@Item", [Name],
    "@Kind", "Measure",
    "@Folder", IF(LEN([DisplayFolder]) = 0, [Table], [DisplayFolder]),
    "@Description", [Description],
    "@Formula", [Expression],
    "@Category", [DataCategory],
    "@Token", "[" & [Name] & "]"
)"""
    if not cfg.functions:
        return measures
    rows = ",\n".join(
        f'        ("{name}", {_dax_text(text)}, {_dax_text(f"({params}) =>" + chr(10) + _indent(body))})'
        for name, (params, body, text) in cfg.functions.items())
    return f"""
UNION(
{_indent(measures)},
    SELECTCOLUMNS(
        {{
{rows}
        }},
        "@Item", [Value1],
        "@Kind", "Function",
        "@Folder", "Functions",
        "@Description", [Value2],
        "@Formula", [Value3],
        "@Category", "",
        "@Token", [Value1] & "("
    )
)"""


def tables(cfg: Config) -> dict:
    """name -> (doc, [(column, dtype, hidden, format)], dax)"""
    items = _indent(_items(cfg))
    return {
        DICT: (
            "One row per measure, read from the model's own metadata at refresh. Nothing is typed\n"
            "in: a measure added to the model is listed here the next time the model refreshes.",
            [("Item", "string", False, None), ("Kind", "string", False, None),
             ("Folder", "string", False, None), ("Description", "string", False, None),
             ("Draws", "string", True, None), ("Lines", "int64", True, "0")],
            f"""
VAR Items =
{items}
RETURN
    SELECTCOLUMNS(
        Items,
        "Item", [@Item],
        "Kind", [@Kind],
        "Folder", [@Folder],
        "Description", [@Description],
        "Draws", IF([@Category] = "ImageUrl", "an SVG image", ""),
        "Lines", LEN([@Formula]) - LEN(SUBSTITUTE([@Formula], UNICHAR(10), "")) + 1
    )"""),
        CODE: (
            "One row per line of every formula. Splitting the formula into rows is what lets a\n"
            "matrix show it as code and scroll through it. Leading indents are swapped for\n"
            "non-breaking spaces, which a visual would otherwise collapse.",
            [("Item", "string", True, None), ("Line", "int64", False, "0"), ("Code", "string", False, None)],
            f"""
VAR Items =
{items}
VAR Paths =
    SELECTCOLUMNS(
        Items,
        "@Item", [@Item],
        "@Path",
            VAR Raw = SUBSTITUTE(SUBSTITUTE([@Formula], UNICHAR(13), ""), UNICHAR(9), "    ")
            VAR Body = IF(LEFT(Raw, 1) = UNICHAR(10), MID(Raw, 2, LEN(Raw)), Raw)
            RETURN
                SUBSTITUTE(SUBSTITUTE(Body, "|", {HOLD}), UNICHAR(10), "|")
    )
RETURN
    SELECTCOLUMNS(
        GENERATE(Paths, GENERATESERIES(1, MAX(1, COALESCE(PATHLENGTH([@Path]), 1)))),
        "Item", [@Item],
        "Line", [Value],
        "Code", SUBSTITUTE(SUBSTITUTE(PATHITEM([@Path], [Value]), {HOLD}, "|"), "    ", {NBSP4})
    )"""),
        LINEAGE: (
            "One row per (item, item it calls). Found by searching each formula for the other\n"
            "item: '[Name]' for a measure, 'Name(' for a function. A measure's count is reduced by\n"
            "the times that text is really a column of the same name: SUM(Sales[Sales]) contains\n"
            "'[Sales]' and is not a call to the Sales measure.",
            [("Item", "string", False, None), ("Uses", "string", False, None),
             ("Uses Kind", "string", False, None)],
            f"""
VAR Items =
{items}
VAR Callers = SELECTCOLUMNS(Items, "@Caller", [@Item], "@Body", [@Formula])
VAR Called = SELECTCOLUMNS(Items, "@Uses", [@Item], "@UsesKind", [@Kind], "@Find", [@Token])
VAR MeasureNames = SELECTCOLUMNS(INFO.VIEW.MEASURES(), "@M", [Name])
VAR SameNameColumns =
    SELECTCOLUMNS(
        FILTER(INFO.VIEW.COLUMNS(), [Name] IN MeasureNames),
        "@Table", [Table],
        "@Column", [Name]
    )
VAR Calls =
    FILTER(
        CROSSJOIN(Callers, Called),
        VAR Body = [@Body]
        VAR Used = [@Uses]
        VAR Find = [@Find]
        VAR Mentions = {_occurrences("Body", "Find")}
        VAR AsColumn =
            IF(
                [@UsesKind] = "Measure",
                SUMX(
                    FILTER(SameNameColumns, [@Column] = Used),
                    VAR Bare = [@Table] & Find
                    VAR Quoted = "'" & [@Table] & "'" & Find
                    RETURN
                        {_occurrences("Body", "Bare")} + {_occurrences("Body", "Quoted")}
                )
            )
        RETURN
            [@Caller] <> Used && Mentions - AsColumn > 0
    )
RETURN
    SELECTCOLUMNS(Calls, "Item", [@Caller], "Uses", [@Uses], "Uses Kind", [@UsesKind])"""),
    }


def measures(cfg: Config) -> list[dict]:
    one = f"HASONEVALUE('{DICT}'[Item])"
    sel = lambda c: f"SELECTEDVALUE('{DICT}'[{c}])"
    kinds = "measure or function" if cfg.functions else "measure"
    counts = (f'Measures & " measures  |  " & Functions & " functions  |  "' if cfg.functions
              else 'Measures & " measures  |  "')
    M = mb.measure
    return [
        M("Dictionary Item", sel("Item"), None,
          "The one item picked on the Metric definitions page, or blank when the list is\n"
          "filtered to none or many."),
        M("Dictionary Title", f'IF({one}, [Dictionary Item], "Pick a measure from the list")', None,
          "Heading of the definition panel: the name of the picked item."),
        M("Dictionary Meta", f"""
VAR Lines = {sel("Lines")}
RETURN
    IF(
        {one},
        {sel("Kind")} & " in " & {sel("Folder")}
            & IF({sel("Draws")} = "an SVG image", "  |  draws an SVG image")
            & "  |  " & Lines & IF(Lines = 1, " line", " lines") & " of DAX"
    )""", None, "The line under the heading: kind, folder and the length of the formula."),
        M("Dictionary Description", f"""
VAR Words = {sel("Description")}
RETURN
    IF({one}, IF(LEN(Words) = 0, "No description has been written for this one.", Words))""", None,
          "The description stored in the model, exactly as a developer sees it there."),
        M("Dictionary Built From", f"""
VAR Picked = [Dictionary Item]
VAR Calls = FILTER(ALL('{LINEAGE}'), '{LINEAGE}'[Item] = Picked)
VAR N = COUNTROWS(Calls)
RETURN
    IF(
        {one},
        IF(
            N = 0,
            "Built straight from the data. It calls no other {kinds}.",
            "Built from " & N & ": "
                & CONCATENATEX(Calls, '{LINEAGE}'[Uses], ", ", '{LINEAGE}'[Uses Kind], DESC, '{LINEAGE}'[Uses], ASC)
        )
    )""", None, "What the picked item calls directly."),
        M("Dictionary Used By", f"""
VAR Picked = [Dictionary Item]
VAR Callers = FILTER(ALL('{LINEAGE}'), '{LINEAGE}'[Uses] = Picked)
VAR N = COUNTROWS(Callers)
VAR Shown = TOPN(9, Callers, '{LINEAGE}'[Item], ASC)
RETURN
    IF(
        {one},
        IF(
            N = 0,
            "Nothing else calls it. A change here changes this one number.",
            "Called by " & N & ": "
                & CONCATENATEX(Shown, '{LINEAGE}'[Item], ", ", '{LINEAGE}'[Item], ASC)
                & IF(N > 9, " and " & N - 9 & " more", "")
                & ". A change here moves " & IF(N = 1, "that too.", "all of them.")
        )
    )""", None, "What calls the picked item directly: everything a change to it would touch."),
        M("Dictionary Code Line", f"IF({one}, SELECTEDVALUE('{CODE}'[Code]))", None,
          "One line of the picked formula, for the code matrix."),
        M("Dictionary Code Title",
          f'IF({one}, "The formula, as stored in the model", "The formula appears here")', None,
          "Title of the code panel."),
        M("Dictionary Summary", f"""
VAR Every = ALL('{DICT}')
VAR Measures = COUNTROWS(FILTER(Every, '{DICT}'[Kind] = "Measure"))
VAR Functions = COUNTROWS(FILTER(Every, '{DICT}'[Kind] = "Function"))
VAR Described = COUNTROWS(FILTER(Every, LEN('{DICT}'[Description]) > 0))
RETURN
    {counts} & Described & " of " & COUNTROWS(Every) & " described  |  "
        & COUNTROWS(ALL('{LINEAGE}')) & " calls between them"
""", None, "The count line at the top of the Metric definitions page."),
    ]


MEASURE_LINE = re.compile(r"\tmeasure ('(?:[^']|'')+'|[^ =]+) =")


def describe_measures(defn: Path, descriptions: dict) -> tuple[int, list[str]]:
    """Writes a /// description above every measure that has none. Returns (written, still missing)."""
    written, missing = 0, []
    for path in sorted((defn / "tables").glob("*.tmdl")):
        lines = path.read_text(encoding="utf-8").split("\n")
        out, changed = [], False
        for i, line in enumerate(lines):
            m = MEASURE_LINE.match(line)
            if m and not (i and lines[i - 1].startswith("\t///")):
                name = m.group(1).strip("'").replace("''", "'")
                text = descriptions.get(name)
                if text:
                    out += mb.doc(text, "\t")
                    written += 1
                    changed = True
                else:
                    missing.append(name)
            out.append(line)
        if changed:
            path.write_text("\n".join(out), encoding="utf-8", newline="\n")
    return written, missing


def _table_tmdl(name: str, spec: tuple, tag) -> list[str]:
    text, columns, dax = spec
    lines = mb.doc(text, "") + [f"table {mb.q(name)}", f"\tlineageTag: {tag('table', name)}"]
    for col, dtype, hidden, fmt in columns:
        lines += ["", f"\tcolumn {mb.q(col)}", f"\t\tdataType: {dtype}"]
        if hidden:
            lines.append("\t\tisHidden")
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines += [f"\t\tlineageTag: {tag('column', name, col)}", "\t\tsummarizeBy: none",
                  "\t\tisNameInferred", f"\t\tsourceColumn: [{col}]"]
    lines += ["", f"\tpartition {mb.q(name)} = calculated", "\t\tmode: import", "\t\tsource ="]
    lines += [f"\t\t\t\t{b}" for b in dax.strip("\n").split("\n")]
    lines += ["", "\tannotation PBI_Id = " + tag("pbi_id", name).replace("-", "")]
    return lines


def install_model(defn: Path, cfg: Config, tag) -> None:
    """Run after the project's own TMDL writers (and after any other kit). Safe to run again."""
    written, missing = describe_measures(defn, cfg.descriptions)
    if missing:
        raise SystemExit(f"measures with no description (add them to the dictionary config): {missing}")
    for name, spec in tables(cfg).items():
        mb.write_lines(defn / "tables" / f"{name}.tmdl", _table_tmdl(name, spec, tag))
    mb.write_lines(defn / "tables" / f"{ENTITY}.tmdl", mb.measure_table_tmdl(
        ENTITY, measures(cfg), tag,
        "Measures behind the Metric definitions page. Generated by etl/milestone_dictionary.py."))
    model = defn / "model.tmdl"
    last_ref = [line for line in model.read_text(encoding="utf-8").split("\n") if line.startswith("ref table ")][-1]
    mb.add_table_refs(model, [DICT, CODE, LINEAGE, ENTITY], last_ref)
    rel = defn / "relationships.tmdl"
    text = rel.read_text(encoding="utf-8") if rel.exists() else ""
    if "relationship 'Model Dictionary to Model Code'" not in text:
        block = ("relationship 'Model Dictionary to Model Code'\n"
                 f"\tfromColumn: '{CODE}'.Item\n\ttoColumn: '{DICT}'.Item\n")
        rel.write_text((text.rstrip("\n") + "\n\n" if text.strip() else "") + block, encoding="utf-8", newline="\n")
    print(f"  + Metric definitions: {written} descriptions written, {len(measures(cfg))} measures, 3 tables")


# ================================================================================================
# REPORT
# ================================================================================================


def _list_slicer(name, x, y, w, h, z, default: str) -> dict:
    """A single-select list of every item with a search box, opening on `default`."""
    node = mb.dropdown(name, x, y, w, h, z, DICT, "Item", "MEASURE")
    o = node["visual"]["objects"]
    o["data"] = [{"properties": {"mode": lit("Basic")}}]
    o["general"] = [{"properties": {"orientation": lit(0), "selfFilterEnabled": lit(True),
                                    "filter": {"filter": mb.in_filter("d", DICT, "Item", [default])}}}]
    o["selection"] = [{"properties": {"strictSingleSelect": lit(True)}}]
    node["visual"]["visualContainerObjects"]["border"] = mb.obj(show=lit(True), color=colour(mb.RULE), radius=lit(4))
    return node


def build_page(cfg: Config) -> tuple[dict, list[dict]]:
    F = mb.Fields(ENTITY)
    s = cfg.slug
    what = "measure and function" if cfg.functions else "measure"
    v = mb.masthead(s, cfg.title, cfg.ref)
    v.append(mb.textbox(f"vStand{s}", 24, 114, 1000, 46, 95, [[{
        "text": f"Every {what} behind this report: what it means, how it is calculated and what depends on "
                "it. The page reads the model's own metadata, so it cannot drift from the formulas.",
        "size": 10, "color": BODY}]]))
    v.append(mb.dynamic_text(f"vSummary{s}", 760, 84, 656, 24, 96, F.expr("Dictionary Summary"), size=9.0,
                             color=MUTED, align="right"))

    folder = mb.dropdown(f"vFolder{s}", 24, 170, 330, 76, 200, DICT, "Folder", "FOLDER")
    folder["visual"]["visualContainerObjects"]["border"] = mb.obj(show=lit(True), color=colour(mb.RULE), radius=lit(4))
    v.append(folder)
    v.append(_list_slicer(f"vMeasure{s}", 24, 254, 330, 622, 210, cfg.default_item))

    panel_chrome = mb.dynamic_chrome(F.expr("Dictionary Title"))
    panel_chrome["title"] = mb.obj(show=lit(False))
    panel = mb.visual(f"vPanel{s}", "textbox", 372, 170, 1044, 206, 300, container=panel_chrome)
    panel["visual"]["objects"] = {"general": [{"properties": {"paragraphs": []}}]}
    v.append(panel)
    v.append(mb.dynamic_text(f"vName{s}", 388, 178, 1012, 38, 310, F.expr("Dictionary Title"), size=18.0, color=INK))
    v.append(mb.dynamic_text(f"vMeta{s}", 388, 216, 1012, 24, 320, F.expr("Dictionary Meta"), size=8.5, color=MUTED))
    v.append(mb.dynamic_text(f"vDesc{s}", 388, 242, 1012, 60, 330, F.expr("Dictionary Description"), size=10.5))
    v.append(mb.dynamic_text(f"vFrom{s}", 388, 304, 1012, 34, 340, F.expr("Dictionary Built From"), size=9.0))
    v.append(mb.dynamic_text(f"vUsed{s}", 388, 338, 1012, 34, 350, F.expr("Dictionary Used By"), size=9.0))

    v.append(mb.visual(
        f"vCode{s}", "pivotTable", 372, 388, 1044, 488, 400,
        query={"queryState": {
            "Rows": {"projections": [column(CODE, "Line", "Line")]},
            "Values": {"projections": [F.m("Dictionary Code Line", "DAX")]}},
            "sortDefinition": sort_by(column(CODE, "Line"), "Ascending")},
        objects={
            "grid": [{"properties": {"gridVertical": lit(False), "gridHorizontal": lit(False),
                                     "rowPadding": lit(1)}}],
            "columnHeaders": [{"properties": {
                "fontSize": lit(8.5), "bold": lit(True), "fontColor": colour(MUTED),
                "backColor": colour(CARD), "autoSizeColumnWidth": lit(False)}}],
            "columnWidth": [
                {"properties": {"value": lit(48.0)}, "selector": {"metadata": f"{CODE}.Line"}},
                {"properties": {"value": lit(950.0)}, "selector": {"metadata": F.ref("Dictionary Code Line")}},
            ],
            "rowHeaders": [{"properties": {
                "fontSize": lit(9.0), "fontFamily": lit(CODE_FONT), "fontColor": colour(LIGHT),
                "backColor": colour(CARD)}}],
            "values": [{"properties": {
                "fontSize": lit(9.0), "fontFamily": lit(CODE_FONT), "fontColorPrimary": colour(INK),
                "fontColorSecondary": colour(INK), "backColorPrimary": colour(CARD),
                "backColorSecondary": colour(CARD), "wordWrap": lit(True)}}],
            "subTotals": [{"properties": {"rowSubtotals": lit(False), "columnSubtotals": lit(False)}}],
        },
        container=mb.dynamic_chrome(F.expr("Dictionary Code Title")),
    ))
    return mb.page(cfg.page_name, cfg.page_display), v


def expected_lineage(defn: Path, cfg: Config) -> set[tuple[str, str]]:
    """The lineage the model should hold, parsed independently from the TMDL with a regular
    expression - the cross-check for the DAX version."""
    items: dict[str, str] = {}
    for path in sorted((defn / "tables").glob("*.tmdl")):
        lines = path.read_text(encoding="utf-8").split("\n")
        for i, line in enumerate(lines):
            m = MEASURE_LINE.match(line)
            if not m:
                continue
            body = [line[m.end():]]
            j = i + 1
            while j < len(lines) and lines[j].startswith("\t\t\t"):
                body.append(lines[j])
                j += 1
            items[m.group(1).strip("'").replace("''", "'")] = "\n".join(body)
    kinds = {n: "Measure" for n in items}
    for name, (_params, body, _text) in cfg.functions.items():
        items[name] = body
        kinds[name] = "Function"
    out = set()
    for caller, dax in items.items():
        for used, kind in kinds.items():
            if used == caller:
                continue
            pat = re.escape(used) + r"\(" if kind == "Function" else r"(?<![\w'\]])\[" + re.escape(used) + r"\]"
            if re.search(pat, dax):
                out.add((caller, used))
    return out
