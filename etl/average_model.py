"""The model behind page 06, The Average in Motion. Installed by etl/build_model.py.

Five measures return HTML for the HTML Content Secure visual; the markup and stylesheet are in
etl/average_templates.py. Ratios come from the hand-written measures in Metrics, so this page cannot
disagree with page 01. Counting Method feeds the two buttons; Bubble Layout holds where the circles
sit (etl/average_layout.py). Neither has a relationship.
"""

from __future__ import annotations

import csv
from pathlib import Path

from average_templates import EQUAL, LARGE, LEAST, LEFT, LISTED, LOW, RISK, SHORT, SPAN, T, TOP_RATIO, WIDTH
from milestone_html import dax, fmt
from milestone_pbir import add_table_refs, disconnected_table_tmdl, measure as M, measure_table_tmdl, write_lines

ENTITY, METHOD, BUBBLES = "Average Metrics", "Counting Method", "Bubble Layout"
LAYOUT = Path(__file__).with_name("average_layout.csv")
PCT1 = "0.0%"
# The banks with a ratio at the last quarter in view: @Ratio, and @Risk in EUR billions.
BANKS = """
VAR _banks =
    FILTER(
        ADDCOLUMNS(
            SUMMARIZE('Bank', 'Bank'[LEI], 'Bank'[Bank], 'Bank'[Size Band Sort]),
            "@Ratio", [CET1 Ratio],
            "@Risk", [Total Risk Exposure]
        ),
        NOT ISBLANK([@Ratio])
    )"""


def named(names: dict[str, str], other: str) -> str:
    return "SWITCH('Bank'[Bank], " + ", ".join(f'"{k}", "{v}"' for k, v in names.items()) + f", {other})"


def ready(body: str) -> str:
    return f"IF(COUNTROWS(_banks) > 0, {body}, {dax(T['empty'])})"


