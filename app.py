import streamlit as st
import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime

st.set_page_config(page_title="NSE Pro Strategy, Backtest & Paper Trading App", layout="wide")
st.title("📊 NSE Pro Strategy, Backtest & Paper Trading App")
st.caption("30+ Indicators | Custom Strategy Script | Backtesting | Paper Trading | Nifty 100")

NIFTY_100_DEFAULT = (
    "HDFCBANK, ICICIBANK, RELIANCE, BHARTIARTL, LT, SBIN, INFY, AXISBANK, KOTAKBANK, M&M, "
    "BAJFINANCE, ITC, ETERNAL, TCS, SUNPHARMA, TITAN, HINDUNILVR, MARUTI, BSE, NTPC, "
    "ULTRACEMCO, HCLTECH, HINDALCO, SHRIRAMFIN, BEL, ADANIPORTS, TATASTEEL, POWERGRID, BAJAJ-AUTO, JSWSTEEL, "
    "ASIANPAINT, BAJAJFINSV, GRASIM, INDIGO, NESTLEIND, EICHERMOT, TECHM, COALINDIA, TRENT, ONGC, "
    "APOLLOHOSP, ADANIENT, SBILIFE, JIOFIN, CIPLA, MAXHEALTH, DRREDDY, TATACONSUM, TMPV, HDFCLIFE, "
    "HAL, ADANIPOWER, DIVISLAB, DMART, HINDZINC, TVSMOTOR, DLF, WIPRO, MOTHERSON, ADANIGREEN, "
    "CHOLAFIN, SIEMENS, ADANIENSOL, ABB, TATACAP, TORNTPHARM, IOC, VEDL, CGPOWER, BPCL, "
    "PIDILITIND, MUTHOOTFIN, JINDALSTEL, VBL, HDFCAMC, ZYDUSLIFE, BRITANNIA, BOSCHLTD, HYUNDAI, UNITDSPR, "
    "CANBK, BANKBARODA, PNB, PFC, RECLTD, GAIL, IRFC, MAZDOCK, GODREJCP, LTIM, "
    "SOLARINDS, POLYCAB, LICI, DABUR, HAVELLS, MARICO, BAJAJHLDNG, ICICIPRULI, ICICIGI, SBICARD"
)

with st.expander("⚙️ Capital & Watchlist Settings (Tap to Edit)", expanded=False):
    total_capital = st.number_input("Total Capital (₹)", min_value=500000, value=600000, step=50000)
    risk_pct = st.slider("Max Risk per Trade (%)", min_value=0.5, max_value=3.0, value=1.5, step=0.25)
    max_risk_rs = total_capital * (risk_pct / 100.0)
    st.info(f"Max Risk per Trade: ₹{max_risk_rs:,.0f}")
    user_stocks = st.text_area("NSE Stocks (comma-separated):", value=NIFTY_100_DEFAULT, height=120)

