import streamlit as st
import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime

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
        "Custom (Type Below)",
        "Supertrend + ADX Filter",
        "MACD Crossover + RSI",
        "Bollinger Breakout",
        "Ichimoku Cloud Breakout"
    ])
    if preset == "Supertrend + ADX Filter":
        b_def = "ST_DIR == 1 and Prev_ST_DIR == -1 and ADX_14 > 20"
        s_def = "ST_DIR == -1"
    elif preset == "MACD Crossover + RSI":
        b_def = "MACD > MACD_SIGNAL and Prev_MACD <= Prev_MACD_SIGNAL"
        s_def = "MACD < MACD_SIGNAL"
    elif preset == "Bollinger Breakout":
        b_def = "Close > BB_UPPER and Volume > 1.5 * Vol_SMA_20"
        s_def = "Close < BB_MID"
    elif preset == "Ichimoku Cloud Breakout":
        b_def = "Close > SENKOU_A and Close > SENKOU_B and RSI_14 > 55"
        s_def = "Close < KIJUN_26"
    else:
        b_def = "ST_DIR == 1 and RSI_14 > 52 and Close > EMA_50"
        s_def = "ST_DIR == -1 or Close < EMA_20"

    c1, c2 = st.columns(2)
    buy_rule = c1.text_input("🟢 Custom BUY Script:", value=b_def)
    sell_rule = c2.text_input("🔴 Custom SELL Script:", value=s_def)
    r1, r2 = st.columns(2)
    sl_pct = r1.number_input("Custom SL (%):", 1.0, 15.0, 4.0, 0.5)
    rr_val = r2.number_input("Target R:R (1:X):", 1.0, 5.0, 2.5, 0.5)

if "p_open" not in st.session_state:
    st.session_state.p_open = []
if "p_closed" not in st.session_state:
    st.session_state.p_closed = []

t1, t2, t3 = st.tabs(["📡 Live Signals", "🧪 Backtesting", "📝 Paper Trading"])

