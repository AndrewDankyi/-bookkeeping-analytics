# Bookkeeping Analytics

The data pipeline behind the [Accounting & Bookkeeping Dashboard](https://andrewdankyi.github.io/Portfolio/accounting.html) — every number is computed from source ledger/AR/AP/bank data, not hardcoded.

> ⚠️ Synthetic data only. Generated for portfolio demonstration; does not represent a real company.

## What it does

1. **`generate_ledger_data.py`** simulates:
   - 8 months of GL income/expense transactions (Nov 2025–Jun 2026), with expenses split across 5 categories
   - 38 open AR invoices across a realistic aging spread
   - 17 open AP bills, same idea
   - 4 bank accounts — 3 clean, 1 (Petty Cash) with a small planted $150 variance between the bank's actual balance and the GL-recorded balance, the same reconciling-item idea as the [transaction-reconciliation-analytics](https://github.com/AndrewDankyi/reconciliation-analytics) project
2. **`compute_accounting_kpis.py`** computes everything the dashboard shows, independently for each of 3 selectable periods (April, May, June 2026): cash balance, AR/AP totals and aging buckets, net income with a real month-over-month delta, bank reconciliation status, expense breakdown, a 6-month income/expense trend, a cash flow summary, and the top outstanding invoices / bills-due-this-week tables.

## Why this design

- **AR/AP are filtered by due date relative to each period**, not a single static snapshot reused for all three — an invoice due in June correctly doesn't appear as "open" in the April view, since it wouldn't exist yet at that point in time. This is what makes the three periods show genuinely different totals ($120K → $161K → $309K AR growth) instead of identical numbers with a different label.
- **Cash balances are derived backward from cumulative net cash flow**, not three independent snapshots — May's cash is June's cash minus June's net change, and so on, so the balance actually moves in a way that's internally consistent with the income statement.
- **Reconciliation status stays correct across all three periods** — matched accounts (Chase, Wells Fargo, Bank of America) roll back their balances proportionally on both the bank and GL sides together, so they stay reconciled at every period. Only Petty Cash carries a genuine, persistent variance, which is realistic (a small stale reconciling item that hasn't been cleared in months is a common real bookkeeping scenario).

## How to run

```bash
pip install pandas
python generate_ledger_data.py     # creates data/gl_transactions.csv, ar_invoices.csv, ap_bills.csv, bank_accounts.csv
python compute_accounting_kpis.py  # writes outputs/accounting_summary.json
```

The dashboard's embedded `PERIODS` JavaScript object, aging bars, reconciliation panel, expense breakdown, and both tables are generated directly from `outputs/accounting_summary.json`.

## Project structure

```
bookkeeping-analytics/
├── data/
│   ├── gl_transactions.csv
│   ├── ar_invoices.csv
│   ├── ap_bills.csv
│   └── bank_accounts.csv
├── outputs/
│   └── accounting_summary.json
├── src/
│   ├── generate_ledger_data.py
│   └── compute_accounting_kpis.py
└── README.md
```

---

Built by [Andrew Dankyi Twum](https://andrewdankyi.github.io/Portfolio/) — Data/Financial Analyst.
