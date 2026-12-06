import os
import time
import ast
import operator
from concurrent.futures import ThreadPoolExecutor, as_completed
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

def fetch_yahoo_raw(ticker, interval="1d", target_bars=10000):
    now = int(time.time())
    if interval == "15m":
        yh_interval = "15m"
        period1 = now - (59 * 86400)
    elif interval in ["1h", "4h"]:
        yh_interval = "1h"
        period1 = now - (720 * 86400)
    elif interval == "1wk":
        yh_interval = "1wk"
        period1 = 631152000 if target_bars > 300 else now - (3 * 365 * 86400)
    else:
        yh_interval = "1d"
        period1 = 631152000 if target_bars > 300 else now - (365 * 86400)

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

            if yh_interval in ["1d", "1wk"]:
                df["day_key"] = df["time"] // 86400
                df = df.drop_duplicates(subset=["day_key"], keep="last").drop(columns=["day_key"])

            df = df.sort_values("time").drop_duplicates("time").tail(target_bars).reset_index(drop=True)
            if len(df) > 1:
                return df
        except Exception:
            continue
    return pd.DataFrame()

def get_crypto_data(symbol, interval="1d", target_bars=10000):
    sym = symbol.upper().replace("-", "").strip()
    base = sym.replace("USDT", "").replace("USD", "") or "BTC"
    kucoin_sym = f"{base}-USDT"
    kucoin_map = {"15m": "15min", "1h": "1hour", "4h": "4hour", "1d": "1day", "1wk": "1week"}
    kc_type = kucoin_map.get(interval, "1day")

    all_rows = []
    end_at = int(time.time())
    max_loops = 1 if target_bars <= 1500 else 8

    for _ in range(max_loops):
        if len(all_rows) >= target_bars:
            break
        try:
            res = requests.get(
                "https://api.kucoin.com/api/v1/market/candles",
                params={"type": kc_type, "symbol": kucoin_sym, "endAt": end_at},
                timeout=8
            ).json()
            rows = res.get("data", [])
            if not rows:
                break
            all_rows.extend(rows)
            oldest_ts = int(rows[-1][0])
            if oldest_ts >= end_at:
                break
            end_at = oldest_ts - 1
            if len(rows) < 100:
                break
        except Exception:
            break

    if len(all_rows) > 5:
        df = pd.DataFrame(all_rows, columns=["time", "open", "close", "high", "low", "volume", "turnover"])
        df["time"] = df["time"].astype(int)
        for col in ["open", "high", "low", "close", "volume"]:
            df[col] = df[col].astype(float)
        df = df[["time", "open", "high", "low", "close", "volume"]].sort_values("time").drop_duplicates("time")
        return df.tail(target_bars).reset_index(drop=True)

    kraken_base = "XBT" if base == "BTC" else base
    kraken_pair = f"{kraken_base}USD"
    kraken_map = {"15m": 15, "1h": 60, "4h": 240, "1d": 1440, "1wk": 10080}
    kr_int = kraken_map.get(interval, 1440)
    res = requests.get(
        "https://api.kraken.com/0/public/OHLC",
        params={"pair": kraken_pair, "interval": kr_int, "since": 0},
        timeout=8
    ).json()
    result = res.get("result", {})
    pair_keys = [k for k in result.keys() if k != "last"]
    if not pair_keys:
        raise ValueError(f"Kripto sembolu bulunamadi: {sym}")
    rows = result[pair_keys[0]][-target_bars:]
    df = pd.DataFrame(rows, columns=["time", "open", "high", "low", "close", "vwap", "volume", "count"])
    df["time"] = df["time"].astype(int)
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = df[col].astype(float)
    return df[["time", "open", "high", "low", "close", "volume"]].sort_values("time").drop_duplicates("time").reset_index(drop=True)

