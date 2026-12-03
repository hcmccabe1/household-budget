#!/usr/bin/env python3
"""Build data.json for the household budget dashboard from Era Context data."""

import json
import sys
import calendar
from datetime import datetime, date
from collections import defaultdict

BUDGETS = {
    "Housing":        5000,
    "Groceries":       600,
    "Dining Out":      500,
    "Coffee & Snacks": 100,
    "Pets":            300,
    "Healthcare":      200,
    "Transportation":  200,
    "Shopping":       1000,
    "Entertainment":   100,
    "Health & Fitness":200,
}

TRACKING_ONLY = {"Insurance", "Travel"}

CAT_MAP = {
    "fcat_3mWKxGXKcRJ": "Housing",
    "fcat_5JcjakFzT1K": "Housing",
    "fcat_6lTuznpDoLd": "Housing",
    "fcat_H61qGXAUcGP": "Groceries",
    "fcat_42pmXjDBL44": "Dining Out",
    "fcat_DNibbu0oaBP": "Coffee & Snacks",
    "fcat_LhXr7nFZcm":  "Pets",
    "fcat_8585FBysfNr": "Healthcare",
    "fcat_JnxEzhPWhpX": "Transportation",
    "fcat_93RjJDqe3N9": "Transportation",
    "fcat_CzJXtTgpEVW": "Shopping",
    "fcat_Hvum7hQ2YQ0": "Entertainment",
    "fcat_KKc9AbMahkX": "Health & Fitness",
    "fcat_Jzy6PN5E6PY": "Travel",
    "fcat_8t0azk5bQiY": "Insurance",
}

SKIP_CATS = {
    "fcat_GJC1mpOPOAj", "fcat_3EGPfZVKK4X", "fcat_9Wsm8jRZ21r",
    "fcat_2YjXDM1F48z", "fcat_6TD5hNEZRsc", "fcat_1dlxwaK0vXC",
    "fcat_6QGcRKFCTp9", "fcat_F4tQiDwvCua", "fcat_IBlBtOsh5GT",
    "fcat_3OEne8q6o96", "fcat_FP0IGi0b2xT",
    "fcat_AZyrbq03vl5", "fcat_Con4MR9QyIW", "fcat_en4i8MnvZ4",
    "fcat_7fPjIw1q0m1", "fcat_JhbNhgAJ2DJ", "fcat_C129hXyBkGU",
}

TOTAL_BUDGET = sum(BUDGETS.values())


def month_label(key):
    return datetime.strptime(key + "-01", "%Y-%m-%d").strftime("%B %Y")


def days_left(key):
    today = date.today()
    y, m = map(int, key.split("-"))
    if today.year == y and today.month == m:
        return calendar.monthrange(y, m)[1] - today.day
    return 0


def build(raw):
    months_out = {}
    for month_key in sorted(raw["months"], reverse=True):
        mdata = raw["months"][month_key]
        cat_totals = mdata.get("category_totals", {})
        txns_raw = mdata.get("transactions", [])

        # Category spending from totals
        cat_spending = defaultdict(float)
        for era_key, amt in cat_totals.items():
            disp = CAT_MAP.get(era_key)
            if disp and amt:
                cat_spending[disp] += amt

        # Transaction list (filter to categorized outflows only)
        display_txns = []
        for t in txns_raw:
            if not t.get("is_cash_outflow"):
                continue
            era_key = t.get("category_key", "")
            if era_key in SKIP_CATS:
                continue
            disp = CAT_MAP.get(era_key)
            if not disp:
                continue
            display_txns.append({
                "merchant": t.get("merchant_name") or t.get("description", "Unknown"),
                "date": t["transaction_date"],
                "category": disp,
                "amount": round(abs(t["amount"]), 2),
                "note": t.get("note"),
            })
        display_txns.sort(key=lambda x: x["date"], reverse=True)

        # Build ordered category rows
        all_cats = set(BUDGETS) | TRACKING_ONLY | set(cat_spending)
        rows = []
        for name in sorted(all_cats):
            spent = round(cat_spending.get(name, 0.0), 2)
            if name in TRACKING_ONLY:
                if spent > 0:
                    rows.append({"name": name, "spent": spent, "budget": 0, "tracking_only": True})
            else:
                rows.append({"name": name, "spent": spent, "budget": BUDGETS.get(name, 0), "tracking_only": False})
        rows.sort(key=lambda c: -(c["spent"] / c["budget"]) if c["budget"] else -c["spent"])

        total_spent = round(sum(c["spent"] for c in rows if not c["tracking_only"]), 2)

        months_out[month_key] = {
            "label": month_label(month_key),
            "total_spent": total_spent,
            "total_budget": TOTAL_BUDGET,
            "days_left": days_left(month_key),
            "categories": rows,
            "transactions": display_txns,
        }

    return {
        "generated_at": raw.get("generated_at", datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")),
        "accounts_included": raw.get("accounts_included", []),
        "months": months_out,
    }


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "txns_raw.json"
    with open(src) as f:
        raw = json.load(f)
    data = build(raw)
    with open("data.json", "w") as f:
        json.dump(data, f, indent=2)
    total_tx = sum(len(m["transactions"]) for m in data["months"].values())
    print(f"Wrote data.json — {len(data['months'])} months, {total_tx} transactions")
