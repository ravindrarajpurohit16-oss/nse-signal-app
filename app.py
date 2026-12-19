import streamlit as st
import pandas as pd
import yfinance as yf
from datetime import datetime
from indicators import get_data, live_px, eval_rule
from watchlists import (
    TOP_20_NIFTY, NIFTY_50, NIFTY_NEXT_50,
    NIFTY_MIDCAP_SELECT, NIFTY_SMALLCAP_SELECT, fetch_nse_index_csv
)

st.set_page_config(page_title="NSE DIY Technical Screener & Backtest Lab", page_icon="🔍", layout="wide")

st.markdown("""
<style>
.stApp { background-color: #0B0E14; }
.scan-card {
    background: #151924; padding: 14px; border-radius: 10px;
    border-left: 4px solid #3B82F6; margin-bottom: 10px;
    box-shadow: 0 3px 8px rgba(0,0,0,0.25);
}
.badge-match {
    background: rgba(59, 130, 246, 0.18); color: #60A5FA;
    padding: 3px 10px; border-radius: 6px; font-weight: 700; font-size: 12px;
}
.login-box {
    background: #151924; padding: 24px; border-radius: 14px;
    border: 1px solid #232938; max-width: 450px; margin: 40px auto;
}
</style>
""", unsafe_allow_html=True)

# ==========================================
# SUBSCRIBER ACCESS CODE GATE
# ==========================================
VALID_CODE = st.secrets.get("ACCESS_CODE", "PRO2026")
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    st.markdown("<div class='login-box'><h3>🔐 NSE DIY Screener Terminal</h3><p style='color:#9BA3B4;'>Enter your subscriber access code to unlock the technical screener & backtest lab.</p></div>", unsafe_allow_html=True)
    c_l1, c_l2, c_l3 = st.columns([1, 2, 1])
    with c_l2:
        entered_code = st.text_input("Access Code:", type="password", placeholder="Enter access code...")
        if st.button("🔓 Unlock Terminal", type="primary", use_container_width=True):
            if entered_code.strip() == VALID_CODE:
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("❌ Invalid Access Code. Please check and try again.")
    st.stop()

# ==========================================
# MAIN APPLICATION (UNLOCKED)
# ==========================================
@st.cache_data(ttl=300)
def get_index_quote(ticker: str):
    df = yf.download(ticker, period="5d", interval="1d", progress=False)
    if df.empty or len(df) < 2:
        return 0.0, 0.0
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    curr = float(df['Close'].iloc[-1])
    prev = float(df['Close'].iloc[-2])
    return round(curr, 2), round(((curr - prev) / prev) * 100, 2)

h1, h2 = st.columns([4, 1])
h1.markdown("### 🔍 NSE DIY Technical Screener & Backtest Lab")
if h2.button("🔒 Lock", use_container_width=True):
    st.session_state.authenticated = False
    st.rerun()

st.caption("Objective Technical Condition Scanner & Historical Simulator | Educational & Analytical Tool Only")

n_px, n_chg = get_index_quote("^NSEI")
b_px, b_chg = get_index_quote("^NSEBANK")
ic1, ic2 = st.columns(2)
ic1.metric("NIFTY 50", f"{n_px:,.2f}", f"{n_chg:+.2f}%")
ic2.metric("BANK NIFTY", f"{b_px:,.2f}", f"{b_chg:+.2f}%")

