"""Descriptions for the measures in the model that had none.
Read by the Metric definitions page, alongside the descriptions already in the TMDL."""

DESCRIPTIONS = {
    # ---- Metrics: capital and balance sheet stocks
    "Tier 1 Capital": "Tier 1 capital net of deductions and after transitional adjustments, in EUR billions, at the last quarter in view.",
    "Total Assets": "Total assets on the balance sheet, in EUR billions, at the last quarter in view. The denominator of RWA Density.",
    "Leverage Exposure": "Total leverage ratio exposure (transitional definition of Tier 1), in EUR billions, at the last quarter in view. The denominator of the Leverage Ratio.",
    "Tier 1 for Leverage": "Tier 1 capital on the transitional definition, as reported for the leverage ratio, in EUR billions, at the last quarter in view. The numerator of the Leverage Ratio.",

    # ---- Metrics: ratios, all recomputed
    "Tier 1 Ratio": "Tier 1 Capital divided by Total Risk Exposure, summed first and divided once for whatever is in view. Not an average of the banks' reported ratios.",
    "Total Capital Ratio": "Own Funds divided by Total Risk Exposure, summed first and divided once for whatever is in view. Not an average of the banks' reported ratios.",

    # ---- Metrics: trend on a fixed panel
    "CET1 Ratio, Average of Banks (Constant Panel)": "Equal-weighted average of each bank's CET1 ratio, limited to the 101 banks that report CET1 in all twelve quarters, so the trend does not move with membership.",
    "Leverage Ratio (Constant Panel)": "Leverage Ratio over the 101 banks that report CET1 in all twelve quarters, so a move between quarters is the banks moving, not the membership.",

    # ---- Metrics: risk-weighted assets
    "RWA Share": "RWA by Component for the risk types in view, divided by the same figure across all ten OV1 components. Each component's share of total risk exposure at the last quarter in view.",

    # ---- Metrics: asset quality
    "Stage 2 Loans": "Gross carrying amount of loans and advances at amortised cost in IFRS 9 stage 2, in EUR billions, at the last quarter in view.",
    "Stage 3 Ratio": "Stage 3 Loans divided by Gross Loans: the credit-impaired share of loans and advances at amortised cost, at the last quarter in view.",

    # ---- Metrics: profitability, by financial year
    "Interest Income FY": "Interest income for the latest complete financial year in view, in EUR billions, taken from the year-to-date figure that spans four quarters. Blank when no complete year is in view.",
    "Interest Expense FY": "Interest expenses for the latest complete financial year in view, in EUR billions, taken from the year-to-date figure that spans four quarters. Blank when no complete year is in view.",
    "Net Interest Income FY": "Interest Income FY minus Interest Expense FY, in EUR billions. Blank when no complete financial year is in view.",
    "Cost to Income": "Operating Expenses FY divided by Operating Income FY, for the latest complete financial year in view. Blank when no complete year is in view.",
    "Year-End Equity": "Total Equity at the fourth quarter of the latest complete year in view, in EUR billions. The denominator of Return on Equity. Blank when no fourth quarter is in view.",
    "Net Interest Share": "Net Interest Income FY divided by Operating Income FY: the share of full-year operating income that comes from net interest. Blank when no complete year is in view.",
    "YTD Overstatement": "How far Profit, YTD Figures Added exceeds Profit FY, as a proportion of Profit FY. The size of the error from adding up a year's year-to-date profit figures.",
    "Profit in Quarter (Constant Panel)": "Profit in Quarter (de-cumulated from year to date) for the 101 banks that report CET1 in all twelve quarters. Blank where a quarter's profit cannot be derived.",

    # ---- Metrics: labels
    "Financial Year": "Label for the financial year the full-year measures read: \"FY\" and the latest year in view that has a fourth quarter, or \"No complete year\" when there is none.",
}
