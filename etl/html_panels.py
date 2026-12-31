"""HTML panels on pages 01, Capital (the headline cards) and 04, Profitability (the year-to-date
trap). Templates, stylesheet and the measures that fill them. Installed by etl/build_model.py,
placed by etl/build_report.py, and worked out a second time in pandas by etl/html_panels_preview.py.

The cards share their markup with the other reports (milestone_kpi.py), but this data is quarterly:
each card reads one quarter-end and compares it with the same quarter a year before.
"""

from __future__ import annotations

from pathlib import Path

import milestone_kpi as kpi
from milestone_html import BASE_CSS, STILL, dax
from milestone_kpi import BASE, TOP, fmt
from milestone_pbir import add_table_refs, measure as M, measure_table_tmdl, write_lines

ENTITY = "Panel Metrics"
CARDS_MEASURE, YTD_MEASURE = "Capital Cards HTML", "Year to Date HTML"
HELP = {"vKpiCap": "Headline cards against the same quarter a year before",
        "vYtd": "What adding up the quarters does to a year's profit"}

# name, measure, decimals of a percentage (None for EUR billions)
CARDS = [("CET1 ratio, sector", "CET1 Ratio", 1), ("CET1, average of banks", "CET1 Ratio, Average of Banks", 1),
         ("CET1, median bank", "CET1 Ratio, Median of Banks", 1), ("Total capital ratio", "Total Capital Ratio", 1),
         ("Leverage ratio", "Leverage Ratio", 2), ("CET1 capital", "CET1 Capital", None)]
LINE = kpi.line_width(CARDS)

PLOT = 196         # px for the taller of the two piles
LABEL_AT = 15      # a block shorter than this has no room for its label
YTD_CSS = BASE_CSS + """
.yt { display: flex; gap: 70px; align-items: flex-end; height: 208px; padding-left: 10px; }
.pl { position: relative; width: 210px; height: 200px; border-bottom: 2px solid #000000; }
.pl i { position: absolute; left: 0; width: 100%; border-top: 2px solid #FFFFFF; background: #C7C7CC; background-clip: padding-box; display: flex; align-items: center; justify-content: center; font-size: 13px; font-style: normal; font-weight: 600; color: #000000; animation: drop .5s cubic-bezier(.5,0,.8,.6) calc(.3s + var(--i) * .45s) backwards; }
.pl .ok { bottom: 0; background: #000000; color: #FFFFFF; }
@keyframes drop { from { transform: translateY(-120px); opacity: 0; } }
.sy { width: 150px; margin-left: -52px; padding-bottom: 4px; font-size: 14px; line-height: 1.45; }
.sy b { display: block; font-size: 28px; line-height: 1.2; color: #000000; } .bad b { color: #B3261E; }
""" + STILL

T = {
    "ytd": "<div class='panel'><h2>{title}</h2><p class='note'>Each quarter&#39;s figure already includes the ones "
           "before it.{gap}</p><div class='yt'><div class='pl'>{blocks}</div><p class='sy bad'><b>{sum}</b>adding "
           "{all}, which is wrong</p><div class='pl'><i class='ok' style='height:{h}px;--i:4' title='Full year: {year}'>"
           "{label}</i></div><p class='sy'><b>{year}</b>the full-year figure alone</p></div></div>",
    "block": "<i style='bottom:{b}px;height:{h}px;--i:{i}' title='{name}: {value}'>{label}</i>",
    "plain": "<div class='panel'><h2>{title}</h2><p class='note'>{why}</p></div>",
}


def bn(v: str) -> str:
    """EUR billions, in the unit that suits their size."""
    return (f'IF(ROUND({v}, 9) < 0, "-", "") & "€" & IF(ABS({v}) >= 9.95, {fmt(f"ABS({v})", "#,0")} & "bn", '
            f'IF(ABS({v}) >= 0.9995, {fmt(f"ABS({v})", "0.0")} & "bn", {fmt(f"1000 * ABS({v})", "0")} & "m"))')