with st.expander("⚙️ Risk Calculator & Index Universe", expanded=False):
    c_cap, c_rsk = st.columns(2)
    cap = c_cap.number_input("Reference Capital (₹)", 100000, 50000000, 600000, 50000)
    risk_pct = c_rsk.slider("Max Risk Cap per Simulation (%)", 0.5, 3.0, 1.5, 0.25)
    max_risk = cap * (risk_pct / 100.0)
    st.caption(f"Calculated Risk Budget per Setup: **₹{max_risk:,.0f}**")

    idx_choice = st.selectbox("📌 Select NSE Index Universe:", [
        "Top 20 Nifty 50 (Default - Fast)", "Nifty 50", "Nifty Next 50",
        "Nifty 100 (50 + Next 50)", "Nifty Midcap Select",
        "Nifty Smallcap Select", "Nifty 200 (Auto-Fetch)",
        "Nifty 500 (Auto-Fetch)", "Custom Watchlist (Up to 500)"
    ])
    idx_map = {
        "Top 20 Nifty 50 (Default - Fast)": TOP_20_NIFTY,
        "Nifty 50": NIFTY_50,
        "Nifty Next 50": NIFTY_NEXT_50,
        "Nifty 100 (50 + Next 50)": NIFTY_50 + ", " + NIFTY_NEXT_50,
        "Nifty Midcap Select": NIFTY_MIDCAP_SELECT,
        "Nifty Smallcap Select": NIFTY_SMALLCAP_SELECT,
    }
    if idx_choice in idx_map:
        base_list = idx_map[idx_choice]
    elif "Auto-Fetch" in idx_choice:
        base_list = fetch_nse_index_csv(idx_choice)
    else:
        base_list = TOP_20_NIFTY

    stocks_txt = st.text_area("NSE Symbols (Comma-Separated):", value=base_list, height=100)
    raw_list = [s.strip().upper() for s in stocks_txt.split(",") if s.strip()]
    choices = list(dict.fromkeys(raw_list))[:500]

with st.expander("🛠️ DIY Formula Builder (30+ Technical Variables)", expanded=True):
    st.caption(
        "Variables: Open, High, Low, Close, Volume, Vol_SMA_20, High_52W, Low_52W, VWAP_20, "
        "EMA_9, EMA_13, EMA_20, EMA_50, EMA_100, EMA_200, SMA_10, SMA_20, SMA_50, SMA_100, SMA_200, "
        "RSI_14, RSI_7, STOCH_K, STOCH_D, CCI_20, WILLR_14, ROC_10, MFI_14, MACD, MACD_SIGNAL, "
        "MACD_HIST, ADX_14, PLUS_DI, MINUS_DI, SUPERTREND, ST_DIR, ATR_14, BB_UPPER, BB_MID, "
        "BB_LOWER, KC_UPPER, KC_LOWER, TENKAN_9, KIJUN_26, SENKOU_A, SENKOU_B, Prev_Close, "
        "Prev_EMA_9, Prev_EMA_20, Prev_RSI_14, Prev_MACD, Prev_MACD_SIGNAL, Prev_ST_DIR"
    )
    sample_filter = st.selectbox("Load Sample Technical Filter:", [
        "Custom Formula (Edit Below)",
        "Above 200-SMA + Supertrend Bullish + ADX > 20",
        "20-EMA Pullback + Volume > 1.2x Avg",
        "52-Week High Proximity (Within 2%) + High Volume",
        "RSI(14) Oversold (< 40) Above 200-SMA",
        "MACD Line Above Signal Line + RSI > 50"
    ])
    if sample_filter == "Above 200-SMA + Supertrend Bullish + ADX > 20":
        f_entry = "ST_DIR == 1 and ADX_14 > 20 and Close > SMA_200 and RSI_14 > 52"
        f_exit = "ST_DIR == -1 or Close < EMA_20"
    elif sample_filter == "20-EMA Pullback + Volume > 1.2x Avg":
        f_entry = "Close > EMA_50 and EMA_50 > SMA_200 and Low <= EMA_20 * 1.01 and Close > EMA_20 and Volume > 1.2 * Vol_SMA_20"
        f_exit = "Close < EMA_20"
    elif sample_filter == "52-Week High Proximity (Within 2%) + High Volume":
        f_entry = "Close >= High_52W * 0.98 and Volume > 1.5 * Vol_SMA_20 and Close > SMA_50"
        f_exit = "Close < SMA_50"
    elif sample_filter == "RSI(14) Oversold (< 40) Above 200-SMA":
        f_entry = "Close > SMA_200 and RSI_14 < 40 and Close > Open"
        f_exit = "RSI_14 > 70 or Close < SMA_50"
    elif sample_filter == "MACD Line Above Signal Line + RSI > 50":
        f_entry = "MACD > MACD_SIGNAL and Prev_MACD <= Prev_MACD_SIGNAL and RSI_14 > 50"
        f_exit = "MACD < MACD_SIGNAL"
    else:
        f_entry = "Close > EMA_20 and EMA_20 > SMA_50 and RSI_14 > 50 and Volume > Vol_SMA_20"
        f_exit = "Close < EMA_20"

    entry_formula = st.text_input("Primary Scan Condition (Entry Filter):", value=f_entry)
    exit_formula = st.text_input("Secondary Scan Condition (Exit Filter):", value=f_exit)
    r1, r2 = st.columns(2)
    sim_sl_pct = r1.number_input("Backtest Stop-Loss Buffer (%):", 1.0, 15.0, 4.0, 0.5)
    sim_rr = r2.number_input("Backtest Reward Multiple (1:X):", 1.0, 5.0, 2.5, 0.5)