with st.expander("✍️ Custom Strategy Script Editor (30+ Indicators)", expanded=True):
    st.markdown(
        "**Price/Vol:** `Open`, `High`, `Low`, `Close`, `Volume`, `Vol_SMA_20`, `High_52W`, `Low_52W`, `VWAP_20`  \n"
        "**MAs:** `EMA_9`, `EMA_13`, `EMA_20`, `EMA_50`, `EMA_100`, `EMA_200`, `SMA_10`, `SMA_20`, `SMA_50`, `SMA_100`, `SMA_200`  \n"
        "**Oscillators:** `RSI_14`, `RSI_7`, `STOCH_K`, `STOCH_D`, `CCI_20`, `WILLR_14`, `ROC_10`, `MFI_14`  \n"
        "**Trend/Volatility:** `MACD`, `MACD_SIGNAL`, `MACD_HIST`, `ADX_14`, `PLUS_DI`, `MINUS_DI`, `SUPERTREND`, `ST_DIR` (`1`=Up, `-1`=Down), `ATR_14`, `BB_UPPER`, `BB_MID`, `BB_LOWER`, `KC_UPPER`, `KC_LOWER`  \n"
        "**Ichimoku & Prev:** `TENKAN_9`, `KIJUN_26`, `SENKOU_A`, `SENKOU_B`, `Prev_Close`, `Prev_EMA_9`, `Prev_EMA_20`, `Prev_RSI_14`, `Prev_MACD`, `Prev_MACD_SIGNAL`, `Prev_ST_DIR`"
    )

    preset = st.selectbox(
        "Quick-Fill Strategy Template:",
        [
            "Custom (Type Your Own Below)",
            "Supertrend (10,3) + ADX Trend Filter",
            "MACD Bullish Crossover + RSI Filter",
            "Bollinger Band Squeeze Breakout",
            "Ichimoku Cloud Breakout",
            "RSI + Stochastic Oversold Reversal"
        ]
    )

    if preset == "Supertrend (10,3) + ADX Trend Filter":
        default_buy = "ST_DIR == 1 and Prev_ST_DIR == -1 and ADX_14 > 20 and Close > EMA_200"
        default_sell = "ST_DIR == -1"
    elif preset == "MACD Bullish Crossover + RSI Filter":
        default_buy = "MACD > MACD_SIGNAL and Prev_MACD <= Prev_MACD_SIGNAL and RSI_14 > 50 and Close > EMA_50"
        default_sell = "MACD < MACD_SIGNAL and Prev_MACD >= Prev_MACD_SIGNAL"
    elif preset == "Bollinger Band Squeeze Breakout":
        default_buy = "Close > BB_UPPER and Volume > 1.5 * Vol_SMA_20 and ADX_14 > 20"
        default_sell = "Close < BB_MID"
    elif preset == "Ichimoku Cloud Breakout":
        default_buy = "Close > SENKOU_A and Close > SENKOU_B and TENKAN_9 > KIJUN_26 and RSI_14 > 55"
        default_sell = "Close < KIJUN_26"
    elif preset == "RSI + Stochastic Oversold Reversal":
        default_buy = "Close > SMA_200 and RSI_14 < 40 and STOCH_K < 25 and STOCH_K > STOCH_D"
        default_sell = "RSI_14 > 70 or STOCH_K > 80"
    else:
        default_buy = "ST_DIR == 1 and MACD > MACD_SIGNAL and RSI_14 > 52 and ADX_14 > 20"
        default_sell = "ST_DIR == -1 or Close < EMA_20"

    c_buy, c_sell = st.columns(2)
    custom_buy_rule = c_buy.text_input("🟢 Custom BUY Script:", value=default_buy)
    custom_sell_rule = c_sell.text_input("🔴 Custom SELL Script:", value=default_sell)

    r_col1, r_col2 = st.columns(2)
    custom_sl_pct = r_col1.number_input("Custom Stop-Loss (% below Entry):", min_value=1.0, max_value=15.0, value=4.0, step=0.5)
    custom_rr = r_col2.number_input("Custom Target Risk-Reward (1 : X):", min_value=1.0, max_value=5.0, value=2.5, step=0.5)

if "paper_trades" not in st.session_state:
    st.session_state.paper_trades = []
if "closed_paper_trades" not in st.session_state:
    st.session_state.closed_paper_trades = []

tab1, tab2, tab3 = st.tabs(["📡 Live Buy/Sell Signals", "🧪 Backtesting", "📝 Paper Trading"])

