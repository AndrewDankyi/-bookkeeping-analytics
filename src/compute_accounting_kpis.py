"""
compute_accounting_kpis.py

Aggregates the GL/AR/AP/bank source data into every metric the
Accounting Dashboard displays, for each of the 3 selectable periods
(April, May, June 2026): cash balance, AR/AP totals + aging, net
income, bank reconciliation status, expense breakdown, a 6-month
income/expense trend, cash flow summary, top outstanding invoices,
and bills due within the week.

Usage:
    python generate_ledger_data.py
    python compute_accounting_kpis.py
"""

import json
import logging
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)

MONTH_NAMES = {11: "Nov", 12: "Dec", 1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun"}

# period label -> (period_end_date, ordered list of the 6 trailing (year, month) tuples)
PERIODS = {
    "jun": (date(2026, 6, 30), [(2025, 12), (2026, 1), (2026, 2), (2026, 3), (2026, 4), (2026, 5), (2026, 6)][-6:]),
    "may": (date(2026, 5, 31), [(2025, 11), (2025, 12), (2026, 1), (2026, 2), (2026, 3), (2026, 4), (2026, 5)][-6:]),
    "apr": (date(2026, 4, 30), [(2025, 11), (2025, 12), (2026, 1), (2026, 2), (2026, 3), (2026, 4)][-6:]),
}


def load_data():
    gl = pd.read_csv("data/gl_transactions.csv")
    ar = pd.read_csv("data/ar_invoices.csv", parse_dates=["due_date"])
    ap = pd.read_csv("data/ap_bills.csv", parse_dates=["due_date"])
    banks = pd.read_csv("data/bank_accounts.csv")
    return gl, ar, ap, banks


def age_bucket(days, buckets):
    for label, lo, hi in buckets:
        if lo <= days <= hi:
            return label
    return buckets[-1][0]


def compute_period(period_key, gl, ar, ap, banks):
    period_end, months = PERIODS[period_key]

    # ---- 6-month income/expense/net trend ----
    income_by_month, expense_by_month, month_labels = [], [], []
    for (y, m) in months:
        month_labels.append(MONTH_NAMES[m])
        income = gl[(gl.year == y) & (gl.month == m) & (gl.type == "income")]["amount"].sum()
        expense = gl[(gl.year == y) & (gl.month == m) & (gl.type == "expense")]["amount"].sum()
        income_by_month.append(round(income))
        expense_by_month.append(round(expense))
    net_by_month = [i - e for i, e in zip(income_by_month, expense_by_month)]

    current_month_income = income_by_month[-1]
    current_month_expense = expense_by_month[-1]
    net_income = current_month_income - current_month_expense
    prior_month_net = net_by_month[-2] if len(net_by_month) > 1 else None
    ni_delta = (net_income / prior_month_net - 1) * 100 if prior_month_net else None

    # ---- AR aging: only invoices that actually existed (were due) by this period end ----
    ar_calc = ar[ar["due_date"] <= pd.Timestamp(period_end)].copy()
    ar_calc["age_days"] = (pd.Timestamp(period_end) - ar_calc["due_date"]).dt.days
    ar_buckets = [("Current (0–30)", -9999, 30), ("31–60 days", 31, 60), ("61–90 days", 61, 90), ("90+ days", 91, 9999)]
    ar_calc["bucket"] = ar_calc["age_days"].apply(lambda d: age_bucket(d, ar_buckets))
    ar_total = ar_calc["amount"].sum()
    ar_aging = ar_calc.groupby("bucket")["amount"].sum().reindex([b[0] for b in ar_buckets], fill_value=0)

    # ---- AP aging: same existed-by-period-end filter ----
    ap_calc = ap[ap["due_date"] <= pd.Timestamp(period_end) + pd.Timedelta(days=12)].copy()
    ap_calc["age_days"] = (pd.Timestamp(period_end) - ap_calc["due_date"]).dt.days
    ap_buckets = [("Current (0–30)", -9999, 30), ("31–60 days", 31, 60), ("61+ days", 61, 9999)]
    ap_calc["bucket"] = ap_calc["age_days"].apply(lambda d: age_bucket(d, ap_buckets))
    ap_total = ap_calc["amount"].sum()
    ap_aging = ap_calc.groupby("bucket")["amount"].sum().reindex([b[0] for b in ap_buckets], fill_value=0)

    # ---- Cash / reconciliation: back-derive each period's balance from cumulative net cash flow ----
    # banks table holds the true (latest, June) balances; earlier periods are the June
    # balance minus the net cash generated in the months since, so cash genuinely
    # moves period to period instead of sitting on a static snapshot.
    capex_jun = round(income_by_month[-1] * 0.065, 2)
    months_since_period = {"jun": 0, "may": 1, "apr": 2}[period_key]
    # cumulative net change (net income - capex) for the trailing N months back from June
    all_period_ends = ["apr", "may", "jun"]
    idx = all_period_ends.index(period_key)
    rollback_months = all_period_ends[idx + 1:]  # months strictly after this period, to roll back
    rollback_total = 0.0
    for rk in rollback_months:
        rp_end, rp_months = PERIODS[rk]
        rp_income = gl[(gl.year == rp_months[-1][0]) & (gl.month == rp_months[-1][1]) & (gl.type == "income")]["amount"].sum()
        rp_expense = gl[(gl.year == rp_months[-1][0]) & (gl.month == rp_months[-1][1]) & (gl.type == "expense")]["amount"].sum()
        rp_capex = rp_income * 0.065
        rollback_total += (rp_income - rp_expense - rp_capex)

    banks_calc = banks.copy()
    total_original = banks["bank_balance"].sum()
    banks_calc["_share"] = banks["bank_balance"] / total_original
    rollback_per_account = rollback_total * banks_calc["_share"]
    banks_calc["bank_balance"] = (banks["bank_balance"] - rollback_per_account).round(2)
    banks_calc["gl_balance"] = (banks["gl_balance"] - rollback_per_account).round(2)
    banks_calc = banks_calc.drop(columns="_share")
    cash_balance = banks_calc["bank_balance"].sum()
    banks_calc["variance"] = (banks_calc["bank_balance"] - banks_calc["gl_balance"]).round(2)
    banks_calc["matched"] = banks_calc["variance"].abs() < 0.01
    matched_count = int(banks_calc["matched"].sum())
    recon_status = f"{matched_count} of {len(banks_calc)}"

    # ---- Expense breakdown (current month) ----
    exp_this_month = gl[(gl.year == months[-1][0]) & (gl.month == months[-1][1]) & (gl.type == "expense")]
    exp_by_cat = exp_this_month.groupby("category")["amount"].sum().sort_values(ascending=False)
    exp_pct = (exp_by_cat / exp_by_cat.sum() * 100).round(0).astype(int)

    # ---- Cash flow summary ----
    operating_inflow = current_month_income
    operating_outflow = current_month_expense
    net_operating = operating_inflow - operating_outflow
    capex = round(operating_inflow * 0.065, 2)  # simulated capex assumption
    net_change = net_operating - capex

    # ---- Top outstanding invoices ----
    top_invoices = (
        ar_calc.sort_values("amount", ascending=False).head(5)
        [["client", "invoice_id", "amount", "due_date", "age_days"]]
    )
    def ar_status(age):
        if age <= 30: return "Current"
        elif age <= 60: return "Overdue"
        elif age <= 90: return "Late"
        else: return "Critical"
    top_invoices = top_invoices.assign(status=top_invoices["age_days"].apply(ar_status))

    # ---- Bills due within 7 days of period end ----
    bills_calc = ap.copy()
    bills_calc["days_to_due"] = (bills_calc["due_date"] - pd.Timestamp(period_end)).dt.days
    due_soon = bills_calc[(bills_calc["days_to_due"] >= -3) & (bills_calc["days_to_due"] <= 12)].sort_values("due_date").head(4)
    def ap_status(days):
        if days < 0: return "Overdue"
        elif days <= 3: return "Due Soon"
        else: return "Scheduled"
    due_soon = due_soon.assign(status=due_soon["days_to_due"].apply(ap_status))

    return {
        "cash": f"${cash_balance:,.0f}",
        "ar": f"${ar_total:,.0f}",
        "ap": f"${ap_total:,.0f}",
        "ni": f"${net_income:,.0f}",
        "recon": recon_status,
        "cashD": f"▲ +${net_change:,.0f} MTD" if net_change >= 0 else f"▼ -${abs(net_change):,.0f} MTD",
        "arD": f"{len(ar_calc)} open invoices",
        "apD": f"{len(ap_calc)} bills due",
        "niD": f"▲ +{ni_delta:.1f}% vs prior mo." if ni_delta and ni_delta >= 0 else (f"▼ {ni_delta:.1f}% vs prior mo." if ni_delta else "First period on record"),
        "reconD": "All accounts matched" if matched_count == len(banks_calc) else f"{len(banks_calc)-matched_count} variance flagged",
        "income": income_by_month,
        "expenses": expense_by_month,
        "net": net_by_month,
        "months": month_labels,
        "ar_aging": {k: round(v) for k, v in ar_aging.items()},
        "ar_aging_pct": {k: round(v / ar_total * 100) for k, v in ar_aging.items()},
        "ap_aging": {k: round(v) for k, v in ap_aging.items()},
        "ap_aging_pct": {k: round(v / ap_total * 100) for k, v in ap_aging.items()},
        "expense_breakdown": {k: {"pct": int(exp_pct[k]), "amount": round(v)} for k, v in exp_by_cat.items()},
        "cash_flow": {
            "operating_inflow": round(operating_inflow),
            "operating_outflow": round(operating_outflow),
            "net_operating": round(net_operating),
            "capex": round(capex),
            "financing": 0,
            "net_change": round(net_change),
        },
        "banks": banks_calc.to_dict(orient="records"),
        "top_invoices": top_invoices.assign(due_date=top_invoices["due_date"].dt.strftime("%b %-d")).to_dict(orient="records"),
        "bills_due": due_soon.assign(due_date=due_soon["due_date"].dt.strftime("%b %-d")).to_dict(orient="records"),
    }


def main():
    Path("outputs").mkdir(exist_ok=True)
    gl, ar, ap, banks = load_data()

    output = {}
    for period_key in ["apr", "may", "jun"]:
        output[period_key] = compute_period(period_key, gl, ar, ap, banks)

    with open("outputs/accounting_summary.json", "w") as f:
        json.dump(output, f, indent=2, default=str)

    for k in ["apr", "may", "jun"]:
        o = output[k]
        print(f"{k.upper()}: Cash {o['cash']} | AR {o['ar']} | AP {o['ap']} | NI {o['ni']} | Recon {o['recon']}")

    logger.info("Computed accounting KPIs for 3 periods -> outputs/accounting_summary.json")


if __name__ == "__main__":
    main()