def cards_dax() -> str:
    out = ["""
VAR _q = MAX('Period'[Period Sort])
VAR _quarter = LOOKUPVALUE('Period'[Quarter], 'Period'[Period Sort], _q)
VAR _pair = _q > 4
VAR _full = _q > 7
VAR _banks = CALCULATE([Banks Reporting], REMOVEFILTERS('Period'), 'Period'[Period Sort] = _q) + 0
VAR _banksThen = CALCULATE([Banks Reporting], REMOVEFILTERS('Period'), 'Period'[Period Sort] = _q - 4) + 0
VAR _key =
    "At " & _quarter & IF(_pair, ", against the same quarter a year before. ", ". The data has no earlier year to compare with. ")
        & "Orange: " & IF(_q > 3, "the four quarters to " & _quarter & ".", "the quarters so far.")
        & IF(_pair, " Grey: the quarters a year before.", "")
        & " Banks reporting: " & _banks & IF(_pair, ", from " & _banksThen, "") & "."
VAR _now =
    CALCULATETABLE(ADDCOLUMNS(VALUES('Period'[Period Sort]), "@x", """ + fmt(f"4 + {LINE - 8} / 3 * ('Period'[Period Sort] - _q + 3)", "0.0") + ",\n        "
           + ",\n        ".join(f'"@{i}", [{c[1]}]' for i, c in enumerate(CARDS, 1)) + """),
        REMOVEFILTERS('Period'), 'Period'[Period Sort] > _q - 4, 'Period'[Period Sort] <= _q)
VAR _before =
    CALCULATETABLE(ADDCOLUMNS(VALUES('Period'[Period Sort]), "@x", """ + fmt(f"4 + {LINE - 8} / 3 * ('Period'[Period Sort] - _q + 7)", "0.0") + ",\n        "
           + ",\n        ".join(f'"@{i}", [{c[1]}]' for i, c in enumerate(CARDS, 1)) + """),
        REMOVEFILTERS('Period'), 'Period'[Period Sort] > _q - 8, 'Period'[Period Sort] <= _q - 4)"""]
    shown = []
    for i, (name, measure, places) in enumerate(CARDS, 1):
        pattern = "0." + "0" * (places or 1)
        def show(v):
            return bn(v) if places is None else f'{fmt(f"100 * {v}", pattern)} & "%"'
        move = (f"DIVIDE(100 * (_v{i} - _b{i}), _b{i})" if places is None else
                f"ROUND(100 * _v{i}, {places}) - ROUND(100 * _b{i}, {places})")
        unit = "%" if places is None else " points"
        def points_of(table):
            return (f"CONCATENATEX(FILTER({table}, NOT ISBLANK([@{i}])), [@x] & \",\" & "
                    f"{fmt(f'{BASE} - {BASE - TOP} * DIVIDE([@{i}], _h{i}, 0)', '0.0')}, \" \", 'Period'[Period Sort], ASC)")
        out.append(f"""
VAR _v{i} = CALCULATE([{measure}], REMOVEFILTERS('Period'), 'Period'[Period Sort] = _q)
VAR _b{i} = IF(_pair, CALCULATE([{measure}], REMOVEFILTERS('Period'), 'Period'[Period Sort] = _q - 4))
VAR _h{i} = MAX(MAXX(_now, [@{i}]), MAXX(_before, [@{i}]))
VAR _m{i} = {move}
VAR _t{i} = IF(ISBLANK(_v{i}) || ISBLANK(_b{i}) || ROUND(ABS(_m{i}), {places or 1}) = 0, "same", IF(_m{i} > 0, "good", "bad"))
VAR _c{i} =
    SWITCH(
        TRUE(),
        NOT _pair, "<span>No year before to compare</span>",
        ISBLANK(_v{i}), "<span>No bank reports it</span>",
        ISBLANK(_b{i}), "<span>Not reported a year before</span>",
        ROUND(ABS(_m{i}), {places or 1}) = 0, "No change <span>from " & {show(f'_b{i}')} & "</span>",
        IF(_m{i} > 0, "▲ ", "▼ ") & {fmt(f"ABS(_m{i})", pattern)} & "{unit} <span>from " & {show(f'_b{i}')} & "</span>"
    )""")
        shown.append(dax(kpi.T["card"].replace("{w}", str(LINE)).replace("{name}", name),
                         value=f'IF(ISBLANK(_v{i}), "None", {show(f"_v{i}")})', tone=f"_t{i}", change=f"_c{i}",
                         now=points_of("_now"), before=points_of("_before")))
    out = "".join(out).replace("VAR _full = _q > 7\n", "")
    return out + "\nVAR _cards =\n    " + "\n    & ".join(shown) + f"\nRETURN\n    IF(NOT ISBLANK(_q), {dax(kpi.T['panel'], cards='_cards', key='_key')})"