# ==========================================
# FULL 30+ INDICATOR CALCULATION ENGINE
# ==========================================
@st.cache_data(ttl=900)
def fetch_indicators(symbol: str, period: str = "1y") -> pd.DataFrame:
    df = yf.download(f"{symbol}.NS", period=period, interval="1d", progress=False)
    if df.empty or len(df) < 205:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    high, low, close, vol = df['High'], df['Low'], df['Close'], df['Volume']

    # 1. Moving Averages (EMA & SMA)
    for p in [9, 13, 20, 50, 100, 200]:
        df[f'EMA_{p}'] = close.ewm(span=p, adjust=False).mean()
    for p in [10, 20, 50, 100, 200]:
        df[f'SMA_{p}'] = close.rolling(window=p).mean()

    # 2. Volume, 52W High/Low, Rolling VWAP
    df['Vol_SMA_20'] = vol.rolling(window=20).mean()
    df['High_52W'] = high.rolling(window=250).max()
    df['Low_52W'] = low.rolling(window=250).min()
    df['Swing_Low_5D'] = low.rolling(window=5).min()
    df['Swing_High_5D'] = high.rolling(window=5).max()
    tp = (high + low + close) / 3.0
    df['VWAP_20'] = (tp * vol).rolling(window=20).sum() / vol.rolling(window=20).sum()

    # 3. RSI (14 & 7)
    for p in [14, 7]:
        delta = close.diff()
        gain = delta.clip(lower=0).ewm(alpha=1/p, adjust=False).mean()
        loss = (-delta.clip(upper=0)).ewm(alpha=1/p, adjust=False).mean()
        df[f'RSI_{p}'] = 100 - (100 / (1 + (gain / loss.replace(0, np.nan))))

    # 4. MACD (12, 26, 9)
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    df['MACD'] = ema12 - ema26
    df['MACD_SIGNAL'] = df['MACD'].ewm(span=9, adjust=False).mean()
    df['MACD_HIST'] = df['MACD'] - df['MACD_SIGNAL']

    # 5. ATR (14 & 10)
    tr = pd.concat([high - low, (high - close.shift(1)).abs(), (low - close.shift(1)).abs()], axis=1).max(axis=1)
    df['ATR_14'] = tr.ewm(alpha=1/14, adjust=False).mean()
    atr10 = tr.ewm(alpha=1/10, adjust=False).mean()

    # 6. Bollinger Bands (20, 2) & Keltner Channels
    df['BB_MID'] = df['SMA_20']
    std20 = close.rolling(window=20).std()
    df['BB_UPPER'] = df['BB_MID'] + (2 * std20)
    df['BB_LOWER'] = df['BB_MID'] - (2 * std20)
    df['BB_WIDTH'] = (df['BB_UPPER'] - df['BB_LOWER']) / df['BB_MID']
    df['KC_UPPER'] = df['EMA_20'] + (1.5 * df['ATR_14'])
    df['KC_LOWER'] = df['EMA_20'] - (1.5 * df['ATR_14'])

    # 7. Stochastic Oscillator (14, 3) & Williams %R
    low14 = low.rolling(window=14).min()
    high14 = high.rolling(window=14).max()
    df['STOCH_K'] = 100 * ((close - low14) / (high14 - low14).replace(0, np.nan))
    df['STOCH_D'] = df['STOCH_K'].rolling(window=3).mean()
    df['WILLR_14'] = -100 * ((high14 - close) / (high14 - low14).replace(0, np.nan))

    # 8. CCI (20), ROC (10), MFI (14)
    df['CCI_20'] = (tp - tp.rolling(window=20).mean()) / (0.015 * tp.rolling(window=20).apply(lambda x: np.mean(np.abs(x - np.mean(x))), raw=True))
    df['ROC_10'] = close.pct_change(periods=10) * 100
    raw_mf = tp * vol
    pos_mf = raw_mf.where(tp > tp.shift(1), 0.0).rolling(window=14).sum()
    neg_mf = raw_mf.where(tp < tp.shift(1), 0.0).rolling(window=14).sum()
    df['MFI_14'] = 100 - (100 / (1 + (pos_mf / neg_mf.replace(0, np.nan))))

    # 9. ADX (14), +DI, -DI
    up_move = high.diff()
    down_move = -low.diff()
    plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
    minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)
    df['PLUS_DI'] = 100 * (plus_dm.ewm(alpha=1/14, adjust=False).mean() / df['ATR_14'].replace(0, np.nan))
    df['MINUS_DI'] = 100 * (minus_dm.ewm(alpha=1/14, adjust=False).mean() / df['ATR_14'].replace(0, np.nan))
    dx = 100 * ((df['PLUS_DI'] - df['MINUS_DI']).abs() / (df['PLUS_DI'] + df['MINUS_DI']).replace(0, np.nan))
    df['ADX_14'] = dx.ewm(alpha=1/14, adjust=False).mean()

    # 10. Supertrend (10, 3)
    hl2 = (high + low) / 2.0
    upper_band = hl2 + (3.0 * atr10)
    lower_band = hl2 - (3.0 * atr10)
    st_dir = np.ones(len(df))
    st_val = np.zeros(len(df))
    for i in range(1, len(df)):
        if close.iloc[i] > upper_band.iloc[i - 1]:
            st_dir[i] = 1
        elif close.iloc[i] < lower_band.iloc[i - 1]:
            st_dir[i] = -1
        else:
            st_dir[i] = st_dir[i - 1]
            if st_dir[i] == 1 and lower_band.iloc[i] < lower_band.iloc[i - 1]:
                lower_band.iloc[i] = lower_band.iloc[i - 1]
            if st_dir[i] == -1 and upper_band.iloc[i] > upper_band.iloc[i - 1]:
                upper_band.iloc[i] = upper_band.iloc[i - 1]
        st_val[i] = lower_band.iloc[i] if st_dir[i] == 1 else upper_band.iloc[i]
    df['SUPERTREND'] = st_val
    df['ST_DIR'] = st_dir

    # 11. Ichimoku Cloud
    df['TENKAN_9'] = (high.rolling(9).max() + low.rolling(9).min()) / 2.0
    df['KIJUN_26'] = (high.rolling(26).max() + low.rolling(26).min()) / 2.0
    df['SENKOU_A'] = ((df['TENKAN_9'] + df['KIJUN_26']) / 2.0).shift(26)
    df['SENKOU_B'] = ((high.rolling(52).max() + low.rolling(52).min()) / 2.0).shift(26)

    # 12. Previous Day Values for Crossovers
    df['Prev_Close'] = close.shift(1)
    df['Prev_EMA_9'] = df['EMA_9'].shift(1)
    df['Prev_EMA_20'] = df['EMA_20'].shift(1)
    df['Prev_RSI_14'] = df['RSI_14'].shift(1)
    df['Prev_MACD'] = df['MACD'].shift(1)
    df['Prev_MACD_SIGNAL'] = df['MACD_SIGNAL'].shift(1)
    df['Prev_ST_DIR'] = df['ST_DIR'].shift(1)

    return df