def measures() -> list[dict]:
    x = lambda ratio: f"({LEFT} + ({ratio} - {LOW}) / {SPAN} * {WIDTH})"  # noqa: E731
    escaped = "SUBSTITUTE(SUBSTITUTE('Bank'[Bank], \"&\", \"&amp;\"), \"'\", \"&#39;\")"
    height = lambda col: (f"LOOKUPVALUE('{BUBBLES}'[{col}], '{BUBBLES}'[LEI], 'Bank'[LEI], "  # noqa: E731
                          f"'{BUBBLES}'[Quarter No], _quarter)")
    line = lambda m: (  # noqa: E731
        "CONCATENATEX(_quarters, VAR _i = 'Period'[Period Sort] - 1 RETURN "
        f"{fmt('8 + 30.5 * _i', '0.0')} & \",\" & {fmt(f'104 - 850 * ([{m}] - 0.13)', '0.0')}, \" \", 'Period'[Period Sort], ASC)")
    return [
        M("Average Headline HTML", f"""{BANKS}
VAR _largest = CONCATENATEX(TOPN(1, _banks, [@Risk], DESC), {named(SHORT, "'Bank'[Bank]")})
VAR _average = [CET1 Ratio, Average of Banks]
VAR _sector = [CET1 Ratio]
VAR _title = "The average says " & {fmt('_average', PCT1)} & ". The sector's ratio is " & {fmt('_sector', PCT1)} & "."
VAR _sub =
    IF(
        _average > _sector,
        "Small banks hold more capital for the risk they carry, and a simple average gives each one the same weight as " & _largest & ".",
        "A simple average gives every bank the same weight, whatever risk it carries."
    )
RETURN
    {ready(dax(T['headline'], title='_title', sub='_sub'))}""", None,
          "Page 06's headline as HTML: the average of the banks' CET1 ratios beside the sector's own ratio, and why they differ."),

        M("Average Banks HTML", f"""{BANKS}
VAR _quarter = MAX('Period'[Period Sort])
VAR _risk = SELECTEDVALUE('{METHOD}'[Method], "{RISK}") = "{RISK}"
VAR _drawn = FILTER(_banks, [@Ratio] <= {TOP_RATIO})
VAR _off = FILTER(_banks, [@Ratio] > {TOP_RATIO})
VAR _most = MAXX(_drawn, [@Risk])
VAR _circles =
    CONCATENATEX(
        _drawn,
        VAR _big = IF('Bank'[Size Band Sort] = 1, " big", "")
        VAR _x = {fmt(x('[@Ratio]'))}
        VAR _e = {fmt(height('Equal Y'))}
        VAR _k = {fmt(height('Risk Y'))}
        VAR _r = {fmt(f'MAX({LEAST}, {LARGE} * SQRT(DIVIDE([@Risk], _most)))', '0.0')}
        VAR _tip = {escaped} & ": " & {fmt('[@Ratio]', PCT1)}
        VAR _name = {named(SHORT, '""')}
        RETURN
            {dax(T['bank'], big='_big', x='_x', e='_e', k='_k', r='_r', tip='_tip', name='_name')},
        "",
        [@Risk], DESC
    )
VAR _average = [CET1 Ratio, Average of Banks]
VAR _sector = [CET1 Ratio]
VAR _hereRatio = IF(_risk, _sector, _average)
VAR _otherRatio = IF(_risk, _average, _sector)
VAR _view = IF(_risk, "risk", "equal")
VAR _here = {fmt(x('_hereRatio'))}
VAR _other = {fmt(x('_otherRatio'))}
VAR _shift = {fmt(f'(_otherRatio - _hereRatio) / {SPAN} * {WIDTH}')}
VAR _ratio = {fmt('_hereRatio', PCT1)}
VAR _otherText = {fmt('_otherRatio', PCT1)}
VAR _words = IF(_risk, "when every euro of risk", "when every bank")
VAR _otherWords = IF(_risk, "counting each bank once", "weighting by risk")
VAR _n = COUNTROWS(_banks)
VAR _bigs = COUNTROWS(FILTER(_banks, 'Bank'[Size Band Sort] = 1)) + 0
VAR _offs = COUNTROWS(_off) + 0
VAR _top = MAXX(_off, [@Ratio])
VAR _offText =
    SWITCH(
        _offs,
        0, "",
        1, "One more bank is off the scale, at " & {fmt('_top', '0%')},
        SWITCH(_offs, 2, "Two", 3, "Three", FORMAT(_offs, "0")) & " more banks are off the scale, at "
            & CONCATENATEX(FILTER(_off, [@Ratio] < _top), {fmt('[@Ratio]', '0%')}, ", ", [@Ratio], ASC) & " and " & {fmt('_top', '0%')}
    )
VAR _asAt = [As At]
VAR _area = IF(_risk, "Area: risk-weighted assets. ", "")
RETURN
    {ready(dax(T['banks'], n='_n', quarter='_asAt', big='_bigs', area='_area', view='_view', circles='_circles', other='_other', otherratio='_otherText', otherwords='_otherWords', here='_here', shift='_shift', ratio='_ratio', words='_words', off='_offText'))}""", None,
          "Page 06's moving chart as HTML: a circle for every bank, placed by its CET1 ratio, with every circle the same "
          "size or sized by risk-weighted assets. The movement is in the visual's stylesheet."),

        M("Average Sizes HTML", f"""{BANKS}
VAR _bands =
    FILTER(
        ADDCOLUMNS(
            SUMMARIZE('Bank', 'Bank'[Size Band], 'Bank'[Size Band Sort]),
            "@Ratio", [CET1 Ratio],
            "@Risk", [Total Risk Exposure]
        ),
        NOT ISBLANK([@Ratio])
    )
VAR _most = MAXX(_bands, [@Ratio])
VAR _top = FILTER(_bands, 'Bank'[Size Band Sort] = 1)
VAR _title = IF(MAXX(_top, [@Ratio]) = MINX(_bands, [@Ratio]), "The largest banks run the thinnest ratios", "CET1 ratio by size of bank")
VAR _share = {fmt('DIVIDE(SUMX(_top, [@Risk]), SUMX(_bands, [@Risk])) + 0', '0%')}
VAR _rows =
    CONCATENATEX(
        _bands,
        VAR _band = 'Bank'[Size Band]
        VAR _sort = 'Bank'[Size Band Sort]
        VAR _w = {fmt('DIVIDE(100 * [@Ratio], _most)', '0.0')}
        RETURN
            {dax(T['size'], band='_band', sort='_sort', w='_w', ratio=fmt('[@Ratio]', PCT1))},
        "",
        'Bank'[Size Band Sort], ASC
    )
RETURN
    {ready(dax(T['sizes'], title='_title', share='_share', rows='_rows'))}""", None,
          "Page 06's size panel as HTML: the sector ratio within each size band, and the top band's share of risk."),

        M("Average High HTML", f"""{BANKS}
VAR _high = FILTER(_banks, [@Ratio] > {TOP_RATIO})
VAR _most = MAXX(_high, [@Ratio])
VAR _count = COUNTROWS(_high)
VAR _n = SWITCH(_count, 2, "Two", 3, "Three", FORMAT(_count, "0"))
VAR _all = {fmt('AVERAGEX(_banks, [@Ratio])', PCT1)}
VAR _rest = {fmt(f'AVERAGEX(FILTER(_banks, [@Ratio] <= {TOP_RATIO}), [@Ratio])', PCT1)}
VAR _rows =
    CONCATENATEX(
        _high,
        VAR _name = {named(LISTED, escaped)}
        VAR _w = {fmt('DIVIDE(100 * [@Ratio], _most)', '0.0')}
        RETURN
            {dax(T['highrow'], name='_name', w='_w', ratio=fmt('[@Ratio]', '0%'))},
        "",
        [@Ratio], DESC
    )
RETURN
    IF(_count > 1, {dax(T['high'], n='_n', all='_all', rest='_rest', rows='_rows')}, {dax(T['empty'])})""", None,
          f"Page 06's outlier panel as HTML: the banks with a CET1 ratio above {TOP_RATIO:.0%}, and what the average would be without them."),

        M("Average Trend HTML", f"""
VAR _quarters = ALL('Period')
VAR _last = MAXX(_quarters, 'Period'[Period Sort])
VAR _a0 = CALCULATE([CET1 Ratio, Average of Banks (Constant Panel)], REMOVEFILTERS('Period'), 'Period'[Period Sort] = 1)
VAR _a1 = CALCULATE([CET1 Ratio, Average of Banks (Constant Panel)], REMOVEFILTERS('Period'), 'Period'[Period Sort] = _last)
VAR _s0 = CALCULATE([CET1 Ratio (Constant Panel)], REMOVEFILTERS('Period'), 'Period'[Period Sort] = 1)
VAR _s1 = CALCULATE([CET1 Ratio (Constant Panel)], REMOVEFILTERS('Period'), 'Period'[Period Sort] = _last)
VAR _n = COUNTROWS(FILTER('Bank', 'Bank'[In Constant Panel] = "Yes"))
VAR _first = MAXX(FILTER(_quarters, 'Period'[Period Sort] = 1), 'Period'[Quarter])
VAR _lastName = MAXX(FILTER(_quarters, 'Period'[Period Sort] = _last), 'Period'[Quarter])
VAR _avline = {line('CET1 Ratio, Average of Banks (Constant Panel)')}
VAR _seline = {line('CET1 Ratio (Constant Panel)')}
VAR _ay = 105 - 850 * (_a1 - 0.13)
VAR _sy = 105 - 850 * (_s1 - 0.13)
RETURN
    {dax(T['trend'], n='_n', first='_first', last='_lastName', a0=fmt('_a0', PCT1), a1=fmt('_a1', PCT1), s0=fmt('_s0', PCT1), s1=fmt('_s1', PCT1), avline='_avline', seline='_seline', ay=fmt('_ay'), ay2=fmt('_ay + 15'), sy=fmt('_sy'), sy2=fmt('_sy + 15'))}""", None,
          "Page 06's trend as HTML: the average of banks and the sector ratio over every quarter, for the constant panel. "
          "It ignores the quarter slicer."),
    ]