if "sim_open" not in st.session_state:
    st.session_state.sim_open = []
if "sim_closed" not in st.session_state:
    st.session_state.sim_closed = []

t1, t2, t3 = st.tabs(["🔍 Live Technical Screener", "🧪 Historical Strategy Simulator", "📝 Virtual Portfolio Sandbox"])

# ==========================================
# TAB 1: PURE DIY TECHNICAL SCREENER
# ==========================================
with t1:
    if st.button("🔄 Run Technical Scan", type="primary", use_container_width=True):
        st.cache_data.clear()

    matched_cards, full_table = [], []
    for sym in choices:
        df = get_data(sym, "1y")
        if df.empty:
            continue
        td = df.iloc[-1]
        ltp = round(float(td['Close']), 2)
        rsi_v = round(float(td['RSI_14']), 1) if pd.notna(td['RSI_14']) else 0.0
        adx_v = round(float(td['ADX_14']), 1) if pd.notna(td['ADX_14']) else 0.0
        st_lbl = "Bullish" if td['ST_DIR'] == 1 else "Bearish"

        m_entry = eval_rule(td, entry_formula)
        m_exit = eval_rule(td, exit_formula)
        status = "Primary Match" if m_entry else ("Exit Filter Match" if m_exit else "No Match")

        if m_entry:
            ref_sl = round(ltp * (1 - sim_sl_pct / 100.0), 2)
            rk = max(ltp - ref_sl, 0.01)
            ref_qty = int(max_risk // rk)
            matched_cards.append((sym, ltp, rsi_v, adx_v, st_lbl, ref_sl, ref_qty))

        full_table.append({
            "Symbol": sym,
            "Last Close (₹)": ltp,
            "Scan Status": status,
            "RSI (14)": rsi_v,
            "ADX (14)": adx_v,
            "Supertrend": st_lbl,
            "20-EMA": round(float(td['EMA_20']), 1),
            "50-SMA": round(float(td['SMA_50']), 1),
            "200-SMA": round(float(td['SMA_200']), 1)
        })

    st.markdown(f"#### 📌 Stocks Matching Primary Filter ({len(matched_cards)} of {len(choices)})")
    if not matched_cards:
        st.info("No symbols in the selected index currently match your Primary Scan Condition.")
    else:
        for sym, ltp, rsi_v, adx_v, st_lbl, ref_sl, ref_qty in matched_cards:
            st.markdown(f"""
            <div class="scan-card">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <span style="font-size:17px; font-weight:700;">{sym}</span>
                    <span class="badge-match">FILTER MATCHED</span>
                </div>
                <div style="margin-top:6px; font-size:13px; color:#D1D5DB;">
                    Close: <b>₹{ltp}</b> &nbsp;|&nbsp; RSI(14): <b>{rsi_v}</b> &nbsp;|&nbsp; ADX(14): <b>{adx_v}</b> &nbsp;|&nbsp; Supertrend: <b>{st_lbl}</b><br>
                    Position Sizing Ref ({sim_sl_pct}% SL): <b>{ref_qty} units</b> (Ref SL: ₹{ref_sl})
                </div>
            </div>
            """, unsafe_allow_html=True)

    st.markdown("#### 📊 Complete Technical Data Table")
    df_full = pd.DataFrame(full_table)
    if not df_full.empty:
        only_match = st.checkbox("Show Only Matched Symbols in Table", value=False)
        if only_match:
            df_full = df_full[df_full["Scan Status"] != "No Match"]
        st.dataframe(df_full, use_container_width=True)
        st.download_button(
            label="📥 Download Screener Results (CSV)",
            data=df_full.to_csv(index=False).encode("utf-8"),
            file_name=f"NSE_Screener_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            use_container_width=True
        )

# ==========================================
# TAB 2: HISTORICAL STRATEGY SIMULATOR
# ==========================================
with t2:
    st.subheader(f"🧪 Historical Simulation ({len(choices)} Symbols | Ranked by Simulated Net P&L)")
    bt_per = st.selectbox("Historical Lookback Period:", ["1y", "2y", "3y", "5y", "10y"], index=2)

    if st.button(f"▶️ Simulate Formula Across {len(choices)} Symbols ({bt_per.upper()})", type="primary", use_container_width=True):
        summary_rows, all_logs = [], {}
        prog = st.progress(0)
        for idx, sym in enumerate(choices):
            prog.progress((idx + 1) / max(len(choices), 1))
            dfb = get_data(sym, bt_per)
            if dfb.empty: continue
            trd, active, ep, sp, tp_px, q, ed = [], False, 0.0, 0.0, 0.0, 0, ""
            for i in range(205, len(dfb) - 1):
                td, nx = dfb.iloc[i], dfb.iloc[i + 1]
                nd = dfb.index[i + 1].strftime("%Y-%m-%d")
                if not active:
                    if eval_rule(td, entry_formula):
                        ep = round(float(nx['Open']), 2)
                        sp = round(ep * (1 - sim_sl_pct / 100.0), 2)
                        rk = ep - sp
                        if rk > 0:
                            tp_px = round(ep + sim_rr * rk, 2)
                            q = int(max_risk // rk)
                            if q > 0:
                                active, ed = True, nd
                else:
                    xp, rsn = None, ""
                    if nx['Low'] <= sp: xp, rsn = sp, "Stop Buffer Hit"
                    elif nx['High'] >= tp_px: xp, rsn = tp_px, "Multiple Hit"
                    elif eval_rule(td, exit_formula): xp, rsn = round(float(nx['Open']), 2), "Exit Filter Match"
                    if xp is not None:
                        trd.append({"Start Date": ed, "Start (₹)": ep, "End Date": nd, "End (₹)": xp, "Units": q, "Trigger": rsn, "Simulated P&L (₹)": round((xp - ep) * q, 2)})
                        active = False
            if trd:
                dft = pd.DataFrame(trd)
                wins = len(dft[dft["Simulated P&L (₹)"] > 0])
                summary_rows.append({"Symbol": sym, "Simulations": len(dft), "Positive %": round((wins / len(dft)) * 100, 1), "Simulated Net P&L (₹)": round(float(dft["Simulated P&L (₹)"].sum()), 2)})
                all_logs[sym] = dft
        prog.empty()
        if summary_rows:
            st.session_state.bt_summary = pd.DataFrame(summary_rows).sort_values(by="Simulated Net P&L (₹)", ascending=False).reset_index(drop=True)
            st.session_state.bt_all_trades = all_logs
        else:
            st.warning("No completed simulations matched your formula in this period.")

    if "bt_summary" in st.session_state and not st.session_state.bt_summary.empty:
        dfr = st.session_state.bt_summary
        m1, m2, m3 = st.columns(3)
        m1.metric("Symbols Tested", len(dfr))
        m2.metric("Net Positive Symbols", f"{len(dfr[dfr['Simulated Net P&L (₹)']>0])} / {len(dfr)}")
        m3.metric("Total Simulated P&L", f"₹{dfr['Simulated Net P&L (₹)'].sum():,.0f}")
        st.dataframe(dfr, use_container_width=True)
        st.download_button(
            label="📥 Download Ranked Backtest Summary (CSV)",
            data=dfr.to_csv(index=False).encode("utf-8"),
            file_name=f"Backtest_Summary_{bt_per}_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            use_container_width=True
        )

        st.divider()
        sel_s = st.selectbox("Inspect Simulation Log:", dfr["Symbol"].tolist())
        if sel_s in st.session_state.bt_all_trades:
            df_log = st.session_state.bt_all_trades[sel_s]
            st.dataframe(df_log, use_container_width=True)
            st.download_button(
                label=f"📥 Download {sel_s} Trade Log (CSV)",
                data=df_log.to_csv(index=False).encode("utf-8"),
                file_name=f"{sel_s}_Simulation_Log.csv",
                mime="text/csv"
            )

# ==========================================
# TAB 3: VIRTUAL PORTFOLIO SANDBOX
# ==========================================
with t3:
    inv = sum(x["Entry"] * x["Qty"] for x in st.session_state.sim_open)
    real = sum(x["Simulated P&L"] for x in st.session_state.sim_closed)
    unreal = sum((live_px(x["Stock"]) - x["Entry"]) * x["Qty"] for x in st.session_state.sim_open if live_px(x["Stock"]) > 0)
    cash = cap + real - inv
    k1, k2 = st.columns(2)
    k1.metric("Virtual Balance", f"₹{cash:,.0f}", f"Allocated: ₹{inv:,.0f}")
    k2.metric("Simulated Net P&L", f"₹{unreal + real:,.0f}", f"Open: ₹{unreal:,.0f}")

    with st.expander("➕ Log Virtual Position", expanded=True):
        o1, o2 = st.columns(2)
        ps = o1.selectbox("Symbol:", choices, key="pts")
        lp = live_px(ps)
        pe = o2.number_input("Entry Price (₹):", 1.0, 100000.0, lp if lp > 0 else 100.0, 1.0)
        o3, o4 = st.columns(2)
        psl = o3.number_input("Stop Reference (₹):", 1.0, 100000.0, round(pe * 0.96, 2), 1.0)
        sq = int(max_risk // max(pe - psl, 1.0))
        pq = o4.number_input("Units:", 1, 100000, max(sq, 1), 1)
        if st.button("✅ Add to Virtual Sandbox", type="primary", use_container_width=True):
            if pe * pq > cash:
                st.error("Exceeds virtual balance.")
            else:
                st.session_state.sim_open.append({"Stock": ps, "Entry": pe, "SL": psl, "Qty": pq})
                st.rerun()

    if st.session_state.sim_open:
        st.markdown("#### 📂 Open Sandbox Positions")
        for idx, t in enumerate(st.session_state.sim_open):
            cp = live_px(t["Stock"]) or t["Entry"]
            pnl = round((cp - t["Entry"]) * t["Qty"], 2)
            ca, cb = st.columns([4, 1])
            ca.write(f"**{t['Stock']}** | Units: {t['Qty']} | Start: ₹{t['Entry']} | Current: ₹{cp} | P&L: **₹{pnl:,.0f}**")
            if cb.button("Close", key=f"cl_{idx}"):
                st.session_state.sim_closed.append({"Symbol": t["Stock"], "Start": t["Entry"], "End": cp, "Units": t["Qty"], "Simulated P&L": pnl, "Closed On": datetime.now().strftime("%Y-%m-%d")})
                st.session_state.sim_open.pop(idx)
                st.rerun()

    if st.session_state.sim_closed:
        st.markdown("#### 📜 Closed Sandbox Log")
        df_closed = pd.DataFrame(st.session_state.sim_closed)
        st.dataframe(df_closed, use_container_width=True)
        st.download_button(
            label="📥 Download Sandbox History (CSV)",
            data=df_closed.to_csv(index=False).encode("utf-8"),
            file_name=f"Sandbox_History_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            use_container_width=True
        )

st.divider()
st.caption("⚠️ Disclaimer: This software is a DIY technical screening and historical simulation utility for educational purposes only. It does not constitute SEBI-registered investment advice or stock recommendations.")
