import streamlit as st
import pandas as pd
import yfinance as yf
from datetime import datetime

st.set_page_config(page_title="NSE Signal, Backtest & Paper Trading App", layout="wide")
st.title("📊 NSE Signal, Backtest & Paper Trading App")
st.caption("Swing (2–15 Days) & Positional (3–12 Weeks) | Nifty 100 Ready")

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
    user_stocks = st.text_area("NSE Stocks (comma-separated):", value=NIFTY_100_DEFAULT, height=130)

# Initialize Paper Trading Session State
if "paper_trades" not in st.session_state:
    st.session_state.paper_trades = []
if "closed_paper_trades" not in st.session_state:
    st.session_state.closed_paper_trades = []

# Three Clean Tabs
tab1, tab2, tab3 = st.tabs(["📡 Live Buy/Sell Signals", "🧪 Backtesting", "📝 Paper Trading"])

# ==========================================
# SHARED DATA & INDICATOR HELPER
# ==========================================
@st.cache_data(ttl=900)
def fetch_indicators(symbol: str, period: str = "1y") -> pd.DataFrame:
    df = yf.download(f"{symbol}.NS", period=period, interval="1d", progress=False)
    if df.empty or len(df) < 205:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df['EMA_20'] = df['Close'].ewm(span=20, adjust=False).mean()
    df['EMA_50'] = df['Close'].ewm(span=50, adjust=False).mean()
    df['SMA_50'] = df['Close'].rolling(window=50).mean()
    df['SMA_200'] = df['Close'].rolling(window=200).mean()
    df['Vol_SMA_20'] = df['Volume'].rolling(window=20).mean()
    df['High_52W'] = df['High'].rolling(window=250).max()
    df['Swing_Low_5D'] = df['Low'].rolling(window=5).min()
    return df

@st.cache_data(ttl=300)
def get_live_price(symbol: str) -> float:
    df = yf.download(f"{symbol}.NS", period="5d", interval="1d", progress=False)
    if df.empty:
        return 0.0
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    return round(float(df['Close'].iloc[-1]), 2)

# ==========================================
# TAB 1: LIVE BUY / SELL SIGNALS
# ==========================================
with tab1:
    if st.button("🔄 Refresh Live Signals", type="primary", use_container_width=True):
        st.cache_data.clear()

    def analyze_watchlist(tickers: list, max_risk: float) -> pd.DataFrame:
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
                s_entry = f"Exit < ₹{round(float(today['Low']) * 0.999, 2)}"
                s_qty = "All Held"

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

    with st.spinner("Scanning Nifty 100 stocks..."):
        df_out = analyze_watchlist(user_stocks.split(","), max_risk_rs)

    if not df_out.empty:
        c1, c2 = st.columns(2)
        c1.metric("Swing BUYs / SELLs", f"{len(df_out[df_out['Swing (2-15d)']=='BUY'])} / {len(df_out[df_out['Swing (2-15d)']=='SELL'])}")
        c2.metric("Positional BUYs / SELLs", f"{len(df_out[df_out['Positional (3-12w)']=='BUY'])} / {len(df_out[df_out['Positional (3-12w)']=='SELL'])}")

        view_mode = st.radio("Show:", ["All (Buy / Sell / Hold)", "Buy & Sell Only"], horizontal=True)
        actionable_df = df_out[(df_out["Swing (2-15d)"].isin(["BUY", "SELL"])) | (df_out["Positional (3-12w)"].isin(["BUY", "SELL"]))]
        display_df = actionable_df if view_mode == "Buy & Sell Only" else df_out

        st.dataframe(display_df.style.map(highlight_signals, subset=["Swing (2-15d)", "Positional (3-12w)"]), use_container_width=True)
        st.caption(f"Last updated: {datetime.now().strftime('%d %b %Y, %I:%M %p')}")

