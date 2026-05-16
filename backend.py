# backend.py
# CyberNova Analytics - Complete FastAPI Backend
# Student Name: Amantle Magotho
# Module: CET333 Product Development

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd
import numpy as np
from datetime import datetime, timedelta, timezone
import random
from collections import deque
import threading
import time
from typing import Optional
import uvicorn

app = FastAPI(title="CyberNova Analytics API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Constants ────────────────────────────────────────────────────────────────
COUNTRIES = [
    "United States", "United Kingdom", "Germany", "France", "Canada",
    "Australia", "Japan", "Brazil", "India", "Netherlands",
    "Spain", "Italy", "Sweden", "Singapore", "South Africa"
]

SERVICES = ["Cloud Storage", "AI Analytics", "Cybersecurity", "Data Pipeline", "Edge Computing"]
INDUSTRIES = ["Technology", "Finance", "Healthcare", "Retail", "Manufacturing", "Education"]
AD_CHANNELS = ["Google Ads", "LinkedIn", "Meta", "Twitter/X", "Email", "Content Marketing"]

COUNTRY_WEIGHTS = [0.30, 0.12, 0.10, 0.08, 0.09, 0.06, 0.05, 0.04, 0.04, 0.03, 0.03, 0.02, 0.02, 0.01, 0.01]

# ─── Data Buffer ──────────────────────────────────────────────────────────────
data_buffer = deque(maxlen=500)
buffer_lock = threading.Lock()

def get_current_utc():
    """Get current UTC datetime (timezone-aware)"""
    return datetime.now(timezone.utc)

def generate_record(timestamp: datetime) -> dict:
    country = random.choices(COUNTRIES, weights=COUNTRY_WEIGHTS)[0]
    service = random.choice(SERVICES)
    industry = random.choice(INDUSTRIES)
    channel = random.choice(AD_CHANNELS)

    requests = random.randint(1, 15)
    conversion_rate = random.gauss(0.32, 0.08)
    conversion_rate = max(0.05, min(0.80, conversion_rate))
    conversions = round(requests * conversion_rate)

    satisfaction = random.gauss(4.2, 0.5)
    satisfaction = round(max(1.0, min(5.0, satisfaction)), 2)

    ad_spend = round(random.uniform(50, 800), 2)
    cpl = round(random.uniform(15, 120), 2)
    leads = max(1, int(ad_spend / cpl))
    roi = round((random.gauss(2.4, 0.6)), 2)
    roi = max(0.3, roi)
    revenue = round(ad_spend * roi, 2)

    webinar_reg = random.randint(0, 25)
    whitepaper_dl = random.randint(0, 40)
    engagement = webinar_reg + whitepaper_dl + random.randint(0, 30)

    return {
        "timestamp": timestamp.isoformat(),
        "country": country,
        "service": service,
        "industry": industry,
        "channel": channel,
        "requests": requests,
        "conversions": conversions,
        "conversion_rate": round(conversion_rate * 100, 2),
        "satisfaction": satisfaction,
        "ad_spend": ad_spend,
        "revenue": revenue,
        "roi": roi,
        "cost_per_lead": cpl,
        "leads": leads,
        "webinar_registrations": webinar_reg,
        "whitepaper_downloads": whitepaper_dl,
        "total_engagement": engagement,
    }

def seed_historical_data():
    """Seed buffer with data from Jan 2024 to now."""
    now = get_current_utc()
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    total_seconds = int((now - start).total_seconds())

    with buffer_lock:
        for _ in range(300):
            offset = random.randint(0, total_seconds)
            ts = start + timedelta(seconds=offset)
            data_buffer.append(generate_record(ts))

        sorted_data = sorted(data_buffer, key=lambda x: x["timestamp"])
        data_buffer.clear()
        data_buffer.extend(sorted_data)

def realtime_generator():
    """Continuously generate new records every 0.5s."""
    while True:
        record = generate_record(get_current_utc())
        with buffer_lock:
            data_buffer.append(record)
        time.sleep(0.5)

# ─── Startup ──────────────────────────────────────────────────────────────────
seed_historical_data()
gen_thread = threading.Thread(target=realtime_generator, daemon=True)
gen_thread.start()

# ─── Helpers ──────────────────────────────────────────────────────────────────
def get_dataframe(
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        country: Optional[str] = None,
        service: Optional[str] = None,
) -> pd.DataFrame:
    with buffer_lock:
        records = list(data_buffer)

    if not records:
        return pd.DataFrame()

    df = pd.DataFrame(records)
    # Fixed: Use format='ISO8601' to handle microseconds
    df["timestamp"] = pd.to_datetime(df["timestamp"], format='ISO8601')

    if start_date:
        df = df[df["timestamp"] >= pd.to_datetime(start_date)]
    if end_date:
        df = df[df["timestamp"] <= pd.to_datetime(end_date) + timedelta(days=1)]
    if country and country != "All":
        df = df[df["country"] == country]
    if service and service != "All":
        df = df[df["service"] == service]

    return df

# ─── Routes ───────────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok", "records": len(data_buffer), "timestamp": get_current_utc().isoformat()}

@app.get("/meta")
def meta():
    return {
        "countries": ["All"] + COUNTRIES,
        "services": ["All"] + SERVICES,
        "industries": INDUSTRIES,
        "channels": AD_CHANNELS,
    }

@app.get("/data/raw")
def raw_data(
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        country: Optional[str] = None,
        service: Optional[str] = None,
        limit: int = 100,
):
    df = get_dataframe(start_date, end_date, country, service)
    if df.empty:
        return {"records": [], "total": 0}
    df = df.sort_values("timestamp", ascending=False).head(limit)
    # Convert timestamp to string for JSON serialization
    records = df.to_dict("records")
    for r in records:
        if "timestamp" in r:
            r["timestamp"] = r["timestamp"].isoformat()
    return {"records": records, "total": len(records)}

@app.get("/kpis/sales")
def sales_kpis(
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        country: Optional[str] = None,
        service: Optional[str] = None,
):
    df = get_dataframe(start_date, end_date, country, service)
    if df.empty:
        return {}

    # Previous period delta
    if start_date and end_date:
        s = pd.to_datetime(start_date)
        e = pd.to_datetime(end_date)
        delta = e - s
        prev_df = get_dataframe(
            (s - delta - timedelta(days=1)).strftime("%Y-%m-%d"),
            (s - timedelta(days=1)).strftime("%Y-%m-%d"),
            country, service
        )
    else:
        prev_df = pd.DataFrame()

    def pct_change(curr, prev):
        if prev == 0:
            return 0.0
        return round((curr - prev) / prev * 100, 1)

    total_req = int(df["requests"].sum())
    total_conv = int(df["conversions"].sum())
    conv_rate = round(df["conversion_rate"].mean(), 2)
    avg_sat = round(df["satisfaction"].mean(), 2)
    
    # Handle empty data for top_region
    if df.empty or df["country"].isna().all():
        top_region = "N/A"
    else:
        top_region = df.groupby("country")["requests"].sum().idxmax()

    prev_req = int(prev_df["requests"].sum()) if not prev_df.empty else total_req * 0.9
    prev_conv = int(prev_df["conversions"].sum()) if not prev_df.empty else total_conv * 0.88
    prev_rate = round(prev_df["conversion_rate"].mean(), 2) if not prev_df.empty else conv_rate * 0.95
    prev_sat = round(prev_df["satisfaction"].mean(), 2) if not prev_df.empty else avg_sat * 0.98

    return {
        "total_requests": total_req,
        "total_conversions": total_conv,
        "conversion_rate": conv_rate,
        "avg_satisfaction": avg_sat,
        "top_region": top_region,
        "deltas": {
            "requests": pct_change(total_req, prev_req),
            "conversions": pct_change(total_conv, prev_conv),
            "conversion_rate": pct_change(conv_rate, prev_rate),
            "satisfaction": pct_change(avg_sat, prev_sat),
        }
    }

@app.get("/kpis/advertising")
def advertising_kpis(
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        country: Optional[str] = None,
        service: Optional[str] = None,
):
    df = get_dataframe(start_date, end_date, country, service)
    if df.empty:
        return {}

    total_spend = round(df["ad_spend"].sum(), 2)
    total_revenue = round(df["revenue"].sum(), 2)
    overall_roi = round(total_revenue / total_spend, 2) if total_spend > 0 else 0
    
    # Handle empty data for best_channel
    if df.empty or df["channel"].isna().all():
        best_channel = "N/A"
    else:
        best_channel = df.groupby("channel")["roi"].mean().idxmax()

    return {
        "total_ad_spend": total_spend,
        "total_revenue": total_revenue,
        "overall_roi": overall_roi,
        "best_channel": best_channel,
    }

@app.get("/kpis/marketing")
def marketing_kpis(
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        country: Optional[str] = None,
        service: Optional[str] = None,
):
    df = get_dataframe(start_date, end_date, country, service)
    if df.empty:
        return {}

    return {
        "webinar_registrations": int(df["webinar_registrations"].sum()),
        "whitepaper_downloads": int(df["whitepaper_downloads"].sum()),
        "avg_satisfaction": round(df["satisfaction"].mean(), 2),
        "total_engagement": int(df["total_engagement"].sum()),
    }

@app.get("/kpis/executive")
def executive_kpis(
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        country: Optional[str] = None,
        service: Optional[str] = None,
):
    df = get_dataframe(start_date, end_date, country, service)
    if df.empty:
        return {}

    total_spend = df["ad_spend"].sum()
    total_revenue = df["revenue"].sum()

    return {
        "overall_roi": round(total_revenue / total_spend, 2) if total_spend > 0 else 0,
        "total_revenue": round(total_revenue, 2),
        "avg_satisfaction": round(df["satisfaction"].mean(), 2),
        "conversion_rate": round(df["conversion_rate"].mean(), 2),
    }

@app.get("/charts/geo")
def geo_data(
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        country: Optional[str] = None,
        service: Optional[str] = None,
):
    df = get_dataframe(start_date, end_date, country, service)
    if df.empty:
        return {"data": []}

    geo = df.groupby("country").agg(
        requests=("requests", "sum"),
        conversions=("conversions", "sum"),
        satisfaction=("satisfaction", "mean"),
        revenue=("revenue", "sum"),
    ).reset_index()
    geo["satisfaction"] = geo["satisfaction"].round(2)
    geo["revenue"] = geo["revenue"].round(2)
    return {"data": geo.to_dict("records")}

@app.get("/charts/industry")
def industry_data(
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        country: Optional[str] = None,
        service: Optional[str] = None,
):
    df = get_dataframe(start_date, end_date, country, service)
    if df.empty:
        return {"data": []}

    ind = df.groupby("industry").agg(
        requests=("requests", "sum"),
        conversions=("conversions", "sum"),
    ).reset_index()
    return {"data": ind.to_dict("records")}

@app.get("/charts/service")
def service_data(
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        country: Optional[str] = None,
        service: Optional[str] = None,
):
    df = get_dataframe(start_date, end_date, country, service)
    if df.empty:
        return {"data": []}

    svc = df.groupby("service").agg(
        requests=("requests", "sum"),
        revenue=("revenue", "sum"),
    ).reset_index()
    svc["revenue"] = svc["revenue"].round(2)
    return {"data": svc.to_dict("records")}

@app.get("/charts/channel_roi")
def channel_roi(
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        country: Optional[str] = None,
        service: Optional[str] = None,
):
    df = get_dataframe(start_date, end_date, country, service)
    if df.empty:
        return {"data": []}

    ch = df.groupby("channel").agg(
        roi=("roi", "mean"),
        ad_spend=("ad_spend", "sum"),
        leads=("leads", "sum"),
        cost_per_lead=("cost_per_lead", "mean"),
    ).reset_index()
    ch["roi"] = ch["roi"].round(2)
    ch["ad_spend"] = ch["ad_spend"].round(2)
    ch["cost_per_lead"] = ch["cost_per_lead"].round(2)
    return {"data": ch.to_dict("records")}

@app.get("/charts/content_engagement")
def content_engagement(
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        country: Optional[str] = None,
        service: Optional[str] = None,
):
    df = get_dataframe(start_date, end_date, country, service)
    if df.empty:
        return {"data": []}

    ch = df.groupby("channel").agg(
        webinar_registrations=("webinar_registrations", "sum"),
        whitepaper_downloads=("whitepaper_downloads", "sum"),
        total_engagement=("total_engagement", "sum"),
    ).reset_index()
    return {"data": ch.to_dict("records")}

@app.get("/charts/satisfaction_trend")
def satisfaction_trend(
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        country: Optional[str] = None,
        service: Optional[str] = None,
):
    df = get_dataframe(start_date, end_date, country, service)
    if df.empty:
        return {"data": []}

    df["date"] = df["timestamp"].dt.date
    trend = df.groupby("date").agg(satisfaction=("satisfaction", "mean")).reset_index()
    trend["satisfaction"] = trend["satisfaction"].round(2)
    trend["date"] = trend["date"].astype(str)
    return {"data": trend.to_dict("records")}

@app.get("/charts/forecast")
def forecast(
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        country: Optional[str] = None,
        service: Optional[str] = None,
):
    from sklearn.linear_model import LinearRegression

    df = get_dataframe(start_date, end_date, country, service)
    if df.empty or len(df) < 5:
        return {"historical": [], "forecast": [], "summary": {}}

    df["date"] = df["timestamp"].dt.date
    daily = df.groupby("date").agg(revenue=("revenue", "sum")).reset_index()
    daily = daily.sort_values("date")

    if len(daily) < 3:
        return {"historical": [], "forecast": [], "summary": {}}

    X = np.arange(len(daily)).reshape(-1, 1)
    y = daily["revenue"].values

    model = LinearRegression()
    model.fit(X, y)

    y_pred_train = model.predict(X)
    residuals = y - y_pred_train
    std_resid = np.std(residuals)

    hist = []
    for i, row in daily.iterrows():
        hist.append({
            "date": str(row["date"]),
            "revenue": round(row["revenue"], 2),
        })

    last_idx = len(daily)
    last_date = daily["date"].iloc[-1]
    fc = []
    for j in range(1, 8):
        idx = last_idx + j - 1
        pred = model.predict([[idx]])[0]
        pred = max(0, pred)
        fc_date = (last_date + timedelta(days=j)).strftime("%Y-%m-%d")
        fc.append({
            "date": fc_date,
            "revenue": round(pred, 2),
            "lower": round(max(0, pred - 1.96 * std_resid), 2),
            "upper": round(pred + 1.96 * std_resid, 2),
        })

    fc_revenues = [f["revenue"] for f in fc]
    growth_rate = 0.0
    if len(hist) >= 2:
        last_hist = hist[-1]["revenue"]
        first_forecast = fc[0]["revenue"] if fc else last_hist
        growth_rate = round((first_forecast - last_hist) / last_hist * 100, 1) if last_hist > 0 else 0.0

    return {
        "historical": hist,
        "forecast": fc,
        "summary": {
            "next_7_days_total": round(sum(fc_revenues), 2),
            "daily_average": round(np.mean(fc_revenues), 2),
            "growth_rate": growth_rate,
        }
    }

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)