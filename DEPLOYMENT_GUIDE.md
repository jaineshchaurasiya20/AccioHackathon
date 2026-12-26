# Zippto Night Owl Intelligence — Deployment Guide

This guide documents how to deploy **Zippto Night Owl Intelligence** publicly on **Streamlit Community Cloud** from GitHub (`https://github.com/jaineshchaurasiya20/AccioHackathon`).

---

## 1. Repository & Entrypoint Configuration

| Setting | Value |
|---|---|
| **GitHub Repository** | `https://github.com/jaineshchaurasiya20/AccioHackathon` |
| **Visibility** | Public (required for free Streamlit Community Cloud public access) |
| **Branch** | `main` |
| **Main File Path (Entrypoint)** | `app.py` |
| **Python Version** | `3.11` or `3.12` (recommended in Advanced Settings on Streamlit Cloud) |
| **Dependencies File** | `requirements.txt` |
| **Secrets Required** | None (app runs 100% deterministically with DuckDB; optional LLM API keys are not required) |

---

## 2. How Cloud Initialization Works

- All source CSV/JSON datasets (`data/orders.csv`, `customers.csv`, `stores.csv`, `riders.csv`, `experiment_assignment.csv`, `cost_sheet.json`, `cost_rider_by_hour.csv`) are committed in the repository.
- Large generated warehouse artifacts (`data/processed/*.parquet` and `data/processed/zippto.duckdb`, ~131 MB) are intentionally excluded via `.gitignore` to stay well under GitHub's 100 MB file limit.
- On the first cold boot in a fresh container, `dashboard/data_loader.py` automatically runs `src/cleaning/validation.py` once (with a loading spinner and `512 MB` DuckDB memory limit), builds the Parquet files and DuckDB database cleanly, and caches the shared DataFrames via `@st.cache_resource` to minimize RAM usage.

---

## 3. Cloud Deployment Checklist (Fixed Before Deploy)

- **`requirements.txt`:** Added `tzdata>=2024.1` (ensures `Asia/Kolkata` timezone works on minimal Linux containers) and set `streamlit>=1.50.0` (ensures `width="stretch"` API compatibility).
- **`.streamlit/config.toml`:** Cleaned server config (removed deprecated `enableCORS = false` conflict) while preserving the dark-navy theme.
- **`dashboard/data_loader.py`:** Switched `load_processed_bundle()` to `@st.cache_resource`, added missing-raw-file validation with user-friendly `st.error()`, and added a first-boot spinner.
- **`src/cleaning/validation.py`:** Added `gc.collect()` after freeing `raw_orders` and `SET memory_limit='512MB';` for DuckDB table creation inside Streamlit Community Cloud's 1 GB free-tier memory envelope.
- **Security:** Zero API keys, tokens, or local Windows paths in committed code. `Ask the Data` uses strict read-only DuckDB + `SET enable_external_access = false;` + validated SELECT-only SQL allowlist.

---

## 4. Step-by-Step Deployment on Streamlit Community Cloud

1. Open [https://share.streamlit.io/](https://share.streamlit.io/) and sign in with GitHub (`jaineshchaurasiya20`).
2. Click **Create app** → **Yup, I have an app**.
3. Fill in:
   - **Repository:** `jaineshchaurasiya20/AccioHackathon`
   - **Branch:** `main`
   - **Main file path:** `app.py`
   - **App URL (optional):** e.g., `zippto-night-owl`
4. Open **Advanced settings**, select Python **`3.12`** (or `3.11`), and leave **Secrets** empty.
5. Click **Deploy!** and wait ~2–4 minutes for pip installation and first-boot warehouse creation.
6. Open the generated `https://...streamlit.app` URL in an **incognito/private browser window** to confirm no login is required.

---

## 5. Local Reproduction

```bash
pip install -r requirements.txt
python -m src.cleaning.validation
pytest -v
streamlit run app.py
```

## 6. Post-Deploy Verification Checklist

- [ ] Opens in an incognito browser window without GitHub/Streamlit login.
- [ ] Page `01 · Executive Overview` KPIs and charts render with no exceptions.
- [ ] Sidebar global filters dynamically update pages `01` and `04`.
- [ ] Page `02 · Data Quality Audit` shows `340,249` raw → `316,981` delivered (`PASS`).
- [ ] Page `03 · 12 Business Questions` shows `12 / 12 PASS` (SQL == Python).
- [ ] Page `04 · Unit Economics` waterfall and city table match `reports/cfo_memo.md`.
- [ ] Page `05 · Experiment Lab` shows SRM pass, ITT table, and novelty decay chart.
- [ ] Page `06 · Customer Intelligence` shows repeat rate and selection-bias DiD chart.
- [ ] Page `07 · Demand Forecast` renders 4-week forecast and 14-day backtest.
- [ ] Page `08 · Ask the Data` answers a question and blocks `DROP TABLE`.
