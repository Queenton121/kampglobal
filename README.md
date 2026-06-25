# 🌍 KampGlobal Integrated Business Dashboard

A **Streamlit** multi-page business intelligence dashboard for **KampGlobal Ltd.**,
covering farm operations, foundation impact, and consolidated financial analytics
across all subsidiaries — with PDF P&L export and secure login.

---

## 📁 Project Structure

```
kampglobal/
├── app.py                  ← Main Streamlit application (all pages in one file)
├── seed_data.py            ← Pre-populates the database with 12 months of data
├── requirements.txt        ← Python dependencies
├── README.md               ← This file
├── .gitignore              ← Prevents secrets and DB from being committed
└── .streamlit/
    └── secrets.toml        ← Login credentials (DO NOT commit to Git)
```

The database file `kampglobal.db` is created automatically on first run.

---

## 🚀 Quick Start (Local)

### 1. Clone / download the project

```bash
git clone https://your-repo-url/kampglobal.git
cd kampglobal
```

### 2. Create a virtual environment

```bash
python -m venv venv
# On Linux/macOS:
source venv/bin/activate
# On Windows:
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure login credentials

Edit `.streamlit/secrets.toml`:

```toml
[auth]
username = "admin"
password = "your-secure-password"   # ← Change this!
```

### 5. Seed the database (optional but recommended)

```bash
python seed_data.py
```

This inserts 12 months of realistic KampGlobal data:
- Revenue milestones: UGX 500M (Mo 3) → UGX 1.5B (Mo 6) → UGX 4B (Mo 12)
- Farm production records for 8 crops
- Foundation meals across 6 Kampala locations
- Expenses by category per subsidiary

To reset and re-seed from scratch:

```bash
python seed_data.py --reset
```

### 6. Run the app

```bash
streamlit run app.py
```

Open your browser at **http://localhost:8501**

---

## 📊 Dashboard Pages

| Page | Description |
|------|-------------|
| **Executive Summary** | Top-level KPIs, revenue milestones, trend chart |
| **Farm Operations** | Crop production analytics, revenue by crop, monthly trends |
| **Foundation Analytics** | Beneficiaries served, meal types, location breakdown |
| **Financial Overview** | P&L waterfall, revenue by company, expense breakdown, PDF export |
| **Data Entry** | Forms to add farm records, meals, revenue, and expenses |

---

## 📄 Quarterly P&L PDF Export

1. Navigate to **Financial Overview**
2. Select a quarter (e.g. "Q1 2024") from the dropdown
3. Click **Generate PDF Report**
4. Click **Download** to save the PDF

The PDF includes:
- Cover page with summary metrics
- Revenue breakdown by company & month
- Expense breakdown by category & company
- Full P&L summary with margin analysis

---

## ☁️ Deployment — Streamlit Cloud (Free)

### Step 1: Push to GitHub
```bash
git init
git add app.py seed_data.py requirements.txt README.md .gitignore
# ⚠️ Do NOT add .streamlit/secrets.toml
git commit -m "Initial KampGlobal dashboard"
git remote add origin https://github.com/your-username/kampglobal.git
git push -u origin main
```

### Step 2: Deploy on Streamlit Cloud
1. Go to [share.streamlit.io](https://share.streamlit.io)
2. Sign in with GitHub
3. Click **New app**
4. Select your repository and set **Main file path** to `app.py`
5. Click **Advanced settings → Secrets**
6. Paste your secrets:
   ```toml
   [auth]
   username = "admin"
   password = "your-secure-password"
   ```
7. Click **Deploy**

> **Note on SQLite on Streamlit Cloud**: The SQLite DB is stored in the
> ephemeral filesystem — data entered via forms will reset when the app
> redeploys. For persistent production use, migrate to PostgreSQL (see below).

---

## 🌐 Deployment — Render.com

### Step 1: Create a Web Service
1. Go to [render.com](https://render.com) → **New → Web Service**
2. Connect your GitHub repository

### Step 2: Configure the service
| Setting | Value |
|---------|-------|
| **Environment** | Python 3 |
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `streamlit run app.py --server.port=$PORT --server.address=0.0.0.0` |

### Step 3: Set Environment Variables
In Render → your service → **Environment**:

| Key | Value |
|-----|-------|
| `KG_USERNAME` | `admin` |
| `KG_PASSWORD` | `your-secure-password` |

### Step 4: Add a Persistent Disk (optional)
To persist the SQLite database across deploys:
- Render → your service → **Disks** → **Add Disk**
- Mount path: `/data`
- Update `DB_PATH` in `app.py` to `/data/kampglobal.db`

### Step 5: Seed the database
After first deploy, open the Render **Shell** tab:
```bash
python seed_data.py
```

---

## 🔒 Security Notes

1. **Change the default password** in `secrets.toml` before any deployment
2. **Never commit** `.streamlit/secrets.toml` — it's in `.gitignore`
3. For multi-user production use, consider replacing the simple auth with
   [streamlit-authenticator](https://github.com/mkhorasani/Streamlit-Authenticator)
4. For production databases, use **PostgreSQL** on Supabase or Neon (free tier):
   - Update `DB_PATH` / connection string in `app.py`
   - SQLAlchemy supports PostgreSQL with zero code changes beyond the URL

---

## 🛠️ Upgrading to PostgreSQL (Production)

Install the adapter:
```bash
pip install psycopg2-binary
```

Update `get_engine()` in `app.py`:
```python
DB_URL = "postgresql://user:password@host:5432/kampglobal"
engine = create_engine(DB_URL)
```

All SQLAlchemy queries are already compatible — no other changes needed.

---

## 📦 Key Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| streamlit | ≥1.35 | Web framework & UI |
| pandas | ≥2.0 | Data manipulation |
| sqlalchemy | ≥2.0 | Database ORM |
| plotly | ≥5.18 | Interactive charts |
| reportlab | ≥4.0 | PDF generation |
| openpyxl | ≥3.1 | Excel export support |

---

## 📞 Support

For issues or feature requests, contact the KampGlobal tech team or
open an issue in the project repository.

---

*Built for KampGlobal Ltd. · Kampala, Uganda*