def install_model(defn: Path, tag) -> None:
    tables = defn / "tables"
    write_lines(tables / f"{ENTITY}.tmdl", measure_table_tmdl(
        ENTITY, measures(), tag, "Measures behind page 06, The Average in Motion. Generated by etl/average_model.py - edit that, not this."))
    write_lines(tables / f"{METHOD}.tmdl", disconnected_table_tmdl(
        METHOD, "The two buttons on page 06. No relationships.",
        [("Method", "string", "Method Order"), ("Method Order", "int64", None)], [(EQUAL, 1), (RISK, 2)], tag))
    with LAYOUT.open(encoding="utf-8") as f:
        rows = [(r["LEI"], int(r["Quarter No"]), int(r["Equal Y"]), int(r["Risk Y"])) for r in csv.DictReader(f)]
    layout = disconnected_table_tmdl(
        BUBBLES, "Where each circle on page 06 sits, in px above or below the middle line, by bank and quarter.\n"
        "Positions only, from etl/average_layout.py. No relationships.",
        [("LEI", "string", None), ("Quarter No", "int64", None), ("Equal Y", "int64", None), ("Risk Y", "int64", None)], rows, tag)
    layout.insert(layout.index(f"table '{BUBBLES}'") + 1, "\tisHidden")
    write_lines(tables / f"{BUBBLES}.tmdl", layout)
    add_table_refs(defn / "model.tmdl", [ENTITY, METHOD, BUBBLES], after="ref table Metrics")
