import streamlit as st
import pandas as pd
import yfinance as yf
from indicators import get_data, live_px, eval_rule
from watchlists import (
    TOP_20_NIFTY, NIFTY_50, NIFTY_NEXT_50,
    NIFTY_MIDCAP_SELECT, NIFTY_SMALLCAP_SELECT, fetch_nse_index_csv
)

st.set_page_config(page_title="ProTrade NSE Terminal", page_icon="📈", layout="wide")

# Custom Broker-Style CSS
st.markdown("""
<style>
.stApp { background-color: #0B0E14; }
.ticker-box {
    background: #151924; padding: 12px 16px; border-radius: 10px;
    border: 1px solid #232938; margin-bottom: 10px;
}
.trade-card {
    background: #151924; padding: 15px; border-radius: 12px;
    border-left: 5px solid #00D09C; margin-bottom: 12px;
    box-shadow: 0 4px 10px rgba(0,0,0,0.3);
}
.sell-card {
    background: #151924; padding: 15px; border-radius: 12px;
    border-left: 5px solid #EB5B3C; margin-bottom: 12px;
}
.badge-buy {
    background: rgba(0, 208, 156, 0.15); color: #00D09C;
    padding: 3px 10px; border-radius: 6px; font-weight: 700; font-size: 13px;
}
.badge-sell {
    background: rgba(235, 91, 60, 0.15); color: #EB5B3C;
    padding: 3px 10px; border-radius: 6px; font-weight: 700; font-size: 13px;
}
</style>
""", unsafe_allow_html=True)

@st.cache_data(ttl=300)
def get_index_quote(ticker: str):
    df = yf.download(ticker, period="5d", interval="1d", progress=False)
    if df.empty or len(df) < 2:
        return 0.0, 0.0
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    curr = float(df['Close'].iloc[-1])
    prev = float(df['Close'].iloc[-2])
    chg = ((curr - prev) / prev) * 100
    return round(curr, 2), round(chg, 2)

# Top Broker Header & Live Index Bar
st.markdown("### 📈 ProTrade NSE Terminal")
n_px, n_chg = get_index_quote("^NSEI")
b_px, b_chg = get_index_quote("^NSEBANK")
ic1, ic2 = st.columns(2)
ic1.metric("NIFTY 50", f"{n_px:,.2f}", f"{n_chg:+.2f}%")
ic2.metric("BANK NIFTY", f"{b_px:,.2f}", f"{b_chg:+.2f}%")

