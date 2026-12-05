import os
from flask import Flask, render_template, request, jsonify
import yfinance as yf
import pandas as pd
import requests

app = Flask(__name__)
GSHEET_URL = os.environ.get("GSHEET_URL", "").strip()

def calculate_psar(high, low, close, af0=0.02, af_step=0.02, max_af=0.2):
    length = len(close)
    psar = [None] * length
    bull = True
    af = af0
    ep = high[0]
    sar = low[0]

    for i in range(1, length):
        psar[i] = sar
        if bull:
            sar = sar + af * (ep - sar)
            sar = min(sar, low[i - 1], low[i - 2] if i >= 2 else low[i - 1])
            if low[i] < sar:
                bull = False
                sar = ep
                ep = low[i]
                af = af0
            else:
                if high[i] > ep:
                    ep = high[i]
                    af = min(af + af_step, max_af)
        else:
            sar = sar + af * (ep - sar)
            sar = max(sar, high[i - 1], high[i - 2] if i >= 2 else high[i - 1])
            if high[i] > sar:
                bull = True
                sar = ep
                ep = high[i]
                af = af0
            else:
                if low[i] < ep:
                    ep = low[i]
                    af = min(af + af_step, max_af)
    return psar

def get_crypto_data(symbol, interval="1d", limit=300):
    url = "https://api.binance.com/api/v3/klines"
    params = {"symbol": symbol.upper(), "interval": interval, "limit": limit}
    res = requests.get(url, params=params, timeout=10).json()
    
    df = pd.DataFrame(res, columns=[
        "time", "open", "high", "low", "close", "volume",
        "close_time", "qav", "num_trades", "taker_base_vol", "taker_quote_vol", "ignore"
    ])
    df["time"] = (df["time"] // 1000).astype(int)
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = df[col].astype(float)
    return df[["time", "open", "high", "low", "close", "volume"]]

def get_bist_data(symbol, interval="1d", period="1y"):
    ticker = symbol.upper() if symbol.upper().endswith(".IS") else f"{symbol.upper()}.IS"
    if interval in ["15m", "1h"]:
        period = "60d"
    df = yf.download(ticker, period=period, interval=interval, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.reset_index()
    date_col = "Datetime" if "Datetime" in df.columns else "Date"
    df["time"] = (pd.to_datetime(df[date_col]).astype("int64") // 10**9).astype(int)
    df = df.rename(columns={"Open": "open", "High": "high", "Low": "low", "Close": "close", "Volume": "volume"})
    return df[["time", "open", "high", "low", "close", "volume"]].dropna().reset_index(drop=True)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/data")
def api_data():
    market = request.args.get("market", "CRYPTO")
    symbol = request.args.get("symbol", "BTCUSDT").strip()
    interval = request.args.get("interval", "1d")

    try:
        df = get_crypto_data(symbol, interval) if market == "CRYPTO" else get_bist_data(symbol, interval)
        if df.empty:
            return jsonify({"error": "Veri bulunamadi"}), 404

        df["ema20"] = df["close"].ewm(span=20, adjust=False).mean()
        df["ema50"] = df["close"].ewm(span=50, adjust=False).mean()
        df["psar"] = calculate_psar(df["high"].tolist(), df["low"].tolist(), df["close"].tolist())

        candles = df[["time", "open", "high", "low", "close"]].to_dict(orient="records")
        ema20 = [{"time": int(r.time), "value": round(r.ema20, 4)} for r in df.itertuples() if pd.notna(r.ema20)]
        ema50 = [{"time": int(r.time), "value": round(r.ema50, 4)} for r in df.itertuples() if pd.notna(r.ema50)]
        psar_data = [{"time": int(r.time), "value": round(r.psar, 4)} for r in df.itertuples() if pd.notna(r.psar)]

        return jsonify({"candles": candles, "ema20": ema20, "ema50": ema50, "psar": psar_data})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/drawings", methods=["GET", "POST"])
def handle_drawings():
    if not GSHEET_URL:
        return jsonify([]) if request.method == "GET" else jsonify({"status": "no_url"})
    try:
        if request.method == "GET":
            key = request.args.get("key", "")
            res = requests.get(GSHEET_URL, params={"key": key}, timeout=10)
            return jsonify(res.json())
        else:
            payload = request.get_json()
            res = requests.post(GSHEET_URL, json=payload, timeout=10)
            return jsonify(res.json())
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/watchlist", methods=["GET", "POST"])
def handle_watchlist():
    default_list = [
        {"market": "CRYPTO", "symbol": "BTCUSDT"},
        {"market": "CRYPTO", "symbol": "ETHUSDT"},
        {"market": "BIST", "symbol": "THYAO"},
        {"market": "BIST", "symbol": "ASELS"}
    ]
    if not GSHEET_URL:
        return jsonify(default_list) if request.method == "GET" else jsonify({"status": "no_url"})
    try:
        if request.method == "GET":
            res = requests.get(GSHEET_URL, params={"key": "WATCHLIST"}, timeout=10)
            data = res.json()
            return jsonify(data if isinstance(data, list) and len(data) > 0 else default_list)
        else:
            payload = request.get_json()
            requests.post(GSHEET_URL, json={"key": "WATCHLIST", "drawings": payload.get("list", [])}, timeout=10)
            return jsonify({"status": "ok"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
