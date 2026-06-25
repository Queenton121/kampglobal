"""
seed_data.py — KampGlobal Dashboard (sqlite3 version, no SQLAlchemy needed)
Run once before launching the app:  python seed_data.py
Add --reset flag to wipe and re-seed: python seed_data.py --reset
"""

import sqlite3, random, sys, calendar
from datetime import date

random.seed(42)

DB_PATH     = "kampglobal.db"
START_MONTH = date(2024, 1, 1)
NUM_MONTHS  = 12

COMPANIES = ["KampFarm","KampBuild","KampTech","KampFoundation","KampLogistics","KampMedia"]

EXPENSE_CATEGORIES = [
    "Salaries","Raw Materials","Rent/Utilities","Transport/Logistics",
    "Marketing","Equipment","Maintenance","Administration"
]

CROPS = [
    ("Maize",800),("Beans",1500),("Tomatoes",2200),("Onions",1800),
    ("Cabbage",1200),("Cassava",900),("Groundnuts",3500),("Potatoes",1100),
]

MEAL_TYPES = ["Breakfast","Lunch","Dinner"]
LOCATIONS  = ["Kampala Central","Kawempe","Makindye","Nakawa","Rubaga","Wakiso"]

MONTHLY_TOTAL_REVENUE = [
    140_000_000, 155_000_000, 210_000_000, 270_000_000,
    340_000_000, 400_000_000, 380_000_000, 390_000_000,
    400_000_000, 420_000_000, 450_000_000, 480_000_000,
]

COMPANY_WEIGHTS = {
    "KampFarm":       [.30,.28,.26,.24,.23,.22,.21,.20,.19,.18,.17,.16],
    "KampBuild":      [.25,.25,.24,.23,.22,.21,.20,.20,.19,.18,.17,.16],
    "KampTech":       [.10,.11,.12,.13,.14,.15,.16,.17,.18,.19,.20,.21],
    "KampLogistics":  [.15,.15,.15,.15,.15,.15,.15,.15,.15,.16,.16,.17],
    "KampMedia":      [.08,.09,.10,.11,.12,.13,.14,.14,.15,.15,.16,.16],
    "KampFoundation": [.12,.12,.13,.14,.14,.14,.14,.14,.14,.14,.14,.14],
}

EXPENSE_RATIOS = [.68,.67,.66,.65,.64,.63,.63,.62,.62,.61,.61,.60]


def add_months(d, n):
    month = d.month - 1 + n
    year  = d.year + month // 12
    month = month % 12 + 1
    return d.replace(year=year, month=month, day=1)


def random_date_in_month(year, month):
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, random.randint(1, last_day))