# ==========================================
# TAB 2: BACKTESTING
# ==========================================
with tab2:
    st.subheader("🧪 Historical Strategy Backtester")
    col_a, col_b, col_c = st.columns(3)
    stock_choices = [s.strip().upper() for s in user_stocks.split(",") if s.strip()]
    bt_stock = col_a.selectbox("Select NSE Stock:", stock_choices, index=0, key="bt_stk")
    bt_strategy = col_b.selectbox("Select Strategy:", ["Swing (20-EMA Pullback)", "Positional (52W High Breakout)"])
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
                    if bt_strategy == "Swing (20-EMA Pullback)":
                        uptrend = (today['Close'] > today['EMA_50']) and (today['EMA_50'] > today['SMA_200'])
                        pullback = (prev['Low'] <= prev['EMA_20'] * 1.01) and (today['Close'] > today['EMA_20']) and (today['Close'] > today['Open'])
                        vol_surge = today['Volume'] > (1.2 * today['Vol_SMA_20'])
                        if uptrend and pullback and vol_surge:
                            trig_entry = round(float(today['High']) * 1.001, 2)
                            trig_sl = round(float(today['Swing_Low_5D']) * 0.995, 2)
                            risk = trig_entry - trig_sl
                            if risk > 0 and next_day['High'] >= trig_entry:
                                entry_price = max(trig_entry, round(float(next_day['Open']), 2))
                                sl_price = trig_sl
                                target_price = round(entry_price + 2.5 * risk, 2)
                                qty = int(max_risk_rs // risk)
                                signal_triggered = qty > 0
                    else:
                        near_52w = today['Close'] >= (today['High_52W'] * 0.98)
                        strong_vol = today['Volume'] > (1.5 * today['Vol_SMA_20'])
                        above_50sma = today['Close'] > today['SMA_50']
                        if near_52w and strong_vol and above_50sma:
                            trig_entry = round(float(today['High']) * 1.001, 2)
                            trig_sl = round(float(today['SMA_50']) * 0.99, 2)
                            risk = trig_entry - trig_sl
                            if risk > 0 and next_day['High'] >= trig_entry:
                                entry_price = max(trig_entry, round(float(next_day['Open']), 2))
                                sl_price = trig_sl
                                target_price = round(entry_price + 3.0 * risk, 2)
                                qty = int(max_risk_rs // risk)
                                signal_triggered = qty > 0

                    if signal_triggered:
                        in_trade = True
                        entry_date = next_date
                else:
                    exit_price = None
                    exit_reason = ""
                    if next_day['Low'] <= sl_price:
                        exit_price = sl_price
                        exit_reason = "Stop-Loss Hit"
                    elif next_day['High'] >= target_price:
                        exit_price = target_price
                        exit_reason = "Target Hit"
                    elif bt_strategy == "Swing (20-EMA Pullback)" and today['Close'] < today['EMA_20']:
                        exit_price = round(float(next_day['Open']), 2)
                        exit_reason = "Closed < 20-EMA"
                    elif bt_strategy == "Positional (52W High Breakout)" and today['Close'] < today['SMA_50']:
                        exit_price = round(float(next_day['Open']), 2)
                        exit_reason = "Closed < 50-SMA"

                    if exit_price is not None:
                        pnl = round((exit_price - entry_price) * qty, 2)
                        trades.append({
                            "Entry Date": entry_date, "Entry (₹)": entry_price,
                            "Exit Date": next_date, "Exit (₹)": exit_price,
                            "Qty": qty, "Exit Reason": exit_reason, "Net P&L (₹)": pnl
                        })
                        in_trade = False

            if not trades:
                st.warning("No completed trades matched this strategy during the selected period.")
            else:
                df_trades = pd.DataFrame(trades)
                wins = len(df_trades[df_trades["Net P&L (₹)"] > 0])
                win_rate = round((wins / len(df_trades)) * 100, 1)
                net_pnl = round(df_trades["Net P&L (₹)"].sum(), 2)

                m1, m2, m3 = st.columns(3)
                m1.metric("Completed Trades", len(df_trades))
                m2.metric("Win Rate", f"{win_rate}%")
                m3.metric("Total Net P&L", f"₹{net_pnl:,.0f}", delta=f"{round((net_pnl/total_capital)*100, 1)}% on Capital")
                st.dataframe(df_trades, use_container_width=True)

# ==========================================
# TAB 3: PAPER TRADING SIMULATOR
# ==========================================
with tab3:
    st.subheader("📝 Virtual Paper Trading Desk")
    st.caption("Practice placing trades with virtual capital at live NSE market prices.")

    # Calculate Virtual Account Summary
    invested_amt = sum(t["Entry"] * t["Qty"] for t in st.session_state.paper_trades)
    realized_pnl = sum(t["PnL"] for t in st.session_state.closed_paper_trades)
    unrealized_pnl = 0.0
    for t in st.session_state.paper_trades:
        curr_px = get_live_price(t["Stock"])
        if curr_px > 0:
            unrealized_pnl += (curr_px - t["Entry"]) * t["Qty"]

    avail_cash = total_capital + realized_pnl - invested_amt

    p1, p2, p3, p4 = st.columns(4)
    p1.metric("Available Virtual Cash", f"₹{avail_cash:,.0f}")
    p2.metric("Invested Capital", f"₹{invested_amt:,.0f}")
    p3.metric("Unrealized P&L (Open)", f"₹{unrealized_pnl:,.0f}")
    p4.metric("Realized P&L (Closed)", f"₹{realized_pnl:,.0f}")

    st.divider()
    st.markdown("#### ➕ Place New Virtual Buy Order")
    oc1, oc2, oc3, oc4 = st.columns(4)
    pt_stock = oc1.selectbox("Stock:", stock_choices, key="pt_stk")
    pt_strategy = oc2.selectbox("Strategy:", ["Swing (2-15d)", "Positional (3-12w)"], key="pt_strat")
    live_px = get_live_price(pt_stock)
    pt_entry = oc3.number_input("Entry Price (₹):", min_value=1.0, value=live_px if live_px > 0 else 100.0, step=1.0)
    pt_sl = oc4.number_input("Stop-Loss (₹):", min_value=1.0, value=round(pt_entry * 0.96, 2), step=1.0)

    oc5, oc6 = st.columns(2)
    pt_target = oc5.number_input("Target Price (₹):", min_value=1.0, value=round(pt_entry * 1.10, 2), step=1.0)
    suggested_qty = int(max_risk_rs // max(pt_entry - pt_sl, 1.0))
    pt_qty = oc6.number_input("Quantity:", min_value=1, value=max(suggested_qty, 1), step=1)

    if st.button("✅ Execute Virtual Buy Order", type="primary", use_container_width=True):
        order_cost = pt_entry * pt_qty
        if order_cost > avail_cash:
            st.error(f"Insufficient virtual cash! Required: ₹{order_cost:,.0f}, Available: ₹{avail_cash:,.0f}")
        else:
            st.session_state.paper_trades.append({
                "Date": datetime.now().strftime("%d %b %Y"),
                "Stock": pt_stock,
                "Strategy": pt_strategy,
                "Entry": pt_entry,
                "SL": pt_sl,
                "Target": pt_target,
                "Qty": pt_qty
            })
            st.success(f"Virtual Buy executed: {pt_qty} shares of {pt_stock} at ₹{pt_entry}")
            st.rerun()

    # Open Virtual Positions
    st.divider()
    st.markdown("#### 📂 Open Virtual Positions")
    if not st.session_state.paper_trades:
        st.info("No open virtual positions yet. Place a virtual buy order above to start tracking.")
    else:
        for idx, trade in enumerate(st.session_state.paper_trades):
            curr_price = get_live_price(trade["Stock"]) or trade["Entry"]
            curr_pnl = round((curr_price - trade["Entry"]) * trade["Qty"], 2)
            col_info, col_btn = st.columns([4, 1])
            col_info.write(
                f"**{trade['Stock']}** ({trade['Strategy']}) | Qty: **{trade['Qty']}** | "
                f"Entry: **₹{trade['Entry']}** | Live: **₹{curr_price}** | "
                f"SL: ₹{trade['SL']} | Target: ₹{trade['Target']} | "
                f"Live P&L: **₹{curr_pnl:,.0f}**"
            )
            if col_btn.button("Close Trade", key=f"close_{idx}"):
                st.session_state.closed_paper_trades.append({
                    "Stock": trade["Stock"],
                    "Strategy": trade["Strategy"],
                    "Entry (₹)": trade["Entry"],
                    "Exit (₹)": curr_price,
                    "Qty": trade["Qty"],
                    "PnL": curr_pnl,
                    "Closed On": datetime.now().strftime("%d %b %Y")
                })
                st.session_state.paper_trades.pop(idx)
                st.rerun()

    # Closed Trade History
    if st.session_state.closed_paper_trades:
        st.divider()
        st.markdown("#### 📜 Closed Virtual Trade History")
        st.dataframe(pd.DataFrame(st.session_state.closed_paper_trades), use_container_width=True)