@st.cache_data(ttl=900)
def get_data(sym: str, period: str = "1y") -> pd.DataFrame:
    df = yf.download(f"{sym}.NS", period=period, interval="1d", progress=False)
    if df.empty or len(df) < 205:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    h, l, c, v = df['High'], df['Low'], df['Close'], df['Volume']
    for p in [9, 13, 20, 50, 100, 200]:
        df[f'EMA_{p}'] = c.ewm(span=p, adjust=False).mean()
    for p in [10, 20, 50, 100, 200]:
        df[f'SMA_{p}'] = c.rolling(p).mean()

    df['Vol_SMA_20'] = v.rolling(20).mean()
    df['High_52W'] = h.rolling(250).max()
    df['Low_52W'] = l.rolling(250).min()
    df['Swing_Low_5D'] = l.rolling(5).min()
    tp = (h + l + c) / 3.0
    df['VWAP_20'] = (tp * v).rolling(20).sum() / v.rolling(20).sum()

    for p in [14, 7]:
        d = c.diff()
        g = d.clip(lower=0).ewm(alpha=1/p, adjust=False).mean()
        ls = (-d.clip(upper=0)).ewm(alpha=1/p, adjust=False).mean()
        df[f'RSI_{p}'] = 100 - (100 / (1 + (g / ls.replace(0, np.nan))))

    df['MACD'] = c.ewm(span=12).mean() - c.ewm(span=26).mean()
    df['MACD_SIGNAL'] = df['MACD'].ewm(span=9).mean()
    df['MACD_HIST'] = df['MACD'] - df['MACD_SIGNAL']

    tr = pd.concat([h - l, (h - c.shift(1)).abs(), (l - c.shift(1)).abs()], axis=1).max(axis=1)
    df['ATR_14'] = tr.ewm(alpha=1/14, adjust=False).mean()
    atr10 = tr.ewm(alpha=1/10, adjust=False).mean()

    std20 = c.rolling(20).std()
    df['BB_MID'] = df['SMA_20']
    df['BB_UPPER'] = df['BB_MID'] + (2 * std20)
    df['BB_LOWER'] = df['BB_MID'] - (2 * std20)
    df['KC_UPPER'] = df['EMA_20'] + (1.5 * df['ATR_14'])
    df['KC_LOWER'] = df['EMA_20'] - (1.5 * df['ATR_14'])

    l14, h14 = l.rolling(14).min(), h.rolling(14).max()
    df['STOCH_K'] = 100 * ((c - l14) / (h14 - l14).replace(0, np.nan))
    df['STOCH_D'] = df['STOCH_K'].rolling(3).mean()
    df['WILLR_14'] = -100 * ((h14 - c) / (h14 - l14).replace(0, np.nan))
    df['CCI_20'] = (tp - tp.rolling(20).mean()) / (0.015 * tp.rolling(20).std())
    df['ROC_10'] = c.pct_change(10) * 100
    df['MFI_14'] = df['RSI_14']

    up, dn = h.diff(), -l.diff()
    pdm = up.where((up > dn) & (up > 0), 0.0)
    mdm = dn.where((dn > up) & (dn > 0), 0.0)
    df['PLUS_DI'] = 100 * (pdm.ewm(alpha=1/14).mean() / df['ATR_14'])
    df['MINUS_DI'] = 100 * (mdm.ewm(alpha=1/14).mean() / df['ATR_14'])
    dx = 100 * ((df['PLUS_DI'] - df['MINUS_DI']).abs() / (df['PLUS_DI'] + df['MINUS_DI']))
    df['ADX_14'] = dx.ewm(alpha=1/14).mean()

    hl2 = (h + l) / 2.0
    ub, lb = (hl2 + 3 * atr10).copy(), (hl2 - 3 * atr10).copy()
    st_dir = np.ones(len(df))
    st_val = np.zeros(len(df))
    for i in range(1, len(df)):
        if c.iloc[i] > ub.iloc[i - 1]:
            st_dir[i] = 1
        elif c.iloc[i] < lb.iloc[i - 1]:
            st_dir[i] = -1
        else:
            st_dir[i] = st_dir[i - 1]
            if st_dir[i] == 1 and lb.iloc[i] < lb.iloc[i - 1]:
                lb.iloc[i] = lb.iloc[i - 1]
            if st_dir[i] == -1 and ub.iloc[i] > ub.iloc[i - 1]:
                ub.iloc[i] = ub.iloc[i - 1]
        st_val[i] = lb.iloc[i] if st_dir[i] == 1 else ub.iloc[i]
    df['SUPERTREND'] = st_val
    df['ST_DIR'] = st_dir

    df['TENKAN_9'] = (h.rolling(9).max() + l.rolling(9).min()) / 2.0
    df['KIJUN_26'] = (h.rolling(26).max() + l.rolling(26).min()) / 2.0
    df['SENKOU_A'] = ((df['TENKAN_9'] + df['KIJUN_26']) / 2.0).shift(26)
    df['SENKOU_B'] = ((h.rolling(52).max() + l.rolling(52).min()) / 2.0).shift(26)

    df['Prev_Close'] = c.shift(1)
    df['Prev_EMA_9'] = df['EMA_9'].shift(1)
    df['Prev_EMA_20'] = df['EMA_20'].shift(1)
    df['Prev_RSI_14'] = df['RSI_14'].shift(1)
    df['Prev_MACD'] = df['MACD'].shift(1)
    df['Prev_MACD_SIGNAL'] = df['MACD_SIGNAL'].shift(1)
    df['Prev_ST_DIR'] = df['ST_DIR'].shift(1)
    return df

@st.cache_data(ttl=300)
def live_px(sym: str) -> float:
    df = yf.download(f"{sym}.NS", period="5d", interval="1d", progress=False)
    if df.empty:
        return 0.0
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    return round(float(df['Close'].iloc[-1]), 2)

