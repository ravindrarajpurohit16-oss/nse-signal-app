import streamlit as st
import pandas as pd
import yfinance as yf
from datetime import datetime

st.set_page_config(page_title="NSE Signal App", layout="wide")
st.title("📊 NSE Buy / Sell / Hold App")
st.caption("Swing (2–15 Days) & Positional (3–12 Weeks) Signals")

with st.expander("⚙️ Capital & Watchlist Settings (Tap to Edit)", expanded=False):
    total_capital = st.number_input("Total Capital (₹)", min_value=500000, value=600000, step=50000)
    risk_pct = st.slider("Max Risk per Trade (%)", min_value=0.5, max_value=3.0, value=1.5, step=0.25)
    max_risk_rs = total_capital * (risk_pct / 100.0)
    st.info(f"Max Risk per Trade: ₹{max_risk_rs:,.0f}")
    default_stocks = "RELIANCE, TCS, HDFCBANK, ICICIBANK, INFY, SUNPHARMA, HAL, SBIN, M&M, LT, TATAMOTORS, BAJFINANCE, BHARTIARTL, NTPC, BEL"
    user_stocks = st.text_area("NSE Stocks (comma-separated):", value=default_stocks, height=100)

if st.button("🔄 Refresh Live Signals", type="primary", use_container_width=True):
    st.cache_data.clear()

@st.cache_data(ttl=900)
def analyze_watchlist(tickers: list, max_risk: float) -> pd.DataFrame:
    results = []
    for sym in tickers:
        clean_sym = sym.strip().upper()
        if not clean_sym:
            continue
        df = yf.download(f"{clean_sym}.NS", period="1y", interval="1d", progress=False)
        if df.empty or len(df) < 200:
            continue
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        df['EMA_20'] = df['Close'].ewm(span=20, adjust=False).mean()
        df['EMA_50'] = df['Close'].ewm(span=50, adjust=False).mean()
        df['SMA_50'] = df['Close'].rolling(window=50).mean()
        df['SMA_200'] = df['Close'].rolling(window=200).mean()
        df['Vol_SMA_20'] = df['Volume'].rolling(window=20).mean()
        df['High_52W'] = df['High'].rolling(window=250).max()
        df['Swing_Low_5D'] = df['Low'].rolling(window=5).min()

        today = df.iloc[-1]
        prev = df.iloc[-2]
        close_px = round(float(today['Close']), 2)

        # Swing Strategy (2-15 Days)
        uptrend = (today['Close'] > today['EMA_50']) and (today['EMA_50'] > today['SMA_200'])
        pullback = (prev['Low'] <= prev['EMA_20'] * 1.01) and (today['Close'] > today['EMA_20']) and (today['Close'] > today['Open'])
        vol_surge = today['Volume'] > (1.2 * today['Vol_SMA_20'])

        swing_sig, s_entry, s_sl, s_tgt, s_qty = "HOLD", "-", "-", "-", "-"
        if uptrend and pullback and vol_surge:
            swing_sig = "BUY"
            entry = round(float(today['High']) * 1.001, 2)
            sl = round(float(today['Swing_Low_5D']) * 0.995, 2)
            risk = entry - sl
            if risk > 0:
                s_qty = int(max_risk // risk)
                s_entry, s_sl, s_tgt = f"₹{entry}", f"₹{sl}", f"₹{round(entry + 2.5 * risk, 2)}"
        elif (today['Close'] < today['EMA_20']) and (prev['Close'] >= prev['EMA_20']):
            swing_sig = "SELL"

        # Positional Strategy (3-12 Weeks)
        near_52w = today['Close'] >= (today['High_52W'] * 0.98)
        strong_vol = today['Volume'] > (1.5 * today['Vol_SMA_20'])
        above_50sma = today['Close'] > today['SMA_50']

        pos_sig, p_entry, p_sl, p_tgt, p_qty = "HOLD", "-", "-", "-", "-"
        if near_52w and strong_vol and above_50sma:
            pos_sig = "BUY"
            entry = round(float(today['High']) * 1.001, 2)
            sl = round(float(today['SMA_50']) * 0.99, 2)
            risk = entry - sl
            if risk > 0:
                p_qty = int(max_risk // risk)
                p_entry, p_sl, p_tgt = f"₹{entry}", f"₹{sl}", f"₹{round(entry + 3.0 * risk, 2)}"
        elif (today['Close'] < today['SMA_50']) and (prev['Close'] >= prev['SMA_50']):
            pos_sig = "SELL"

        results.append({
            "Stock": clean_sym,
            "Close": f"₹{close_px}",
            "Swing (2-15d)": swing_sig,
            "S-Entry": s_entry,
            "S-SL": s_sl,
            "S-Target": s_tgt,
            "S-Qty": s_qty,
            "Positional (3-12w)": pos_sig,
            "P-Entry": p_entry,
            "P-SL": p_sl,
            "P-Target": p_tgt,
            "P-Qty": p_qty
        })
    return pd.DataFrame(results)

def highlight_signals(val):
    if val == "BUY":
        return "background-color: #d4edda; color: #155724; font-weight: bold;"
    elif val == "SELL":
        return "background-color: #f8d7da; color: #721c24; font-weight: bold;"
    elif val == "HOLD":
        return "background-color: #fff3cd; color: #856404;"
    return ""

with st.spinner("Fetching NSE prices..."):
    df_out = analyze_watchlist(user_stocks.split(","), max_risk_rs)

if not df_out.empty:
    c1, c2 = st.columns(2)
    c1.metric("Swing BUYs / SELLs", f"{len(df_out[df_out['Swing (2-15d)']=='BUY'])} / {len(df_out[df_out['Swing (2-15d)']=='SELL'])}")
    c2.metric("Positional BUYs / SELLs", f"{len(df_out[df_out['Positional (3-12w)']=='BUY'])} / {len(df_out[df_out['Positional (3-12w)']=='SELL'])}")

    view_mode = st.radio("Show:", ["All (Buy / Sell / Hold)", "Buy & Sell Only"], horizontal=True)
    if view_mode == "Buy & Sell Only":
        df_out = df_out[(df_out["Swing (2-15d)"].isin(["BUY", "SELL"])) | (df_out["Positional (3-12w)"].isin(["BUY", "SELL"]))]

    st.dataframe(df_out.style.map(highlight_signals, subset=["Swing (2-15d)", "Positional (3-12w)"]), use_container_width=True)
    st.caption(f"Updated: {datetime.now().strftime('%d %b %Y, %I:%M %p')}")