with st.expander("⚙️ Portfolio Capital & Index Selector", expanded=False):
    c_cap, c_rsk = st.columns(2)
    cap = c_cap.number_input("Trading Capital (₹)", 500000, 50000000, 600000, 50000)
    risk_pct = c_rsk.slider("Risk per Trade (%)", 0.5, 3.0, 1.5, 0.25)
    max_risk = cap * (risk_pct / 100.0)
    st.caption(f"Max Risk Cap per Trade: **₹{max_risk:,.0f}**")

    idx_choice = st.selectbox("📌 Select Market Index:", [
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

    stocks_txt = st.text_area("Watchlist Symbols:", value=base_list, height=100)
    raw_list = [s.strip().upper() for s in stocks_txt.split(",") if s.strip()]
    choices = list(dict.fromkeys(raw_list))[:500]

with st.expander("✍️ Custom Strategy Script Builder", expanded=False):
    preset = st.selectbox("Preset Strategy:", [
        "Institutional Trend + ADX (Recommended)",
        "Pullback Bounce in Uptrend",
        "Ichimoku + MACD Breakout",
        "Custom (Type Your Own)"
    ])
    if preset == "Institutional Trend + ADX (Recommended)":
        b_def = "ST_DIR == 1 and ADX_14 > 20 and Close > SMA_200 and RSI_14 > 52 and RSI_14 < 72"
        s_def = "ST_DIR == -1 or Close < EMA_20"
    elif preset == "Pullback Bounce in Uptrend":
        b_def = "EMA_50 > SMA_200 and Close > SMA_200 and RSI_14 < 48 and Close > EMA_9"
        s_def = "RSI_14 > 72 or Close < EMA_20"
    elif preset == "Ichimoku + MACD Breakout":
        b_def = "Close > SENKOU_A and Close > SENKOU_B and MACD > MACD_SIGNAL and Volume > 1.3 * Vol_SMA_20"
        s_def = "Close < KIJUN_26 or MACD < MACD_SIGNAL"
    else:
        b_def = "ST_DIR == 1 and RSI_14 > 52 and Close > EMA_50"
        s_def = "ST_DIR == -1 or Close < EMA_20"

    buy_rule = st.text_input("🟢 BUY Condition:", value=b_def)
    sell_rule = st.text_input("🔴 SELL Condition:", value=s_def)
    r1, r2 = st.columns(2)
    sl_pct = r1.number_input("Stop-Loss (%):", 1.0, 15.0, 4.5, 0.5)
    rr_val = r2.number_input("Reward Ratio (1:X):", 1.0, 5.0, 3.0, 0.5)

if "p_open" not in st.session_state:
    st.session_state.p_open = []
if "p_closed" not in st.session_state:
    st.session_state.p_closed = []

t1, t2, t3 = st.tabs(["⚡ Trade Signals", "📊 Backtest Lab", "💼 Paper Portfolio"])

# ==========================================
# TAB 1: BROKER-STYLE TRADE CARDS
# ==========================================
with t1:
    c_m1, c_m2 = st.columns([3, 1])
    mode = c_m1.radio("Strategy:", ["Built-in Swing & Positional", "✍️ Custom Script"], horizontal=True)
    if c_m2.button("🔄 Refresh", use_container_width=True):
        st.cache_data.clear()

    cards, all_rows = [], []
    for sym in choices:
        df = get_data(sym, "1y")
        if df.empty:
            continue
        td, pv = df.iloc[-1], df.iloc[-2]
        c_px = round(float(td['Close']), 2)

        if mode == "✍️ Custom Script":
            if eval_rule(td, buy_rule):
                e = round(float(td['High']) * 1.001, 2)
                stop = round(e * (1 - sl_pct / 100.0), 2)
                rk = e - stop
                if rk > 0:
                    q = int(max_risk // rk)
                    tgt = round(e + rr_val * rk, 2)
                    cards.append(("BUY", sym, "Custom Script", c_px, f"₹{e}", f"₹{stop}", f"₹{tgt}", q))
            elif eval_rule(td, sell_rule):
                ex = round(float(td['Low']) * 0.999, 2)
                cards.append(("SELL", sym, "Custom Script", c_px, f"Exit < ₹{ex}", "-", "-", "All"))
            all_rows.append({"Stock": sym, "LTP": f"₹{c_px}", "RSI": round(float(td['RSI_14']), 1)})
        else:
            up = (td['Close'] > td['EMA_50']) and (td['EMA_50'] > td['SMA_200'])
            pb = (pv['Low'] <= pv['EMA_20'] * 1.01) and (td['Close'] > td['EMA_20']) and (td['Close'] > td['Open'])
            vs = td['Volume'] > (1.2 * td['Vol_SMA_20'])
            if up and pb and vs:
                e = round(float(td['High']) * 1.001, 2)
                stop = round(float(td['Swing_Low_5D']) * 0.995, 2)
                rk = e - stop
                if rk > 0:
                    cards.append(("BUY", sym, "Swing (2–15d)", c_px, f"₹{e}", f"₹{stop}", f"₹{round(e + 2.5*rk, 2)}", int(max_risk // rk)))
            elif (td['Close'] < td['EMA_20']) and (pv['Close'] >= pv['EMA_20']):
                cards.append(("SELL", sym, "Swing Exit", c_px, f"Exit < ₹{round(float(td['Low'])*0.999, 2)}", "-", "-", "All"))

            n52 = td['Close'] >= (td['High_52W'] * 0.98)
            sv = td['Volume'] > (1.5 * td['Vol_SMA_20'])
            a50 = td['Close'] > td['SMA_50']
            if n52 and sv and a50:
                e = round(float(td['High']) * 1.001, 2)
                stop = round(float(td['SMA_50']) * 0.99, 2)
                rk = e - stop
                if rk > 0:
                    cards.append(("BUY", sym, "Positional (3–12w)", c_px, f"₹{e}", f"₹{stop}", f"₹{round(e + 3.0*rk, 2)}", int(max_risk // rk)))
            elif (td['Close'] < td['SMA_50']) and (pv['Close'] >= pv['SMA_50']):
                cards.append(("SELL", sym, "Positional Exit", c_px, f"Exit < ₹{round(float(td['Low'])*0.999, 2)}", "-", "-", "All"))
            all_rows.append({"Stock": sym, "LTP": f"₹{c_px}", "EMA 20": round(float(td['EMA_20']), 1), "SMA 50": round(float(td['SMA_50']), 1)})

    st.markdown(f"#### 🎯 Actionable Setups ({len(cards)} Found)")
    if not cards:
        st.info("No active BUY or SELL setups triggered right now. All watchlist stocks are in HOLD.")
    else:
        for side, sym, strat, ltp, ent, sl, tgt, qty in cards:
            css_cls = "trade-card" if side == "BUY" else "sell-card"
            bdg_cls = "badge-buy" if side == "BUY" else "badge-sell"
            st.markdown(f"""
            <div class="{css_cls}">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <span style="font-size:18px; font-weight:700;">{sym} <span style="font-size:12px; color:#9BA3B4;">({strat})</span></span>
                    <span class="{bdg_cls}">{side}</span>
                </div>
                <div style="margin-top:8px; font-size:14px; color:#D1D5DB;">
                    LTP: <b>₹{ltp}</b> &nbsp;|&nbsp; Entry: <b>{ent}</b> &nbsp;|&nbsp; Qty: <b>{qty}</b><br>
                    Stop-Loss: <span style="color:#EB5B3C;"><b>{sl}</b></span> &nbsp;|&nbsp; Target: <span style="color:#00D09C;"><b>{tgt}</b></span>
                </div>
            </div>
            """, unsafe_allow_html=True)

    with st.expander("📋 View Full Watchlist Market Watch", expanded=False):
        st.dataframe(pd.DataFrame(all_rows), use_container_width=True)

# ==========================================
# TAB 2: BACKTEST LAB (1Y - 10Y)
# ==========================================
with t2:
    bc1, bc2 = st.columns(2)
    bt_str = bc1.selectbox("Strategy:", ["✍️ Custom Script", "Swing (20-EMA)", "Positional (52W)"])
    bt_per = bc2.selectbox("Period:", ["1y", "2y", "3y", "5y", "10y"], index=2)

    if st.button(f"▶️ Run {bt_per.upper()} Backtest ({len(choices)} Stocks)", type="primary", use_container_width=True):
        summary_rows, all_logs = [], {}
        prog = st.progress(0)
        for idx, sym in enumerate(choices):
            prog.progress((idx + 1) / max(len(choices), 1))
            dfb = get_data(sym, bt_per)
            if dfb.empty: continue
            trd, active, ep, sp, tp_px, q, ed = [], False, 0.0, 0.0, 0.0, 0, ""
            for i in range(205, len(dfb) - 1):
                td, pv, nx = dfb.iloc[i], dfb.iloc[i - 1], dfb.iloc[i + 1]
                nd = dfb.index[i + 1].strftime("%Y-%m-%d")
                if not active:
                    trig = False
                    if bt_str == "✍️ Custom Script" and eval_rule(td, buy_rule):
                        te = round(float(td['High']) * 1.001, 2)
                        ts = round(te * (1 - sl_pct / 100.0), 2)
                        rk = te - ts
                        if rk > 0 and nx['High'] >= te:
                            ep = max(te, round(float(nx['Open']), 2))
                            sp, tp_px, q, trig = ts, round(ep + rr_val * rk, 2), int(max_risk // rk), True
                    elif bt_str == "Swing (20-EMA)":
                        up = (td['Close'] > td['EMA_50']) and (td['EMA_50'] > td['SMA_200'])
                        pb = (pv['Low'] <= pv['EMA_20'] * 1.01) and (td['Close'] > td['EMA_20']) and (td['Close'] > td['Open'])
                        if up and pb and td['Volume'] > 1.2 * td['Vol_SMA_20']:
                            te = round(float(td['High']) * 1.001, 2)
                            ts = round(float(td['Swing_Low_5D']) * 0.995, 2)
                            rk = te - ts
                            if rk > 0 and nx['High'] >= te:
                                ep = max(te, round(float(nx['Open']), 2))
                                sp, tp_px, q, trig = ts, round(ep + 2.5 * rk, 2), int(max_risk // rk), True
                    elif bt_str == "Positional (52W)":
                        if pd.notna(td['High_52W']) and td['Close'] >= td['High_52W'] * 0.98 and td['Volume'] > 1.5 * td['Vol_SMA_20'] and td['Close'] > td['SMA_50']:
                            te = round(float(td['High']) * 1.001, 2)
                            ts = round(float(td['SMA_50']) * 0.99, 2)
                            rk = te - ts
                            if rk > 0 and nx['High'] >= te:
                                ep = max(te, round(float(nx['Open']), 2))
                                sp, tp_px, q, trig = ts, round(ep + 3.0 * rk, 2), int(max_risk // rk), True
                    if trig and q > 0: active, ed = True, nd
                else:
                    xp, rsn = None, ""
                    if nx['Low'] <= sp: xp, rsn = sp, "Stop-Loss"
                    elif nx['High'] >= tp_px: xp, rsn = tp_px, "Target Hit"
                    elif bt_str == "✍️ Custom Script" and eval_rule(td, sell_rule): xp, rsn = round(float(nx['Open']), 2), "Custom Sell"
                    elif bt_str == "Swing (20-EMA)" and td['Close'] < td['EMA_20']: xp, rsn = round(float(nx['Open']), 2), "< 20-EMA"
                    elif bt_str == "Positional (52W)" and td['Close'] < td['SMA_50']: xp, rsn = round(float(nx['Open']), 2), "< 50-SMA"
                    if xp is not None:
                        trd.append({"Entry Date": ed, "Entry": ep, "Exit Date": nd, "Exit": xp, "Qty": q, "Reason": rsn, "Net P&L": round((xp - ep) * q, 2)})
                        active = False
            if trd:
                dft = pd.DataFrame(trd)
                wins = len(dft[dft["Net P&L"] > 0])
                summary_rows.append({"Stock": sym, "Trades": len(dft), "Win %": round((wins / len(dft)) * 100, 1), "Net P&L (₹)": round(float(dft["Net P&L"].sum()), 2)})
                all_logs[sym] = dft
        prog.empty()
        if summary_rows:
            st.session_state.bt_summary = pd.DataFrame(summary_rows).sort_values(by="Net P&L (₹)", ascending=False).reset_index(drop=True)
            st.session_state.bt_all_trades = all_logs

    if "bt_summary" in st.session_state and not st.session_state.bt_summary.empty:
        dfr = st.session_state.bt_summary
        m1, m2, m3 = st.columns(3)
        m1.metric("Stocks Traded", len(dfr))
        m2.metric("Profitable", f"{len(dfr[dfr['Net P&L (₹)']>0])} / {len(dfr)}")
        m3.metric("Total Net P&L", f"₹{dfr['Net P&L (₹)'].sum():,.0f}")
        st.dataframe(dfr, use_container_width=True)
        sel_s = st.selectbox("Inspect Trades:", dfr["Stock"].tolist())
        if sel_s in st.session_state.bt_all_trades:
            st.dataframe(st.session_state.bt_all_trades[sel_s], use_container_width=True)

# ==========================================
# TAB 3: PAPER PORTFOLIO
# ==========================================
with t3:
    inv = sum(x["Entry"] * x["Qty"] for x in st.session_state.p_open)
    real = sum(x["PnL"] for x in st.session_state.p_closed)
    unreal = sum((live_px(x["Stock"]) - x["Entry"]) * x["Qty"] for x in st.session_state.p_open if live_px(x["Stock"]) > 0)
    cash = cap + real - inv
    k1, k2 = st.columns(2)
    k1.metric("Available Margin", f"₹{cash:,.0f}", f"Invested: ₹{inv:,.0f}")
    k2.metric("Total Virtual P&L", f"₹{unreal + real:,.0f}", f"Open: ₹{unreal:,.0f}")

    with st.expander("➕ Place Virtual Order", expanded=True):
        o1, o2 = st.columns(2)
        ps = o1.selectbox("Symbol:", choices, key="pts")
        pst = o2.selectbox("Type:", ["Custom", "Swing", "Positional"], key="ptst")
        lp = live_px(ps)
        o3, o4 = st.columns(2)
        pe = o3.number_input("Entry (₹):", 1.0, 100000.0, lp if lp > 0 else 100.0, 1.0)
        psl = o4.number_input("SL (₹):", 1.0, 100000.0, round(pe * 0.96, 2), 1.0)
        o5, o6 = st.columns(2)
        ptg = o5.number_input("Target (₹):", 1.0, 100000.0, round(pe * 1.10, 2), 1.0)
        sq = int(max_risk // max(pe - psl, 1.0))
        pq = o6.number_input("Qty:", 1, 100000, max(sq, 1), 1)
        if st.button("✅ Buy Virtual", type="primary", use_container_width=True):
            if pe * pq > cash:
                st.error("Insufficient virtual margin.")
            else:
                st.session_state.p_open.append({"Stock": ps, "Strategy": pst, "Entry": pe, "SL": psl, "Target": ptg, "Qty": pq})
                st.rerun()

    if st.session_state.p_open:
        st.markdown("#### 📂 Active Positions")
        for idx, t in enumerate(st.session_state.p_open):
            cp = live_px(t["Stock"]) or t["Entry"]
            pnl = round((cp - t["Entry"]) * t["Qty"], 2)
            ca, cb = st.columns([4, 1])
            ca.write(f"**{t['Stock']}** | Qty: {t['Qty']} | Avg: ₹{t['Entry']} | LTP: ₹{cp} | P&L: **₹{pnl:,.0f}**")
            if cb.button("Exit", key=f"cl_{idx}"):
                st.session_state.p_closed.append({"Stock": t["Stock"], "Entry": t["Entry"], "Exit": cp, "Qty": t["Qty"], "PnL": pnl})
                st.session_state.p_open.pop(idx)
                st.rerun()

    if st.session_state.p_closed:
        st.markdown("#### 📜 Order Book (Closed)")
        st.dataframe(pd.DataFrame(st.session_state.p_closed), use_container_width=True)