def eval_rule(row: pd.Series, rule: str) -> bool:
    if not rule.strip():
        return False
    env = {k: float(row[k]) for k in row.index if pd.notna(row[k])}
    try:
        return bool(eval(rule, {"__builtins__": {}}, env))
    except Exception:
        return False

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
                    s_sig = "SELL"
                    s_e = f"Exit < ₹{round(float(td['Low']) * 0.999, 2)}"
                    s_q = "All Held"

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
                    p_sig = "SELL"
                    p_e = f"Exit < ₹{round(float(td['Low']) * 0.999, 2)}"
                    p_q = "All Held"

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
# TAB 2: BACKTESTING
# ==========================================
with t2:
    choices = [s.strip().upper() for s in stocks_txt.split(",") if s.strip()]
    c1, c2, c3 = st.columns(3)
    bt_stk = c1.selectbox("Stock:", choices, key="bt_s")
    bt_str = c2.selectbox("Strategy:", ["✍️ Custom Script", "Swing (20-EMA)", "Positional (52W)"])
    bt_per = c3.selectbox("Period:", ["2y", "3y", "5y"], index=1)

    if st.button("▶️ Run Backtest", type="primary", use_container_width=True):
        dfb = get_data(bt_stk, bt_per)
        if dfb.empty:
            st.error("Insufficient data.")
        else:
            trd, active = [], False
            ep, sp, tp_px, q, ed = 0.0, 0.0, 0.0, 0, ""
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
                            ep, sp = max(te, round(float(nx['Open']), 2)), ts
                            tp_px, q = round(ep + rr_val * rk, 2), int(max_risk // rk)
                            trig = q > 0
                    elif bt_str == "Swing (20-EMA)":
                        up = (td['Close'] > td['EMA_50']) and (td['EMA_50'] > td['SMA_200'])
                        pb = (pv['Low'] <= pv['EMA_20'] * 1.01) and (td['Close'] > td['EMA_20']) and (td['Close'] > td['Open'])
                        if up and pb and td['Volume'] > 1.2 * td['Vol_SMA_20']:
                            te = round(float(td['High']) * 1.001, 2)
                            ts = round(float(td['Swing_Low_5D']) * 0.995, 2)
                            rk = te - ts
                            if rk > 0 and nx['High'] >= te:
                                ep, sp = max(te, round(float(nx['Open']), 2)), ts
                                tp_px, q = round(ep + 2.5 * rk, 2), int(max_risk // rk)
                                trig = q > 0
                    elif bt_str == "Positional (52W)":
                        if td['Close'] >= td['High_52W'] * 0.98 and td['Volume'] > 1.5 * td['Vol_SMA_20'] and td['Close'] > td['SMA_50']:
                            te = round(float(td['High']) * 1.001, 2)
                            ts = round(float(td['SMA_50']) * 0.99, 2)
                            rk = te - ts
                            if rk > 0 and nx['High'] >= te:
                                ep, sp = max(te, round(float(nx['Open']), 2)), ts
                                tp_px, q = round(ep + 3.0 * rk, 2), int(max_risk // rk)
                                trig = q > 0
                    if trig:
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
                            "Entry Date": ed, "Entry": ep, "Exit Date": nd,
                            "Exit": xp, "Qty": q, "Reason": rsn,
                            "Net P&L": round((xp - ep) * q, 2)
                        })
                        active = False

            if not trd:
                st.warning("No trades triggered in this period.")
            else:
                dft = pd.DataFrame(trd)
                wr = round((len(dft[dft["Net P&L"] > 0]) / len(dft)) * 100, 1)
                net = round(dft["Net P&L"].sum(), 2)
                m1, m2, m3 = st.columns(3)
                m1.metric("Trades", len(dft))
                m2.metric("Win Rate", f"{wr}%")
                m3.metric("Net P&L", f"₹{net:,.0f}")
                st.dataframe(dft, use_container_width=True)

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
                st.session_state.p_closed.append({"Stock": t["Stock"], "Entry": t["Entry"], "Exit": cp, "Qty": t["Qty"], "PnL": pnl})
                st.session_state.p_open.pop(idx)
                st.rerun()

    if st.session_state.p_closed:
        st.divider()
        st.dataframe(pd.DataFrame(st.session_state.p_closed), use_container_width=True)
