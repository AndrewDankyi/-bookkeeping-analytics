"""
generate_ledger_data.py

Generates the source data behind the Accounting & Bookkeeping Dashboard:
- GL income/expense transactions across an 8-month window (Nov 2025–Jun 2026),
  so any 6-month trailing window (ending Apr, May, or Jun 2026) can be sliced
- AR invoices (open + paid) with realistic aging
- AP bills (open + paid) with realistic aging
- 4 bank accounts, each with a "true" bank balance and a GL-recorded balance
  (one account has a small planted variance, same idea as reconciliation-analytics)
"""

import numpy as np
import pandas as pd
from datetime import date, timedelta
from pathlib import Path

RNG = np.random.default_rng(5)

CLIENTS = ["Meridian Corp", "Atlas Holdings", "Vertex Solutions", "Pinnacle Group",
           "Crestwood LLC", "Summit Partners", "Harborline Inc", "Falcon Retail"]
VENDORS_PAYROLL = ["Payroll Provider"]
VENDORS_OTHER = ["AWS Cloud Services", "Office Lease — Main", "Salesforce License",
                  "IT Support Vendor", "Utility Co", "Insurance Group", "Software Suite Inc"]

EXPENSE_CATEGORIES = ["Payroll", "Vendor Payables", "Rent & Utilities", "Software", "Other"]
EXPENSE_WEIGHTS = [0.44, 0.22, 0.14, 0.11, 0.09]

MONTHS = [(2025, 11), (2025, 12), (2026, 1), (2026, 2), (2026, 3), (2026, 4), (2026, 5), (2026, 6)]
MONTH_NAMES = {11: "Nov", 12: "Dec", 1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun"}


def generate_gl_transactions():
    """Monthly income and expense totals, with category-level expense detail."""
    rows = []
    base_income = 125_000
    for i, (year, month) in enumerate(MONTHS):
        growth = 1.055 ** i  # steady ~5.5% month-over-month growth
        income = base_income * growth * RNG.uniform(0.97, 1.05)
        rows.append({"year": year, "month": month, "type": "income", "category": "Revenue",
                     "amount": round(income, 2)})

        total_expense = income * RNG.uniform(0.73, 0.80)
        for cat, w in zip(EXPENSE_CATEGORIES, EXPENSE_WEIGHTS):
            amt = total_expense * w * RNG.uniform(0.92, 1.08)
            rows.append({"year": year, "month": month, "type": "expense", "category": cat,
                        "amount": round(amt, 2)})

    return pd.DataFrame(rows)


def generate_ar_invoices(as_of=date(2026, 6, 30)):
    """Open AR invoices at varying ages, plus enough paid history to be realistic."""
    rows = []
    inv_num = 2100
    # A spread of open invoices across aging buckets
    age_targets = [5, 12, 18, 25, 29, 35, 44, 52, 58, 62, 68, 75, 82, 91, 97, 105]
    for age in age_targets:
        due = as_of - timedelta(days=age)
        client = RNG.choice(CLIENTS)
        amount = round(RNG.uniform(2500, 26000), 2)
        rows.append({"invoice_id": f"INV-{inv_num}", "client": client,
                     "due_date": due, "amount": amount, "status": "open"})
        inv_num += 1
    # bulk of smaller current invoices to round out the "38 open invoices" realism
    for _ in range(22):
        age = int(RNG.integers(0, 30))
        due = as_of - timedelta(days=age)
        client = RNG.choice(CLIENTS)
        amount = round(RNG.uniform(800, 6000), 2)
        rows.append({"invoice_id": f"INV-{inv_num}", "client": client,
                     "due_date": due, "amount": amount, "status": "open"})
        inv_num += 1
    return pd.DataFrame(rows)


def generate_ap_bills(as_of=date(2026, 6, 30)):
    rows = []
    bill_num = 5400
    age_targets = [3, 8, 15, 22, 27, 33, 38, 45, 51, 58, 65]
    for age in age_targets:
        due = as_of - timedelta(days=age)
        vendor = RNG.choice(VENDORS_OTHER)
        amount = round(RNG.uniform(1200, 9500), 2)
        rows.append({"bill_id": f"BILL-{bill_num}", "vendor": vendor,
                     "due_date": due, "amount": amount, "status": "open"})
        bill_num += 1
    for _ in range(6):
        due = as_of + timedelta(days=int(RNG.integers(0, 7)))
        vendor = RNG.choice(VENDORS_OTHER)
        amount = round(RNG.uniform(1500, 8500), 2)
        rows.append({"bill_id": f"BILL-{bill_num}", "vendor": vendor,
                     "due_date": due, "amount": amount, "status": "open"})
        bill_num += 1
    return pd.DataFrame(rows)


def generate_bank_accounts():
    """4 bank accounts with a true bank balance and a GL-recorded balance.
    Petty Cash has a small planted variance — same reconciliation idea as
    the transaction-reconciliation-analytics project, just simplified here."""
    accounts = [
        {"account": "Operating Account · Chase", "bank_balance": 284620.00, "gl_balance": 284620.00},
        {"account": "Payroll Account · Wells Fargo", "bank_balance": 48200.00, "gl_balance": 48200.00},
        {"account": "Savings · Bank of America", "bank_balance": 120000.00, "gl_balance": 120000.00},
        {"account": "Petty Cash · Regions Bank", "bank_balance": 2190.00, "gl_balance": 2340.00},
    ]
    return pd.DataFrame(accounts)


def main():
    Path("data").mkdir(exist_ok=True)
    gl = generate_gl_transactions()
    ar = generate_ar_invoices()
    ap = generate_ap_bills()
    banks = generate_bank_accounts()

    gl.to_csv("data/gl_transactions.csv", index=False)
    ar.to_csv("data/ar_invoices.csv", index=False)
    ap.to_csv("data/ap_bills.csv", index=False)
    banks.to_csv("data/bank_accounts.csv", index=False)

    print(f"✅ GL transactions: {len(gl)} rows across {len(MONTHS)} months")
    print(f"✅ AR invoices: {len(ar)} open, ${ar['amount'].sum():,.0f} total")
    print(f"✅ AP bills: {len(ap)} open, ${ap['amount'].sum():,.0f} total")
    print(f"✅ Bank accounts: {len(banks)}, variance on Petty Cash account")


if __name__ == "__main__":
    main()