def get_forex_commodity_data(symbol, interval="1d", target_bars=10000):
    sym = symbol.upper().strip()

    # Gram Altın (TL): Ons Altın (GC=F) * USDTRY / 31.1034768
    if sym in ["XAUTRYG", "GRAMALTIN", "GAUTRY", "XAUTRY"]:
        df_xau = fetch_yahoo_raw("GC=F", interval, target_bars)
        df_try = fetch_yahoo_raw("USDTRY=X", interval, target_bars)
        if df_xau.empty or df_try.empty:
            raise ValueError("Gram altın hesaplaması için Ons veya USDTRY verisi alınamadı.")

        if interval in ["1d", "1wk"]:
            df_xau["mkey"] = df_xau["time"] // 86400
            df_try["mkey"] = df_try["time"] // 86400
        else:
            df_xau["mkey"] = df_xau["time"] // 900
            df_try["mkey"] = df_try["time"] // 900

        merged = pd.merge(
            df_xau,
            df_try[["mkey", "open", "high", "low", "close"]],
            on="mkey",
            suffixes=("_xau", "_try")
        )
        if merged.empty:
            raise ValueError("Gram altın zaman serileri eşleştirilemedi.")

        gram_factor = 31.1034768
        df_out = pd.DataFrame({
            "time": merged["time"],
            "open": (merged["open_xau"] * merged["open_try"]) / gram_factor,
            "high": (merged["high_xau"] * merged["high_try"]) / gram_factor,
            "low": (merged["low_xau"] * merged["low_try"]) / gram_factor,
            "close": (merged["close_xau"] * merged["close_try"]) / gram_factor,
            "volume": merged["volume"]
        })
        return df_out.sort_values("time").drop_duplicates("time").tail(target_bars).reset_index(drop=True)

    # Ons Altın / Gümüş / Petrol / Pariteler
    alias_map = {
        "XAUUSD": "GC=F",
        "ONSALTIN": "GC=F",
        "XAGUSD": "SI=F",
        "BRENT": "BZ=F",
        "WTI": "CL=F",
        "DXY": "DX-Y.NYB",
        "XU100": "XU100.IS"
    }
    if sym in alias_map:
        ticker = alias_map[sym]
    elif sym.endswith("=X") or sym.endswith("=F") or sym.startswith("^"):
        ticker = sym
    else:
        ticker = f"{sym}=X"

    df = fetch_yahoo_raw(ticker, interval, target_bars)
    if df.empty and sym == "XAUUSD":
        df = fetch_yahoo_raw("XAUUSD=X", interval, target_bars)
    if df.empty:
        raise ValueError(f"Emtia/Döviz verisi alınamadı: {sym}")
    return df

def get_bist_data(symbol, interval="1d", target_bars=10000):
    clean_sym = symbol.upper().strip()
    ticker = clean_sym if clean_sym.endswith(".IS") else f"{clean_sym}.IS"
    df = fetch_yahoo_raw(ticker, interval, target_bars)
    if df.empty:
        raise ValueError(f"BIST verisi alınamadı: {ticker}")
    return df

def fetch_market_df(market, symbol, interval="1d", target_bars=10000):
    m = market.upper()
    if m == "CRYPTO":
        return get_crypto_data(symbol, interval, target_bars)
    if m == "FOREX":
        return get_forex_commodity_data(symbol, interval, target_bars)
    return get_bist_data(symbol, interval, target_bars)

def compute_indicators(df):
    df["ema20"] = df["close"].ewm(span=20, adjust=False).mean()
    df["ema50"] = df["close"].ewm(span=50, adjust=False).mean()
    df["ema200"] = df["close"].ewm(span=200, adjust=False).mean()
    df["psar"] = calculate_psar(df["high"].tolist(), df["low"].tolist(), df["close"].tolist())

    sma20 = df["close"].rolling(window=20).mean()
    std20 = df["close"].rolling(window=20).std()
    df["bb_upper"] = sma20 + (2 * std20)
    df["bb_lower"] = sma20 - (2 * std20)

    delta = df["close"].diff()
    gain = (delta.where(delta > 0, 0)).ewm(alpha=1/14, adjust=False).mean()
    loss = (-delta.where(delta < 0, 0)).ewm(alpha=1/14, adjust=False).mean()
    rs = gain / loss.replace(0, 1e-10)
    df["rsi"] = 100 - (100 / (1 + rs))

    ema12 = df["close"].ewm(span=12, adjust=False).mean()
    ema26 = df["close"].ewm(span=26, adjust=False).mean()
    df["macd"] = ema12 - ema26
    df["macd_signal"] = df["macd"].ewm(span=9, adjust=False).mean()
    df["macd_hist"] = df["macd"] - df["macd_signal"]
    return df

SAFE_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

