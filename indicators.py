import pandas as pd
import numpy as np
import yfinance as yf
import streamlit as st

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
    st_dir, st_val = np.ones(len(df)), np.zeros(len(df))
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
