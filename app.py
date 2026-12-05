import os
import time
from flask import Flask, render_template, request, jsonify
import pandas as pd
import requests

app = Flask(__name__)
GSHEET_URL = os.environ.get("GSHEET_URL", "").strip()

def calculate_psar(high, low, close, af0=0.02, af_step=0.02, max_af=0.2):
    length = len(close)
    psar = [None] * length
    if length < 2:
        return psar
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
    sym = symbol.upper().replace("-", "").strip()
    base = sym.replace("USDT", "").replace("USD", "")
    if not base:
        base = "BTC"

    # 1. Kaynak: KuCoin Public API (ABD/Render IP engeli yoktur, anlik ve gecmis veri verir)
    kucoin_sym = f"{base}-USDT"
    kucoin_map = {"15m": "15min", "1h": "1hour", "4h": "4hour", "1d": "1day", "1wk": "1week"}
    kc_type = kucoin_map.get(interval, "1day")
    try:
        res = requests.get(
            "https://api.kucoin.com/api/v1/market/candles",
            params={"type": kc_type, "symbol": kucoin_sym},
            timeout=10
        ).json()
        rows = res.get("data", [])
        if rows and len(rows) > 5:
            rows.reverse()  # KuCoin yeniden eskiye verir, ters ceviriyoruz
            rows = rows[-limit:]
            df = pd.DataFrame(rows, columns=["time", "open", "close", "high", "low", "volume", "turnover"])
            df["time"] = df["time"].astype(int)
            for col in ["open", "high", "low", "close", "volume"]:
                df[col] = df[col].astype(float)
            return df[["time", "open", "high", "low", "close", "volume"]].sort_values("time").drop_duplicates("time").reset_index(drop=True)
    except Exception:
        pass

    # 2. Yedek Kaynak: Kraken Public API
    kraken_base = "XBT" if base == "BTC" else base
    kraken_pair = f"{kraken_base}USD"
    kraken_map = {"15m": 15, "1h": 60, "4h": 240, "1d": 1440, "1wk": 10080}
    kr_int = kraken_map.get(interval, 1440)
    res = requests.get(
        "https://api.kraken.com/0/public/OHLC",
        params={"pair": kraken_pair, "interval": kr_int},
        timeout=10
    ).json()
    result = res.get("result", {})
    pair_keys = [k for k in result.keys() if k != "last"]
    if not pair_keys:
        raise ValueError(f"Kripto sembolu bulunamadi: {sym}")
    rows = result[pair_keys[0]][-limit:]
    df = pd.DataFrame(rows, columns=["time", "open", "high", "low", "close", "vwap", "volume", "count"])
    df["time"] = df["time"].astype(int)
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = df[col].astype(float)
    return df[["time", "open", "high", "low", "close", "volume"]].sort_values("time").drop_duplicates("time").reset_index(drop=True)

def get_bist_data(symbol, interval="1d"):
    clean_sym = symbol.upper().strip()
    ticker = clean_sym if clean_sym.endswith(".IS") else f"{clean_sym}.IS"

    now = int(time.time())
    # Zaman dilimine gore geriye donuk saniye hesabi
    if interval in ["15m", "1h", "4h"]:
        yh_interval = "15m" if interval == "15m" else "1h"
        period1 = now - (58 * 86400)  # Son 58 gun
    elif interval == "1wk":
        yh_interval = "1wk"
        period1 = now - (3 * 365 * 86400)  # Son 3 yil
    else:
        yh_interval = "1d"
        period1 = now - (400 * 86400)  # Son 400 gun

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    }
    params = {
        "period1": period1,
        "period2": now,
        "interval": yh_interval,
        "includePrePost": "false"
    }

    for host in ["query1.finance.yahoo.com", "query2.finance.yahoo.com"]:
        try:
            url = f"https://{host}/v8/finance/chart/{ticker}"
            res = requests.get(url, params=params, headers=headers, timeout=10).json()
            chart_data = res.get("chart", {}).get("result")
            if not chart_data:
                continue
            result = chart_data[0]
            timestamps = result.get("timestamp", [])
            quote = result.get("indicators", {}).get("quote", [{}])[0]
            if not timestamps:
                continue

            df = pd.DataFrame({
                "time": timestamps,
                "open": quote.get("open"),
                "high": quote.get("high"),
                "low": quote.get("low"),
                "close": quote.get("close"),
                "volume": quote.get("volume")
            }).dropna(subset=["open", "high", "low", "close"])

            df["time"] = df["time"].astype(int)
            for col in ["open", "high", "low", "close"]:
                df[col] = df[col].astype(float)
            df["volume"] = df["volume"].fillna(0).astype(float)

            # Gunluk ve haftalik grafiklerde ayni gune ait mukerrer zaman damgalarini temizle
            if yh_interval in ["1d", "1wk"]:
                df["day_key"] = df["time"] // 86400
                df = df.drop_duplicates(subset=["day_key"], keep="last").drop(columns=["day_key"])

            df = df.sort_values("time").drop_duplicates("time").reset_index(drop=True)
            if len(df) > 1:
                return df
        except Exception:
            continue

    raise ValueError(f"BIST verisi alinamadi: {ticker}")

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
        if df.empty or len(df) < 2:
            return jsonify({"error": "Yeterli mum verisi bulunamadi"}), 404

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
