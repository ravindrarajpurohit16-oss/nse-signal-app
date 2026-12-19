import streamlit as st
import pandas as pd
from indicators import get_data, live_px, eval_rule

st.set_page_config(page_title="NSE Pro Strategy App", layout="wide")
st.title("📊 NSE Pro Strategy, Backtest & Paper Trading")

NIFTY_100 = (
    "HDFCBANK, ICICIBANK, RELIANCE, BHARTIARTL, LT, SBIN, INFY, "
    "AXISBANK, KOTAKBANK, M&M, BAJFINANCE, ITC, ETERNAL, TCS, "
    "SUNPHARMA, TITAN, HINDUNILVR, MARUTI, BSE, NTPC, ULTRACEMCO, "
    "HCLTECH, HINDALCO, SHRIRAMFIN, BEL, ADANIPORTS, TATASTEEL, "
    "POWERGRID, BAJAJ-AUTO, JSWSTEEL, ASIANPAINT, BAJAJFINSV, "
    "GRASIM, INDIGO, NESTLEIND, EICHERMOT, TECHM, COALINDIA, "
    "TRENT, ONGC, APOLLOHOSP, ADANIENT, SBILIFE, JIOFIN, CIPLA, "
    "MAXHEALTH, DRREDDY, TATACONSUM, TMPV, HDFCLIFE, HAL, "
    "ADANIPOWER, DIVISLAB, DMART, HINDZINC, TVSMOTOR, DLF, WIPRO, "
    "MOTHERSON, ADANIGREEN, CHOLAFIN, SIEMENS, ADANIENSOL, ABB, "
    "TATACAP, TORNTPHARM, IOC, VEDL, CGPOWER, BPCL, PIDILITIND, "
    "MUTHOOTFIN, JINDALSTEL, VBL, HDFCAMC, ZYDUSLIFE, BRITANNIA, "
    "BOSCHLTD, HYUNDAI, UNITDSPR, CANBK, BANKBARODA, PNB, PFC, "
    "RECLTD, GAIL, IRFC, MAZDOCK, GODREJCP, LTIM, SOLARINDS, "
    "POLYCAB, LICI, DABUR, HAVELLS, MARICO, BAJAJHLDNG, "
    "ICICIPRULI, ICICIGI, SBICARD"
)

with st.expander("⚙️ Capital & Watchlist Settings", expanded=False):
    cap = st.number_input("Capital (₹)", 500000, 50000000, 600000, 50000)
    risk_pct = st.slider("Risk per Trade (%)", 0.5, 3.0, 1.5, 0.25)
    max_risk = cap * (risk_pct / 100.0)
    st.info(f"Max Risk per Trade: ₹{max_risk:,.0f}")
    stocks_txt = st.text_area("NSE Stocks:", value=NIFTY_100, height=110)