def main():
    reset = "--reset" in sys.argv
    print(f"\n{'='*50}")
    print("  KampGlobal Seed Script")
    print(f"  Database : {DB_PATH}")
    print(f"  Reset    : {reset}")
    print(f"{'='*50}\n")

    conn = sqlite3.connect(DB_PATH)
    cur  = conn.cursor()

    # Create tables
    cur.executescript("""
        CREATE TABLE IF NOT EXISTS farm_production (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entry_date DATE NOT NULL,
            crop_name TEXT NOT NULL,
            quantity_kg REAL NOT NULL DEFAULT 0,
            unit_price REAL NOT NULL DEFAULT 0,
            notes TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS foundation_meals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entry_date DATE NOT NULL,
            meal_type TEXT NOT NULL,
            beneficiaries INTEGER NOT NULL DEFAULT 0,
            location TEXT,
            notes TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS monthly_revenue (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            revenue_month DATE NOT NULL,
            company TEXT NOT NULL,
            amount_ugx REAL NOT NULL DEFAULT 0,
            notes TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS monthly_expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            expense_month DATE NOT NULL,
            category TEXT NOT NULL,
            company TEXT NOT NULL,
            amount_ugx REAL NOT NULL DEFAULT 0,
            description TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
    """)
    print("✅ Tables ready\n")

    if reset:
        for tbl in ["monthly_revenue","monthly_expenses","farm_production","foundation_meals"]:
            cur.execute(f"DELETE FROM {tbl}")
        print("🗑️  Existing data cleared\n")

    # ── Revenue ──────────────────────────────────────────────────────────
    print("Seeding revenue...")
    rev_rows = []
    for mo in range(NUM_MONTHS):
        target   = MONTHLY_TOTAL_REVENUE[mo]
        month_dt = add_months(START_MONTH, mo)
        month_s  = month_dt.strftime("%Y-%m-01")
        for co in COMPANIES:
            amount = round(target * COMPANY_WEIGHTS[co][mo] + random.randint(-2_000_000, 2_000_000))
            amount = max(amount, 500_000)
            rev_rows.append((month_s, co, float(amount), "Seeded"))

    cur.executemany(
        "INSERT INTO monthly_revenue (revenue_month, company, amount_ugx, notes) VALUES (?,?,?,?)",
        rev_rows
    )
    print(f"  ✅ {len(rev_rows)} revenue records")

    # ── Expenses ─────────────────────────────────────────────────────────
    print("Seeding expenses...")
    exp_rows = []
    for mo in range(NUM_MONTHS):
        pool     = round(MONTHLY_TOTAL_REVENUE[mo] * EXPENSE_RATIOS[mo])
        month_dt = add_months(START_MONTH, mo)
        month_s  = month_dt.strftime("%Y-%m-01")
        per_co   = pool // len(COMPANIES)
        for co in COMPANIES:
            per_cat = per_co // len(EXPENSE_CATEGORIES)
            for cat in EXPENSE_CATEGORIES:
                jitter = random.randint(-int(per_cat * 0.2), int(per_cat * 0.2))
                amount = max(per_cat + jitter, 50_000)
                exp_rows.append((month_s, cat, co, float(amount),
                                 f"{cat} – {month_dt.strftime('%b %Y')}"))

    cur.executemany(
        "INSERT INTO monthly_expenses (expense_month, category, company, amount_ugx, description) VALUES (?,?,?,?,?)",
        exp_rows
    )
    print(f"  ✅ {len(exp_rows)} expense records")

    # ── Farm production ───────────────────────────────────────────────────
    print("Seeding farm production...")
    farm_rows = []
    for mo in range(NUM_MONTHS):
        month_dt = add_months(START_MONTH, mo)
        for crop, price in random.sample(CROPS, k=random.randint(3, 8)):
            entry_date = random_date_in_month(month_dt.year, month_dt.month)
            quantity   = round(random.uniform(80, 800), 1)
            unit_price = round(price * random.uniform(0.9, 1.15))
            farm_rows.append((str(entry_date), crop, quantity, unit_price, f"Harvest batch {mo+1}"))

    cur.executemany(
        "INSERT INTO farm_production (entry_date, crop_name, quantity_kg, unit_price, notes) VALUES (?,?,?,?,?)",
        farm_rows
    )
    print(f"  ✅ {len(farm_rows)} farm records")

    # ── Foundation meals ──────────────────────────────────────────────────
    print("Seeding foundation meals...")
    meal_rows = []
    for mo in range(NUM_MONTHS):
        month_dt  = add_months(START_MONTH, mo)
        daily_avg = int(200 + mo * 50)
        for _ in range(random.randint(10, 15)):
            entry_date = random_date_in_month(month_dt.year, month_dt.month)
            bens       = random.randint(int(daily_avg * 0.7), int(daily_avg * 1.3))
            meal_rows.append((
                str(entry_date),
                random.choice(MEAL_TYPES),
                bens,
                random.choice(LOCATIONS),
                f"Session {mo+1}"
            ))

    cur.executemany(
        "INSERT INTO foundation_meals (entry_date, meal_type, beneficiaries, location, notes) VALUES (?,?,?,?,?)",
        meal_rows
    )
    print(f"  ✅ {len(meal_rows)} meals records")

    conn.commit()
    conn.close()

    print(f"\n{'='*50}")
    print("✅ Seed complete! Run:  streamlit run app.py")
    print(f"{'='*50}\n")


if __name__ == "__main__":
    main()