@st.cache_data(ttl=300)
def get_live_price(symbol: str) -> float:
    df = yf.download(f"{symbol}.NS", period="5d", interval="1d", progress=False)
    if df.empty:
        return 0.0
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    return round(float(df['Close'].iloc[-1]), 2)

def evaluate_custom_rule(row: pd.Series, rule_str: str) -> bool:
    if not rule_str.strip():
        return False
    safe_vars = {col: float(row[col]) for col in row.index if pd.notna(row[col])}
    try:
        return bool(eval(rule_str, {"__builtins__": {}}, safe_vars))
    except Exception:
        return False

# ==========================================
# TAB 1: LIVE BUY / SELL SIGNALS
# ==========================================
with tab1:
    mode_choice = st.radio(
        "Active Strategy Mode:",
        ["Built-in Swing & Positional", "✍️ My Custom Strategy Script"],
        horizontal=True
    )

    if st.button("🔄 Refresh Live Signals", type="primary", use_container_width=True):
        st.cache_data.clear()

    def scan_stocks(tickers: list, max_risk: float) -> pd.DataFrame:
        results = []
        for sym in tickers:
            clean_sym = sym.strip().upper()
            if not clean_sym:
                continue
            df = fetch_indicators(clean_sym, period="1y")
            if df.empty:
                continue

            today = df.iloc[-1]
            prev = df.iloc[-2]
            close_px = round(float(today['Close']), 2)

            if mode_choice == "✍️ My Custom Strategy Script":
                is_buy = evaluate_custom_rule(today, custom_buy_rule)
                is_sell = evaluate_custom_rule(today, custom_sell_rule)

                sig, entry_txt, sl_txt, tgt_txt, qty_txt = "HOLD", "-", "-", "-", "-"
                if is_buy:
                    sig = "BUY"
                    entry = round(float(today['High']) * 1.001, 2)
                    sl = round(entry * (1 - custom_sl_pct / 100.0), 2)
                    risk = entry - sl
                    if risk > 0:
                        qty_txt = int(max_risk // risk)
                        entry_txt = f"₹{entry}"
                        sl_txt = f"₹{sl}"
                        tgt_txt = f"₹{round(entry + custom_rr * risk, 2)}"
                elif is_sell:
                    sig = "SELL"
                    entry_txt = f"Exit < ₹{round(float(today['Low']) * 0.999, 2)}"
                    qty_txt = "All Held"

                results.append({
                    "Stock": clean_sym,
                    "Close": f"₹{close_px}",
                    "RSI": round(float(today['RSI_14']), 1) if pd.notna(today['RSI_14']) else "-",
                    "ADX": round(float(today['ADX_14']), 1) if pd.notna(today['ADX_14']) else "-",
                    "Supertrend": "UP" if today['ST_DIR'] == 1 else "DOWN",
                    "Custom Signal": sig,
                    "Entry / Exit": entry_txt,
                    "Stop-Loss": sl_txt,
                    "Target": tgt_txt,
                    "Qty": qty_txt
                })
            else:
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
                    s_entry = f"Exit < ₹{round(float(today['Low']) * 0.999, 2)}"
                    s_qty = "All Held"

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
                    p_entry = f"Exit < ₹{round(float(today['Low']) * 0.999, 2)}"
                    p_qty = "All Held"

                results.append({
                    "Stock": clean_sym, "Close": f"₹{close_px}",
                    "Swing (2-15d)": swing_sig, "S-Entry/Exit": s_entry, "S-SL": s_sl, "S-Target": s_tgt, "S-Qty": s_qty,
                    "Positional (3-12w)": pos_sig, "P-Entry/Exit": p_entry, "P-SL": p_sl, "P-Target": p_tgt, "P-Qty": p_qty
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

    with st.spinner("Calculating 30+ indicators across Nifty 100..."):
        df_out = scan_stocks(user_stocks.split(","), max_risk_rs)

    if not df_out.empty:
        view_mode = st.radio("Filter:", ["All (Buy / Sell / Hold)", "Buy & Sell Only"], horizontal=True)
        if mode_choice == "✍️ My Custom Strategy Script":
            actionable = df_out[df_out["Custom Signal"].isin(["BUY", "SELL"])]
            disp = actionable if view_mode == "Buy & Sell Only" else df_out
            st.dataframe(disp.style.map(highlight_signals, subset=["Custom Signal"]), use_container_width=True)
        else:
            actionable = df_out[(df_out["Swing (2-15d)"].isin(["BUY", "SELL"])) | (df_out["Positional (3-12w)"].isin(["BUY", "SELL"]))]
            disp = actionable if view_mode == "Buy & Sell Only" else df_out
            st.dataframe(disp.style.map(highlight_signals, subset=["Swing (2-15d)", "Positional (3-12w)"]), use_container_width=True)
        st.caption(f"Updated: {datetime.now().strftime('%d %b %Y, %I:%M %p')}")

# ==========================================
# TAB 2: BACKTESTING
# ==========================================
with tab2:
    st.subheader("🧪 Historical Strategy Backtester")
    col_a, col_b, col_c = st.columns(3)
    stock_choices = [s.strip().upper() for s in user_stocks.split(",") if s.strip()]
    bt_stock = col_a.selectbox("Select NSE Stock:", stock_choices, index=0, key="bt_stk")
    bt_strategy = col_b.selectbox(
        "Select Strategy:",
        ["✍️ My Custom Strategy Script", "Swing (20-EMA Pullback)", "Positional (52W High Breakout)"]
    )
    bt_period = col_c.selectbox("Backtest Period:", ["2y", "3y", "5y"], index=1)

    if st.button("▶️ Run Backtest", type="primary", use_container_width=True):
        df_bt = fetch_indicators(bt_stock, period=bt_period)
        if df_bt.empty:
            st.error("Not enough historical data for this stock.")
        else:
            trades = []
            in_trade = False
            entry_price, sl_price, target_price, qty = 0.0, 0.0, 0.0, 0
            entry_date = None

            for i in range(250, len(df_bt) - 1):
                today = df_bt.iloc[i]
                prev = df_bt.iloc[i - 1]
                next_day = df_bt.iloc[i + 1]
                next_date = df_bt.index[i + 1].strftime("%Y-%m-%d")

                if not in_trade:
                    signal_triggered = False
                    if bt_strategy == "✍️ My Custom Strategy Script":
                        if evaluate_custom_rule(today, custom_buy_rule):
                            trig_entry = round(float(today['High']) * 1.001, 2)
                            trig_sl = round(trig_entry * (1 - custom_sl_pct / 100.0), 2)
                            risk = trig_entry - trig_sl
                            if risk > 0 and next_day['High'] >= trig_entry:
                                entry_price = max(trig_entry, round(float(next_day['Open']), 2))
                                sl_price = trig_sl
                                target_price = round(entry_price + custom_rr * risk, 2)
                                qty = int(max_risk_rs // risk)
                                signal_triggered = qty > 0
                    elif bt_strategy == "Swing (20-EMA Pullback)":
                        uptrend = (today['Close'] > today['EMA_50']) and (today['EMA_50'] > today['SMA_200'])
                        pullback = (prev['Low'] <= prev['EMA_20'] * 1.01) and (today['
