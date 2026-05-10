"""Streamlit dashboard for Infra Device Management & Data Quality KPIs."""
import os
from datetime import datetime, timezone, timedelta

import httpx
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")

st.set_page_config(
    page_title="InfraDQ Dashboard",
    page_icon="🖧",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Auto-refresh every 60 s if available
try:
    from streamlit_autorefresh import st_autorefresh
    st_autorefresh(interval=60_000, key="auto_refresh")
except ImportError:
    pass


# ── API client ───────────────────────────────────────────────────────────────

@st.cache_data(ttl=30)
def fetch_devices(device_type: str | None = None):
    params = {}
    if device_type:
        params["device_type"] = device_type
    try:
        r = httpx.get(f"{API_BASE_URL}/devices", params=params, timeout=8)
        r.raise_for_status()
        return r.json()
    except Exception as exc:
        st.error(f"Could not fetch devices: {exc}")
        return []


@st.cache_data(ttl=30)
def fetch_kpis(window_hours: int):
    try:
        r = httpx.get(f"{API_BASE_URL}/dq/kpis", params={"window_hours": window_hours}, timeout=8)
        r.raise_for_status()
        return r.json()
    except Exception as exc:
        st.error(f"Could not fetch KPIs: {exc}")
        return None


@st.cache_data(ttl=30)
def fetch_device_dq(device_ids: list[str], window_hours: int):
    rows = []
    for did in device_ids:
        try:
            r = httpx.get(f"{API_BASE_URL}/dq/kpis/{did}", params={"window_hours": window_hours}, timeout=8)
            if r.status_code == 200:
                rows.extend(r.json())
        except Exception:
            pass
    return rows


@st.cache_data(ttl=30)
def fetch_metrics(device_id: str, from_dt: str, to_dt: str):
    try:
        r = httpx.get(
            f"{API_BASE_URL}/metrics",
            params={"device_id": device_id, "from_dt": from_dt, "to_dt": to_dt, "limit": 2000},
            timeout=10,
        )
        r.raise_for_status()
        return r.json()
    except Exception:
        return []


# ── Helpers ──────────────────────────────────────────────────────────────────

def score_color(score: float | None) -> str:
    if score is None:
        return "gray"
    if score >= 0.9:
        return "green"
    if score >= 0.7:
        return "orange"
    return "red"


def pct(score: float | None) -> str:
    return f"{score * 100:.1f}%" if score is not None else "N/A"


def delta_str(score: float | None) -> str | None:
    if score is None:
        return None
    if score >= 0.9:
        return "Good"
    if score >= 0.7:
        return "Degraded"
    return "Critical"


# ── Sidebar ──────────────────────────────────────────────────────────────────

with st.sidebar:
    st.title("🖧 InfraDQ")
    st.markdown("---")

    device_type_filter = st.selectbox(
        "Device Type",
        ["All", "network", "server"],
        index=0,
    )

    time_window = st.select_slider(
        "Time Window",
        options=[1, 3, 6, 12, 24, 48, 72, 168],
        value=24,
        format_func=lambda h: f"{h}h" if h < 24 else f"{h // 24}d",
    )

    all_devices = fetch_devices(device_type_filter if device_type_filter != "All" else None)
    device_names = [d["name"] for d in all_devices]
    device_name_to_id = {d["name"]: d["id"] for d in all_devices}

    selected_names = st.multiselect(
        "Filter Devices",
        options=device_names,
        default=[],
        placeholder="All devices",
    )
    selected_ids = [device_name_to_id[n] for n in selected_names] if selected_names else [d["id"] for d in all_devices]

    if st.button("🔄 Refresh Now"):
        st.cache_data.clear()
        st.rerun()

    st.markdown("---")
    st.caption(f"Last updated: {datetime.now(tz=timezone.utc).strftime('%H:%M:%S UTC')}")


# ── Header ────────────────────────────────────────────────────────────────────

st.title("Infrastructure Device Management & Data Quality")
st.markdown(f"Monitoring **{len(all_devices)} device(s)** | Window: **{time_window}h**")

if not all_devices:
    st.warning("No devices registered yet. Start the simulator: `docker compose --profile demo up`")
    st.stop()


# ── Row 1: KPI Scorecards ─────────────────────────────────────────────────────

kpis = fetch_kpis(time_window)

st.markdown("### Data Quality KPIs")
col1, col2, col3, col4 = st.columns(4)

kpi_defs = [
    (col1, "📦 Completeness", kpis.get("completeness") if kpis else None,
     "% of expected data points received"),
    (col2, "⏱ Freshness", kpis.get("freshness") if kpis else None,
     "% of devices reporting within expected interval"),
    (col3, "✅ Accuracy", kpis.get("accuracy") if kpis else None,
     "% of values passing range validation rules"),
    (col4, "🔍 Consistency", kpis.get("consistency") if kpis else None,
     "% of devices within fleet Z-score threshold"),
]

for col, label, score, help_text in kpi_defs:
    col.metric(
        label=label,
        value=pct(score),
        delta=delta_str(score),
        delta_color="normal" if (score or 0) >= 0.7 else "inverse",
        help=help_text,
    )


# ── Row 2: Per-Device DQ Heatmap ──────────────────────────────────────────────

st.markdown("### Per-Device Data Quality Heatmap")

dq_rows = fetch_device_dq(selected_ids, time_window)

if dq_rows:
    id_to_name = {v: k for k, v in device_name_to_id.items()}
    df_dq = pd.DataFrame(dq_rows)
    df_dq["device_name"] = df_dq["device_id"].map(id_to_name).fillna(df_dq["device_id"])

    # Keep latest score per device+kpi
    df_latest = (
        df_dq.sort_values("computed_at", ascending=False)
        .groupby(["device_name", "kpi_type"])
        .first()
        .reset_index()
    )
    pivot = df_latest.pivot(index="device_name", columns="kpi_type", values="score")
    kpi_order = [k for k in ["completeness", "freshness", "accuracy", "consistency"] if k in pivot.columns]
    pivot = pivot[kpi_order]

    fig_heat = go.Figure(
        go.Heatmap(
            z=pivot.values,
            x=[c.capitalize() for c in pivot.columns],
            y=pivot.index.tolist(),
            colorscale="RdYlGn",
            zmin=0,
            zmax=1,
            colorbar=dict(title="Score", tickformat=".0%"),
            text=[[f"{v:.1%}" if pd.notna(v) else "N/A" for v in row] for row in pivot.values],
            texttemplate="%{text}",
            hovertemplate="Device: %{y}<br>KPI: %{x}<br>Score: %{text}<extra></extra>",
        )
    )
    fig_heat.update_layout(
        height=max(200, len(pivot) * 40 + 80),
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="",
        yaxis_title="",
    )
    st.plotly_chart(fig_heat, use_container_width=True)
else:
    st.info("No DQ scores yet. Wait for the worker to run (every 60 s) or trigger manually.")
    if st.button("Trigger DQ Computation"):
        try:
            r = httpx.post(f"{API_BASE_URL}/dq/trigger", timeout=5)
            st.success("DQ computation triggered.")
        except Exception as exc:
            st.error(f"Failed to trigger: {exc}")


# ── Row 3: Time-Series Metric Charts ──────────────────────────────────────────

st.markdown("### Metric Trends")

display_device_name = st.selectbox(
    "Select device to inspect",
    options=device_names,
    index=0 if device_names else None,
)

if display_device_name:
    display_device_id = device_name_to_id[display_device_name]
    to_dt = datetime.now(tz=timezone.utc)
    from_dt = to_dt - timedelta(hours=time_window)
    metrics_raw = fetch_metrics(display_device_id, from_dt.isoformat(), to_dt.isoformat())

    if metrics_raw:
        df_metrics = pd.DataFrame(metrics_raw)
        df_metrics["collected_at"] = pd.to_datetime(df_metrics["collected_at"], utc=True)
        metric_names = sorted(df_metrics["metric_name"].unique())

        n_plots = len(metric_names)
        if n_plots > 0:
            fig_ts = make_subplots(
                rows=n_plots,
                cols=1,
                shared_xaxes=True,
                subplot_titles=metric_names,
                vertical_spacing=0.05,
            )

            # Get anomaly flags from latest consistency DQ details
            anomalous_metrics: set[str] = set()
            if dq_rows:
                for row in dq_rows:
                    if str(row.get("device_id")) == display_device_id and row.get("kpi_type") == "consistency":
                        by_metric = (row.get("details") or {}).get("by_metric", {})
                        for mn, detail in by_metric.items():
                            if detail.get("is_anomaly"):
                                anomalous_metrics.add(mn)

            for i, mn in enumerate(metric_names, start=1):
                sub = df_metrics[df_metrics["metric_name"] == mn].sort_values("collected_at")
                unit = sub["unit"].iloc[0] if not sub.empty else ""

                fig_ts.add_trace(
                    go.Scatter(
                        x=sub["collected_at"],
                        y=sub["value"],
                        mode="lines",
                        name=mn,
                        line=dict(color="royalblue", width=1.5),
                        showlegend=False,
                    ),
                    row=i,
                    col=1,
                )

                if mn in anomalous_metrics:
                    fig_ts.add_trace(
                        go.Scatter(
                            x=sub["collected_at"],
                            y=sub["value"],
                            mode="markers",
                            marker=dict(color="red", symbol="x", size=8),
                            name=f"{mn} anomaly",
                            showlegend=False,
                            hovertemplate=f"<b>ANOMALY</b><br>{mn}: %{{y:.2f}} {unit}<extra></extra>",
                        ),
                        row=i,
                        col=1,
                    )

                fig_ts.update_yaxes(title_text=unit, row=i, col=1)

            fig_ts.update_layout(
                height=max(300, n_plots * 180),
                margin=dict(l=10, r=10, t=40, b=10),
                title_text=f"{display_device_name} — last {time_window}h",
            )
            st.plotly_chart(fig_ts, use_container_width=True)
    else:
        st.info("No metric data for this device in the selected time window.")


# ── Row 4: Device Registry Table ──────────────────────────────────────────────

st.markdown("### Device Registry")

if all_devices:
    df_devices = pd.DataFrame(all_devices)[
        ["name", "device_type", "ip_address", "status", "expected_interval_seconds", "created_at"]
    ]
    df_devices.columns = ["Name", "Type", "IP", "Status", "Interval (s)", "Registered"]
    df_devices["Registered"] = pd.to_datetime(df_devices["Registered"]).dt.strftime("%Y-%m-%d %H:%M")

    def status_badge(s: str) -> str:
        return {"active": "🟢 Active", "inactive": "🔴 Inactive"}.get(s, "⚪ Unknown")

    df_devices["Status"] = df_devices["Status"].apply(status_badge)
    st.dataframe(df_devices, use_container_width=True, hide_index=True)