def ytd_dax() -> str:
    height = f"{PLOT} * [@V] / _tall"
    return f"""
VAR _y = CALCULATE(MAX('Period'[Year]), 'Period'[Quarter No] = 4)
VAR _latest = MAX('Period'[Year])
VAR _full = [Profit FY]
VAR _quarters =
    FILTER(
        ADDCOLUMNS(
            GENERATESERIES(1, 4),
            "@V", VAR _n = [Value] RETURN
                CALCULATE(SUM('Prudential'[Amount]) / 1000, 'Item'[Item Key] = 2520335, 'Period'[Year] = _y, 'Period'[Quarter No] = _n)
        ),
        NOT ISBLANK([@V])
    )
VAR _n = COUNTROWS(_quarters)
VAR _sum = SUMX(_quarters, [@V])
VAR _last = MAXX(FILTER(_quarters, [Value] = 4), [@V])
VAR _tall = MAX(_sum, _full)
VAR _ratio = DIVIDE(_sum, _full)
VAR _title =
    IF(ROUND(_ratio, 9) >= 1.25,
        "Add up the quarters and " & _y & " profit comes out " & {fmt('_ratio', '0.0')} & " times too big",
        "Add up the quarters and " & _y & " profit comes out at " & {bn('_sum')} & ", not " & {bn('_full')})
VAR _gap =
    IF({bn('_last')} <> {bn('_full')}, " Some banks have a different year end, so Q4 and the full year differ.", "")
VAR _blocks =
    CONCATENATEX(
        ADDCOLUMNS(_quarters, "@Under", VAR _i = [Value] RETURN SUMX(FILTER(_quarters, [Value] < _i), [@V]) + 0),
        VAR _name = IF([Value] = 1, "Q1", "Q1 to Q" & [Value])
        VAR _value = {bn('[@V]')}
        RETURN
            {dax(T['block'], b=fmt(f'{PLOT} * [@Under] / _tall', '0.0'), h=fmt(height, '0.0'), i='[Value] - 1', name='_name', value='_value',
                 label=f'IF(ROUND({height}, 1) >= {LABEL_AT}, _name & ": " & _value, "")')},
        "",
        [Value], ASC
    )
VAR _year = {bn('_full')}
VAR _h = {PLOT} * _full / _tall
RETURN
    SWITCH(
        TRUE(),
        ISBLANK(_latest), BLANK(),
        ISBLANK(_y), {dax(T['plain'], title='"No complete year for " & _latest', why='"The data stops before that year ends, so there is no full-year profit to compare with the quarters."')},
        ISBLANK(_full), {dax(T['plain'], title='"No full-year profit for " & _y', why='"No bank here reports four quarters for that year."')},
        _n < 2, {dax(T['plain'], title='_y & " profit was " & _year', why='"Only one figure is reported for that year here, so there are no quarters to add up."')},
        MINX(_quarters, [@V]) <= 0 || _full <= 0, {dax(T['plain'], title='_y & " profit was " & _year', why='"Some of the figures are losses, so they cannot be drawn as a pile. Added up they give " & ' + bn('_sum') + ' & ", which is wrong: each quarter already includes the ones before it."')},
        {dax(T['ytd'], title='_title', gap='_gap', blocks='_blocks', sum=bn('_sum'), all='SWITCH(_n, 2, "both", 3, "all three", "all four")',
             h=fmt('_h', '0.0'), year='_year', label=f'IF(ROUND(_h, 1) >= {LABEL_AT}, "Full year: " & _year, "")')}
    )"""


def measures() -> list[dict]:
    return [
        M(CARDS_MEASURE, cards_dax(), None,
          "Page 01's headline cards as HTML: the six capital figures at the last quarter in view, with the change on the "
          "same quarter a year before and how many banks report in each."),
        M(YTD_MEASURE, ytd_dax(), None,
          "Page 04's moving chart as HTML: a year's reported profit figures piled up, beside the full-year figure alone. "
          "Reads the latest year in view with a fourth quarter."),
    ]


def install_model(defn: Path, tag) -> None:
    write_lines(defn / "tables" / f"{ENTITY}.tmdl", measure_table_tmdl(
        ENTITY, measures(), tag, "HTML panels on pages 01 and 04. Generated by etl/html_panels.py - edit that, not this."))
    add_table_refs(defn / "model.tmdl", [ENTITY], after="ref table 'Average Metrics'")