with st.expander("✍️ Custom Strategy Script (30+ Indicators)", expanded=True):
    st.caption(
        "Vars: Open, High, Low, Close, Volume, Vol_SMA_20, High_52W, "
        "Low_52W, VWAP_20, EMA_9, EMA_13, EMA_20, EMA_50, EMA_100, "
        "EMA_200, SMA_10, SMA_20, SMA_50, SMA_100, SMA_200, RSI_14, "
        "RSI_7, STOCH_K, STOCH_D, CCI_20, WILLR_14, ROC_10, MFI_14, "
        "MACD, MACD_SIGNAL, MACD_HIST, ADX_14, PLUS_DI, MINUS_DI, "
        "SUPERTREND, ST_DIR, ATR_14, BB_UPPER, BB_MID, BB_LOWER, "
        "KC_UPPER, KC_LOWER, TENKAN_9, KIJUN_26, SENKOU_A, SENKOU_B, "
        "Prev_Close, Prev_EMA_9, Prev_EMA_20, Prev_RSI_14, "
        "Prev_MACD, Prev_MACD_SIGNAL, Prev_ST_DIR"
    )
    preset = st.selectbox("Strategy Preset:", [
        "Institutional Trend + ADX (Recommended)",
        "Pullback Bounce in Uptrend",
        "Ichimoku + MACD Volume Breakout",
        "Custom (Type Your Own Below)"
    ])
    if preset == "Institutional Trend + ADX (Recommended)":
        b_def = "ST_DIR == 1 and ADX_14 > 20 and Close > SMA_200 and RSI_14 > 52 and RSI_14 < 72"
        s_def = "ST_DIR == -1 or Close < EMA_20"
    elif preset == "Pullback Bounce in Uptrend":
        b_def = "EMA_50 > SMA_200 and Close > SMA_200 and RSI_14 < 48 and Close > EMA_9"
        s_def = "RSI_14 > 72 or Close < EMA_20"
    elif preset == "Ichimoku + MACD Volume Breakout":
        b_def = "Close > SENKOU_A and Close > SENKOU_B and MACD > MACD_SIGNAL and Volume > 1.3 * Vol_SMA_20"
        s_def = "Close < KIJUN_26 or MACD < MACD_SIGNAL"
    else:
        b_def = "ST_DIR == 1 and RSI_14 > 52 and Close > EMA_50"
        s_def = "ST_DIR == -1 or Close < EMA_20"

    c1, c2 = st.columns(2)
    buy_rule = c1.text_input("🟢 Custom BUY Script:", value=b_def)
    sell_rule = c2.text_input("🔴 Custom SELL Script:", value=s_def)
    r1, r2 = st.columns(2)
    sl_pct = r1.number_input("Custom SL (%):", 1.0, 15.0, 4.5, 0.5)
    rr_val = r2.number_input("Target R:R (1:X):", 1.0, 5.0, 3.0, 0.5)

if "p_open" not in st.session_state:
    st.session_state.p_open = []
if "p_closed" not in st.session_state:
    st.session_state.p_closed = []
if "bt_all_trades" not in st.session_state:
    st.session_state.bt_all_trades = {}

t1, t2, t3 = st.tabs(["📡 Live Signals", "🧪 Backtesting (All 100)", "📝 Paper Trading"])

def style_sig(val):
    if val == "BUY":
        return "background-color:#d4edda;color:#155724;font-weight:bold;"
    if val == "SELL":
        return "background-color:#f8d7da;color:#721c24;font-weight:bold;"
    if val == "HOLD":
        return "background-color:#fff3cd;color:#856404;"
    return ""