def eval_series_formula(expr_str, df):
    cleaned = (
        expr_str.replace(" VE ", " and ")
        .replace(" VEYA ", " or ")
        .replace(" ve ", " and ")
        .replace(" veya ", " or ")
        .replace("&&", " and ")
        .replace("||", " or ")
    )
    tree = ast.parse(cleaned, mode="eval")

    def get_var_series(name):
        n = name.lower()
        is_prev = False
        if n.startswith("prev_"):
            is_prev = True
            n = n[5:]
        if n in df.columns:
            s = df[n]
            return s.shift(1) if is_prev else s
        raise ValueError(f"Bilinmeyen değişken: {name}")

    def call_func(func_name, args):
        fn = func_name.upper()
        if fn == "EMA":
            period = int(args[0]) if args else 20
            return df["close"].ewm(span=period, adjust=False).mean()
        if fn == "SMA":
            period = int(args[0]) if args else 20
            return df["close"].rolling(window=period).mean()
        if fn == "RSI":
            period = int(args[0]) if args else 14
            delta = df["close"].diff()
            gain = (delta.where(delta > 0, 0)).ewm(alpha=1/period, adjust=False).mean()
            loss = (-delta.where(delta < 0, 0)).ewm(alpha=1/period, adjust=False).mean()
            rs = gain / loss.replace(0, 1e-10)
            return 100 - (100 / (1 + rs))
        if fn == "BB_UPPER":
            period = int(args[0]) if args else 20
            mult = float(args[1]) if len(args) > 1 else 2.0
            return df["close"].rolling(window=period).mean() + mult * df["close"].rolling(window=period).std()
        if fn == "BB_LOWER":
            period = int(args[0]) if args else 20
            mult = float(args[1]) if len(args) > 1 else 2.0
            return df["close"].rolling(window=period).mean() - mult * df["close"].rolling(window=period).std()
        if fn == "PSAR":
            return df["psar"]
        if fn == "MACD":
            return df["macd"]
        if fn == "MACD_SIGNAL":
            return df["macd_signal"]
        if fn == "PREV":
            s = args[0]
            bars = int(args[1]) if len(args) > 1 else 1
            return s.shift(bars) if isinstance(s, pd.Series) else s
        if fn == "CROSS_UP":
            s1, s2 = args[0], args[1]
            p1 = s1.shift(1) if isinstance(s1, pd.Series) else s1
            p2 = s2.shift(1) if isinstance(s2, pd.Series) else s2
            return (p1 <= p2) & (s1 > s2)
        if fn == "CROSS_DOWN":
            s1, s2 = args[0], args[1]
            p1 = s1.shift(1) if isinstance(s1, pd.Series) else s1
            p2 = s2.shift(1) if isinstance(s2, pd.Series) else s2
            return (p1 >= p2) & (s1 < s2)
        raise ValueError(f"Bilinmeyen fonksiyon: {func_name}")

    def _eval(node):
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Name):
            return get_var_series(node.id)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            evaluated_args = [_eval(a) for a in node.args]
            return call_func(node.func.id, evaluated_args)
        if isinstance(node, ast.UnaryOp) and type(node.op) in SAFE_OPS:
            return SAFE_OPS[type(node.op)](_eval(node.operand))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            val = _eval(node.operand)
            return ~val if isinstance(val, pd.Series) else not bool(val)
        if isinstance(node, ast.BinOp) and type(node.op) in SAFE_OPS:
            return SAFE_OPS[type(node.op)](_eval(node.left), _eval(node.right))
        if isinstance(node, ast.BoolOp):
            vals = [_eval(v) for v in node.values]
            res = vals[0]
            for v in vals[1:]:
                if isinstance(node.op, ast.And):
                    res = res & v if (isinstance(res, pd.Series) or isinstance(v, pd.Series)) else (bool(res) and bool(v))
                elif isinstance(node.op, ast.Or):
                    res = res | v if (isinstance(res, pd.Series) or isinstance(v, pd.Series)) else (bool(res) or bool(v))
            return res
        if isinstance(node, ast.Compare):
            left = _eval(node.left)
            total_cond = None
            for op, comp in zip(node.ops, node.comparators):
                if type(op) not in SAFE_OPS:
                    raise ValueError("Desteklenmeyen karşılaştırma operatörü")
                right = _eval(comp)
                cond = SAFE_OPS[type(op)](left, right)
                if total_cond is None:
                    total_cond = cond
                else:
                    total_cond = total_cond & cond if (isinstance(total_cond, pd.Series) or isinstance(cond, pd.Series)) else (bool(total_cond) and bool(cond))
                left = right
            return total_cond
        raise ValueError("Geçersiz formül sözdizimi")

    result = _eval(tree)
    if isinstance(result, pd.Series):
        val = result.iloc[-1]
        return bool(val) if pd.notna(val) else False
    return bool(result)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/data")