# ==========================================
# TAB 1: LIVE SIGNALS
# ==========================================
with t1:
    mode = st.radio("Mode:", ["Built-in Swing & Positional", "✍️ Custom Script"], horizontal=True)
    if st.button("🔄 Refresh Signals", type="primary", use_container_width=True):
        st.cache_data.clear()

    rows = []
    with st.spinner("Scanning Nifty 100..."):
        for s in stocks_txt.split(","):
            sym = s.strip().upper()
            if not sym:
                continue
            df = get_data(sym, "1y")
            if df.empty:
                continue
            td, pv = df.iloc[-1], df.iloc[-2]
            c_px = round(float(td['Close']), 2)

            if mode == "✍️ Custom Script":
                sig, ent, sl, tgt, qty = "HOLD", "-", "-", "-", "-"
                if eval_rule(td, buy_rule):
                    sig = "BUY"
                    e = round(float(td['High']) * 1.001, 2)
                    stop = round(e * (1 - sl_pct / 100.0), 2)
                    rk = e - stop
                    if rk > 0:
                        qty = int(max_risk // rk)
                        ent, sl, tgt = f"₹{e}", f"₹{stop}", f"₹{round(e + rr_val * rk, 2)}"
                elif eval_rule(td, sell_rule):
                    sig = "SELL"
                    ent = f"Exit < ₹{round(float(td['Low']) * 0.999, 2)}"
                    qty = "All Held"
                rows.append({
                    "Stock": sym, "Close": f"₹{c_px}",
                    "RSI": round(float(td['RSI_14']), 1) if pd.notna(td['RSI_14']) else "-",
                    "Signal": sig, "Entry/Exit": ent, "SL": sl, "Target": tgt, "Qty": qty
                })
            else:
                up = (td['Close'] > td['EMA_50']) and (td['EMA_50'] > td['SMA_200'])
                pb = (pv['Low'] <= pv['EMA_20'] * 1.01) and (td['Close'] > td['EMA_20']) and (td['Close'] > td['Open'])
                vs = td['Volume'] > (1.2 * td['Vol_SMA_20'])
                s_sig, s_e, s_sl, s_t, s_q = "HOLD", "-", "-", "-", "-"
                if up and pb and vs:
                    s_sig = "BUY"
                    e = round(float(td['High']) * 1.001, 2)
                    stop = round(float(td['Swing_Low_5D']) * 0.995, 2)
                    rk = e - stop
                    if rk > 0:
                        s_q = int(max_risk // rk)
                        s_e, s_sl, s_t = f"₹{e}", f"₹{stop}", f"₹{round(e + 2.5 * rk, 2)}"
                elif (td['Close'] < td['EMA_20']) and (pv['Close'] >= pv['EMA_20']):
                    s_sig, s_e, s_q = "SELL", f"Exit < ₹{round(float(td['Low']) * 0.999, 2)}", "All Held"

                n52 = td['Close'] >= (td['High_52W'] * 0.98)
                sv = td['Volume'] > (1.5 * td['Vol_SMA_20'])
                a50 = td['Close'] > td['SMA_50']
                p_sig, p_e, p_sl, p_t, p_q = "HOLD", "-", "-", "-", "-"
                if n52 and sv and a50:
                    p_sig = "BUY"
                    e = round(float(td['High']) * 1.001, 2)
                    stop = round(float(td['SMA_50']) * 0.99, 2)
                    rk = e - stop
                    if rk > 0:
                        p_q = int(max_risk // rk)
                        p_e, p_sl, p_t = f"₹{e}", f"₹{stop}", f"₹{round(e + 3.0 * rk, 2)}"
                elif (td['Close'] < td['SMA_50']) and (pv['Close'] >= pv['SMA_50']):
                    p_sig, p_e, p_q = "SELL", f"Exit < ₹{round(float(td['Low']) * 0.999, 2)}", "All Held"

                rows.append({
                    "Stock": sym, "Close": f"₹{c_px}",
                    "Swing": s_sig, "S-Entry": s_e, "S-SL": s_sl, "S-Tgt": s_t, "S-Qty": s_q,
                    "Positional": p_sig, "P-Entry": p_e, "P-SL": p_sl, "P-Tgt": p_t, "P-Qty": p_q
                })

    df_out = pd.DataFrame(rows)
    if not df_out.empty:
        flt = st.radio("Filter:", ["All", "Buy & Sell Only"], horizontal=True)
        if mode == "✍️ Custom Script":
            if flt == "Buy & Sell Only":
                df_out = df_out[df_out["Signal"].isin(["BUY", "SELL"])]
            st.dataframe(df_out.style.map(style_sig, subset=["Signal"]), use_container_width=True)
        else:
            if flt == "Buy & Sell Only":
                df_out = df_out[(df_out["Swing"].isin(["BUY", "SELL"])) | (df_out["Positional"].isin(["BUY", "SELL"]))]
            st.dataframe(df_out.style.map(style_sig, subset=["Swing", "Positional"]), use_container_width=True)

# ==========================================
# TAB 2: MULTI-STOCK BACKTESTING (ALL 100)
# ==========================================
with t2:
    st.subheader("🧪 Nifty 100 Portfolio Backtester (Ranked Highest to Lowest Profit)")
    choices = [s.strip().upper() for s in stocks_txt.split(",") if s.strip()]
    bc1, bc2 = st.columns(2)
    bt_str = bc1.selectbox("Strategy to Backtest:", ["✍️ Custom Script", "Swing (20-EMA)", "Positional (52W)"])
    bt_per = bc2.selectbox("Backtest Period:", ["2y", "3y", "5y"], index=1)

    if st.button("▶️ Backtest All 100 Stocks Now", type="primary", use_container_width=True):
        summary_rows = []
        all_trade_logs = {}
        prog = st.progress(0, text="Backtesting all stocks...")

        for idx, sym in enumerate(choices):
            prog.progress((idx + 1) / len(choices), text=f"Testing {sym} ({idx+1}/{len(choices)})...")
            dfb = get_data(sym, bt_per)
            if dfb.empty:
                continue

            trd, active, ep, sp, tp_px, q, ed = [], False, 0.0, 0.0, 0.0, 0, ""
            for i in range(250, len(dfb) - 1):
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
                        if td['Close'] >= td['High_52W'] * 0.98 and td['Volume'] > 1.5 * td['Vol_SMA_20'] and td['Close'] > td['SMA_50']:
                            te = round(float(td['High']) * 1.001, 2)
                            ts = round(float(td['SMA_50']) * 0.99, 2)
                            rk = te - ts
                            if rk > 0 and nx['High'] >= te:
                                ep = max(te, round(float(nx['Open']), 2))
                                sp, tp_px, q, trig = ts, round(ep + 3.0 * rk, 2), int(max_risk // rk), True
                    if trig and q > 0:
                        active, ed = True, nd
                else:
                    xp, rsn = None, ""
                    if nx['Low'] <= sp:
                        xp, rsn = sp, "Stop-Loss"
                    elif nx['High'] >= tp_px:
                        xp, rsn = tp_px, "Target Hit"
                    elif bt_str == "✍️ Custom Script" and eval_rule(td, sell_rule):
                        xp, rsn = round(float(nx['Open']), 2), "Custom Sell"
                    elif bt_str == "Swing (20-EMA)" and td['Close'] < td['EMA_20']:
                        xp, rsn = round(float(nx['Open']), 2), "< 20-EMA"
                    elif bt_str == "Positional (52W)" and td['Close'] < td['SMA_50']:
                        xp, rsn = round(float(nx['Open']), 2), "< 50-SMA"
                    if xp is not None:
                        trd.append({
                            "Entry Date": ed, "Entry (₹)": ep, "Exit Date": nd,
                            "Exit (₹)": xp, "Qty": q, "Reason": rsn,
                            "Net P&L (₹)": round((xp - ep) * q, 2)
                        })
                        active = False

            if trd:
                dft = pd.DataFrame(trd)
                wins = len(dft[dft["Net P&L (₹)"] > 0])
                net_pnl = round(float(dft["Net P&L (₹)"].sum()), 2)
                summary_rows.append({
                    "Stock": sym,
                    "Trades": len(dft),
                    "Wins": wins,
                    "Win Rate (%)": round((wins / len(dft)) * 100, 1),
                    "Net P&L (₹)": net_pnl
                })
                all_trade_logs[sym] = dft

        prog.empty()
        if not summary_rows:
            st.warning("No completed trades found across the watchlist for this strategy/period.")
        else:
            df_rank = pd.DataFrame(summary_rows).sort_values(by="Net P&L (₹)", ascending=False).reset_index(drop=True)
            st.session_state.bt_summary = df_rank
            st.session_state.bt_all_trades = all_trade_logs

    if "bt_summary" in st.session_state and not st.session_state.bt_summary.empty:
        df_rank = st.session_state.bt_summary
        tot_pnl = df_rank["Net P&L (₹)"].sum()
        profitable_cnt = len(df_rank[df_rank["Net P&L (₹)"] > 0])

        m1, m2, m3 = st.columns(3)
        m1.metric("Stocks Traded", len(df_rank))
        m2.metric("Profitable Stocks", f"{profitable_cnt} / {len(df_rank)}")
        m3.metric("Combined Net P&L", f"₹{tot_pnl:,.0f}")

        st.dataframe(df_rank, use_container_width=True, height=450)

        st.divider()
        sel_detail = st.selectbox("🔍 Inspect Individual Trade History for Stock:", df_rank["Stock"].tolist())
        if sel_detail in st.session_state.bt_all_trades:
            st.dataframe(st.session_state.bt_all_trades[sel_detail], use_container_width=True)

# ==========================================
# TAB 3: PAPER TRADING
# ==========================================
with t3:
    inv = sum(x["Entry"] * x["Qty"] for x in st.session_state.p_open)
    real = sum(x["PnL"] for x in st.session_state.p_closed)
    unreal = sum((live_px(x["Stock"]) - x["Entry"]) * x["Qty"] for x in st.session_state.p_open if live_px(x["Stock"]) > 0)
    cash = cap + real - inv
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Virtual Cash", f"₹{cash:,.0f}")
    k2.metric("Invested", f"₹{inv:,.0f}")
    k3.metric("Open P&L", f"₹{unreal:,.0f}")
    k4.metric("Closed P&L", f"₹{real:,.0f}")

    st.divider()
    o1, o2, o3, o4 = st.columns(4)
    ps = o1.selectbox("Stock:", choices, key="pts")
    pst = o2.selectbox("Strategy:", ["Custom", "Swing", "Positional"], key="ptst")
    lp = live_px(ps)
    pe = o3.number_input("Entry (₹):", 1.0, 100000.0, lp if lp > 0 else 100.0, 1.0)
    psl = o4.number_input("SL (₹):", 1.0, 100000.0, round(pe * 0.96, 2), 1.0)
    o5, o6 = st.columns(2)
    ptg = o5.number_input("Target (₹):", 1.0, 100000.0, round(pe * 1.10, 2), 1.0)
    sq = int(max_risk // max(pe - psl, 1.0))
    pq = o6.number_input("Qty:", 1, 100000, max(sq, 1), 1)

    if st.button("✅ Place Virtual Buy", type="primary", use_container_width=True):
        if pe * pq > cash:
            st.error("Insufficient virtual cash.")
        else:
            st.session_state.p_open.append({
                "Stock": ps, "Strategy": pst, "Entry": pe,
                "SL": psl, "Target": ptg, "Qty": pq
            })
            st.rerun()

    if st.session_state.p_open:
        st.divider()
        for idx, t in enumerate(st.session_state.p_open):
            cp = live_px(t["Stock"]) or t["Entry"]
            pnl = round((cp - t["Entry"]) * t["Qty"], 2)
            ca, cb = st.columns([4, 1])
            ca.write(f"**{t['Stock']}** ({t['Strategy']}) | Qty: {t['Qty']} | Entry: ₹{t['Entry']} | Live: ₹{cp} | P&L: **₹{pnl:,.0f}**")
            if cb.button("Close", key=f"cl_{idx}"):
                st.session_state.p_closed.append({
                    "Stock": t["Stock"], "Entry": t["Entry"], "Exit": cp,
                    "Qty": t["Qty"], "PnL": pnl
                })
                st.session_state.p_open.pop(idx)
                st.rerun()

    if st.session_state.p_open:
        st.divider()
        for idx, t in enumerate(st.session_state.p_open):
            cp = live_px(t["Stock"]) or t["Entry"]
            pnl = round((cp - t["Entry"]) * t["Qty"], 2)
            ca, cb = st.columns([4, 1])
            ca.write(f"**{t['Stock']}** ({t['Strategy']}) | Qty: {t['Qty']} | Entry: ₹{t['Entry']} | Live: ₹{cp} | P&L: **₹{pnl:,.0f}**")
            if cb.button("Close", key=f"cl_{idx}"):
                st.session_state.p_closed.append({
                    "Stock": t["Stock"], "Entry": t["Entry"], "Exit": cp,
                    "Qty": t["Qty"], "PnL": pnl
                })
                st.session_state.p_open.pop(idx)
                st.rerun()

    if st.session_state.p_closed:
        st.divider()
        st.dataframe(pd.DataFrame(st.session_state.p_closed), use_container_width=True)