def api_data():
    market = request.args.get("market", "CRYPTO")
    symbol = request.args.get("symbol", "BTCUSDT").strip()
    interval = request.args.get("interval", "1d")

    try:
        df = fetch_market_df(market, symbol, interval, target_bars=10000)
        if df.empty or len(df) < 2:
            return jsonify({"error": "Yeterli mum verisi bulunamadi"}), 404

        df = compute_indicators(df)

        def to_series(col, digits=4):
            return [{"time": int(r.time), "value": round(getattr(r, col), digits)} for r in df.itertuples() if pd.notna(getattr(r, col))]

        candles = df[["time", "open", "high", "low", "close"]].to_dict(orient="records")
        macd_hist = [
            {"time": int(r.time), "value": round(r.macd_hist, 4), "color": "#26a69a" if r.macd_hist >= 0 else "#ef5350"}
            for r in df.itertuples() if pd.notna(r.macd_hist)
        ]

        return jsonify({
            "candles": candles,
            "ema20": to_series("ema20"),
            "ema50": to_series("ema50"),
            "ema200": to_series("ema200"),
            "psar": to_series("psar"),
            "bb_upper": to_series("bb_upper"),
            "bb_lower": to_series("bb_lower"),
            "rsi": to_series("rsi", 2),
            "macd": to_series("macd"),
            "macd_signal": to_series("macd_signal"),
            "macd_hist": macd_hist,
            "count": len(candles)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

def evaluate_symbol(item, interval, strategy, custom_formula=""):
    market = item.get("market", "BIST")
    symbol = item.get("symbol", "").upper().strip()
    if not symbol:
        return None
    try:
        df = fetch_market_df(market, symbol, interval, target_bars=250)
        if df.empty or len(df) < 30:
            return None
        df = compute_indicators(df)

        curr = df.iloc[-1]
        prev = df.iloc[-2]
        price = round(float(curr["close"]), 4)
        change_pct = round(((float(curr["close"]) - float(prev["close"])) / float(prev["close"])) * 100, 2)
        rsi_val = round(float(curr["rsi"]), 1) if pd.notna(curr["rsi"]) else 50.0

        matched = False
        note = ""

        if strategy == "custom" and custom_formula.strip():
            if eval_series_formula(custom_formula, df):
                matched = True
                note = f"Formül Eşleşti | RSI: {rsi_val}"
        elif strategy == "all":
            matched = True
            note = f"RSI: {rsi_val}"
        elif strategy == "psar_buy":
            if pd.notna(curr["psar"]) and curr["close"] > curr["psar"]:
                fresh = pd.notna(prev["psar"]) and prev["close"] <= prev["psar"]
                matched = True
                note = "Yeni PSAR AL Kesişimi!" if fresh else f"PSAR Destek: {round(curr['psar'], 2)}"
        elif strategy == "ema_bull":
            if curr["ema20"] > curr["ema50"] and curr["close"] > curr["ema20"]:
                matched = True
                note = f"EMA20 > EMA50 | RSI: {rsi_val}"
        elif strategy == "ema_cross_up":
            if prev["ema20"] <= prev["ema50"] and curr["ema20"] > curr["ema50"]:
                matched = True
                note = "EMA 20/50 Altın Kesişim"
        elif strategy == "rsi_oversold":
            if rsi_val < 35:
                matched = True
                note = f"Düşük RSI: {rsi_val}"
        elif strategy == "rsi_overbought":
            if rsi_val > 70:
                matched = True
                note = f"Yüksek RSI: {rsi_val}"
        elif strategy == "macd_bull":
            if pd.notna(curr["macd"]) and pd.notna(curr["macd_signal"]):
                if prev["macd"] <= prev["macd_signal"] and curr["macd"] > curr["macd_signal"]:
                    matched = True
                    note = "MACD Yukarı Kesişim"
                elif curr["macd_hist"] > 0 and prev["macd_hist"] <= 0:
                    matched = True
                    note = "MACD Histogram Pozitif"
        elif strategy == "bb_lower":
            if pd.notna(curr["bb_lower"]) and curr["close"] <= curr["bb_lower"] * 1.015:
                matched = True
                note = f"BB Alt Bant Yakını ({round(curr['bb_lower'], 2)})"

        if matched:
            return {
                "market": market,
                "symbol": symbol,
                "price": price,
                "change": change_pct,
                "rsi": rsi_val,
                "note": note
            }
    except Exception:
        return None
    return None

@app.route("/api/scan", methods=["POST"])
def api_scan():
    body = request.get_json() or {}
    items = body.get("items", [])
    interval = body.get("interval", "1d")
    strategy = body.get("strategy", "psar_buy")
    custom_formula = body.get("custom_formula", "")

    if not items:
        return jsonify({"results": []})

    if strategy == "custom":
        if not custom_formula.strip():
            return jsonify({"error": "Lütfen bir formül yazın."}), 400
        try:
            dummy_df = pd.DataFrame({
                "open": [10.0, 11.0], "high": [12.0, 13.0], "low": [9.0, 10.0],
                "close": [11.0, 12.0], "volume": [100.0, 200.0]
            })
            dummy_df = compute_indicators(dummy_df)
            eval_series_formula(custom_formula, dummy_df)
        except Exception as e:
            return jsonify({"error": f"Formül Hatası: {str(e)}"}), 400

    results = []
    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(evaluate_symbol, item, interval, strategy, custom_formula) for item in items]
        for future in as_completed(futures):
            res = future.result()
            if res:
                results.append(res)

    results.sort(key=lambda x: x["change"], reverse=True)
    return jsonify({"results": results})

@app.route("/api/formulas", methods=["GET", "POST"])
def handle_formulas():
    default_formulas = [
        {"name": "PSAR Yukarı Kesişim + RSI < 55", "formula": "CROSS_UP(close, psar) and RSI(14) < 55"},
        {"name": "EMA 9 / EMA 21 Altın Kesişim", "formula": "CROSS_UP(EMA(9), EMA(21)) and close > EMA(50)"},
        {"name": "Bollinger Alt Bandı Dönüş", "formula": "low <= BB_LOWER(20) and close > open"}
    ]
    if not GSHEET_URL:
        return jsonify(default_formulas) if request.method == "GET" else jsonify({"status": "no_url"})
    try:
        if request.method == "GET":
            res = requests.get(GSHEET_URL, params={"key": "CUSTOM_FORMULAS"}, timeout=10)
            data = res.json()
            return jsonify(data if isinstance(data, list) and len(data) > 0 else default_formulas)
        else:
            payload = request.get_json()
            requests.post(GSHEET_URL, json={"key": "CUSTOM_FORMULAS", "drawings": payload.get("formulas", [])}, timeout=10)
            return jsonify({"status": "ok"})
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
    default_lists = {
        "Genel Liste": [
            {"market": "CRYPTO", "symbol": "BTCUSDT"},
            {"market": "BIST", "symbol": "THYAO"},
            {"market": "FOREX", "symbol": "XAUUSD"},
            {"market": "FOREX", "symbol": "XAUTRYG"}
        ]
    }
    if not GSHEET_URL:
        return jsonify(default_lists) if request.method == "GET" else jsonify({"status": "no_url"})
    try:
        if request.method == "GET":
            res = requests.get(GSHEET_URL, params={"key": "WATCHLISTS_V2"}, timeout=10)
            data = res.json()
            if isinstance(data, dict) and len(data) > 0:
                return jsonify(data)
            old_res = requests.get(GSHEET_URL, params={"key": "WATCHLIST"}, timeout=10).json()
            if isinstance(old_res, list) and len(old_res) > 0:
                return jsonify({"Genel Liste": old_res})
            return jsonify(default_lists)
        else:
            payload = request.get_json()
            requests.post(GSHEET_URL, json={"key": "WATCHLISTS_V2", "drawings": payload.get("lists", {})}, timeout=10)
            return jsonify({"status": "ok"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
