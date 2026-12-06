import os
import time
import ast
import operator
from concurrent.futures import ThreadPoolExecutor, as_completed
from flask import Flask, render_template, request, jsonify
import pandas as pd
import numpy as np
import requests

app = Flask(__name__)
GSHEET_URL = os.environ.get("GSHEET_URL", "").strip()

MARKET_CACHE = {}

def get_cache_ttl(interval):
    if interval == "15m":
        return 30
    if interval in ["1h", "4h"]:
        return 120
    return 300

GRAM_COMMODITIES = {
    "XAU": ("GC=F", "Gram Altın (TL)"),
    "XAG": ("SI=F", "Gram Gümüş (TL)"),
    "XPT": ("PL=F", "Gram Platin (TL)"),
    "XPD": ("PA=F", "Gram Paladyum (TL)")
}

CURRENCY_CODES = {"USD", "EUR", "TRY", "GBP", "JPY", "CHF", "AUD", "CAD", "NZD", "SEK", "NOK", "RUB", "CNY", "AED", "SAR"}

BIST_CACHE = {"symbols": [], "updated_at": 0}

BIST_FALLBACK_POOL = [
    "ACSEL","ADEL","ADESE","ADGYO","AEFES","AFYON","AGESA","AGHOL","AGROT","AHGAZ","AKBNK","AKCNS","AKENR","AKFGY","AKFYE","AKGRT","AKMGY","AKSA","AKSEN","AKSGY","AKSUE","AKYHO","ALARK","ALBRK","ALCAR","ALCTL","ALFAS","ALGYO","ALKA","ALKIM","ALMAD","ALTNY","ALVES","ANELE","ANGEN","ANHYT","ANSGR","ARASE","ARCLK","ARDYZ","ARENA","ARSAN","ARTMS","ARZUM","ASELS","ASGYO","ASTOR","ASUZU","ATAGY","ATAKP","ATATP","ATEKS","ATLAS","ATSYH","AVGYO","AVHOL","AVOD","AVPGY","AVTUR","AYCES","AYDEM","AYEN","AYES","AYGAZ","AZTEK","BAGFS","BAKAB","BALAT","BANVT","BARMA","BASCM","BASGZ","BAYRK","BEGYO","BERA","BEYAZ","BFREN","BIENY","BIGCH","BIMAS","BINHO","BIOEN","BIZIM","BJKAS","BLCYT","BMSCH","BMSTL","BNTAS","BOBET","BORLS","BORSK","BOSSA","BRISA","BRKO","BRKSN","BRKVY","BRLSM","BRMEN","BRSAN","BRYAT","BSOKE","BTCIM","BUCIM","BURCE","BURVA","BVSAN","BYDNR","CANTE","CASA","CATES","CCOLA","CELHA","CEMAS","CEMTS","CEOEM","CIMSA","CLEBI","CMBTN","CMENT","CONSE","COSMO","CRDFA","CRFSA","CUSAN","CVKMD","CWENE","DAGHL","DAGI","DAPGM","DARDL","DENGE","DERHL","DERIM","DESA","DESPC","DEVA","DGATE","DGGYO","DGNMO","DIRIT","DITAS","DMRGD","DMSAS","DNISI","DOAS","DOBUR","DOCO","DOFER","DOGUB","DOHOL","DOKTA","DURDO","DYOBY","DZGYO","EBEBK","ECILC","ECZYT","EDATA","EDIP","EGEEN","EGEPO","EGGUB","EGPRO","EGSER","EKGYO","EKIZ","EKOS","EKSUN","ELITE","EMKEL","EMNIS","ENERY","ENJSA","ENKAI","ENSRI","ENTRA","EPLAS","ERBOS","ERCB","EREGL","ERSU","ESCAR","ESCOM","ESEN","ETILR","ETYAT","EUHOL","EUKYO","EUREN","EUYO","EYGYO","FADE","FENER","FLAP","FMIZP","FONET","FORMT","FORTE","FRIGO","FROTO","FZLGY","GARAN","GARFA","GEDIK","GEDZA","GENIL","GENTS","GEREL","GESAN","GIPTA","GLBMD","GLCVY","GLRYH","GLYHO","GMTAS","GOKNR","GOLTS","GOODY","GOZDE","GRNYO","GRSEL","GRTRK","GSDDE","GSDHO","GSRAY","GUBRF","GWIND","GZNMI","HALKB","HATEK","HATSN","HDFGS","HEDEF","HEKTS","HKTM","HLGYO","HOROZ","HRKET","HTTBT","HUBVC","HUNER","HURGZ","ICBCT","ICUGS","IDGYO","IEYHO","IHAAS","IHEVA","IHGZT","IHLAS","IHLGM","IHYAY","IMASM","INDES","INFO","INGRM","INTEM","INVEO","INVES","IPEKE","ISATR","ISBIR","ISBTR","ISCTR","ISDMR","ISFIN","ISGSY","ISGYO","ISKPL","ISKUR","ISMEN","ISSEN","ISYAT","IZENR","IZFAS","IZINV","IZMDC","JANTS","KAPLM","KAREL","KARSN","KARTN","KARYE","KATMR","KAYSE","KBORU","KCAER","KCHOL","KENT","KERVN","KERVT","KFEIN","KGYO","KIMMR","KLGYO","KLKIM","KLMSN","KLNMA","KLRHO","KLSER","KLSYN","KMPUR","KNFRT","KONKA","KONTR","KONYA","KOPOL","KORDS","KOTON","KOZAA","KOZAL","KRDMA","KRDMB","KRDMD","KRGYO","KRONT","KRPLS","KRSTL","KRTEK","KRVGD","KSTUR","KTLEV","KTSKR","KUTPO","KUVVA","KUYAS","KZBGY","KZGYO","LIDER","LIDFA","LILAK","LINK","LKMNH","LMKDC","LOGO","LRSHO","LUKSK","MAALT","MACKO","MAGEN","MAKIM","MAKTK","MANAS","MARBL","MARKA","MARTI","MAVI","MEDTR","MEGAP","MEGMT","MEKAG","MEPET","MERCN","MERIT","MERKO","METRO","METUR","MGROS","MHRGY","MIATK","MMCAS","MNDRS","MNDTR","MOBTL","MOGAN","MPARK","MRGYO","MRSHL","MSGYO","MTRKS","MTRYO","MZHLD","NATEN","NETAS","NIBAS","NTGAZ","NTHOL","NUGYO","NUHCM","OBAMS","OBASE","ODAS","ODINE","OFSYM","ONCSM","ONRYT","ORCAY","ORGE","ORMA","OSMEN","OSTIM","OTKAR","OTTO","OYAKC","OYAYO","OYLUM","OYYAT","OZGYO","OZKGY","OZRDN","OZSUB","PAGYO","PAMEL","PAPIL","PARSN","PASEU","PATEK","PCILT","PEGYO","PEKGY","PENGD","PENTA","PETKM","PETUN","PGSUS","PINSU","PKART","PKENT","PLTUR","PNLSN","PNSUT","POLHO","POLTK","PRDGS","PRKAB","PRKME","PRZMA","PSDTC","PSGYO","QNBFB","QNBFL","QUAGR","RALYH","RAYSG","REEDR","RGYAS","RNPOL","RODRG","ROYAL","RTALB","RUBNS","RYGYO","RYSAS","SAFKR","SAHOL","SAMAT","SANEL","SANFM","SANKO","SARKY","SASA","SAYAS","SDTTR","SEGMN","SEGYO","SEKFK","SEKUR","SELEC","SELGD","SELVA","SEYKM","SILVR","SISE","SKBNK","SKTAS","SKYLP","SKYMD","SMART","SMRTG","SNGYO","SNICA","SNKRN","SNPAM","SODSN","SOKE","SOKM","SONME","SRVGY","SUMAS","SUNTK","SURGY","SUWEN","TABGD","TARKM","TATEN","TATGD","TAVHL","TBORG","TCELL","TDGYO","TEKTU","TERA","TETMT","TEZOL","TGSAS","THYAO","TKFEN","TKNSA","TLMAN","TMPOL","TMSN","TNZTP","TOASO","TRCAS","TRGYO","TRILC","TSGYO","TSKB","TSPOR","TTKOM","TTRAK","TUCLK","TUKAS","TUPRS","TUREX","TURGG","TURSG","UFUK","ULAS","ULKER","ULUFA","ULUSE","ULUUN","UMPAS","UNLU","USAK","UZERB","VAKBN","VAKFN","VAKKO","VANGD","VBTYZ","VERTU","VERUS","VESBE","VESTL","VKFYO","VKGYO","VKING","VRGYO","YAPRK","YATAS","YAYLA","YBTAS","YEOTK","YESIL","YGGYO","YGYO","YKBNK","YKSLN","YONGA","YUNSA","YYAPI","YYLGD","ZEDUR","ZOREN","ZRGYO"
]

def fetch_live_bist_all(force=False):
    now = time.time()
    if not force and BIST_CACHE["symbols"] and (now - BIST_CACHE["updated_at"] < 21600):
        return BIST_CACHE["symbols"]

    symbols = set()
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
        "Accept": "application/json"
    }

    # 1. TradingView Türkiye Tarayıcı API
    try:
        res = requests.post(
            "https://scanner.tradingview.com/turkey/scan",
            json={
                "filter": [{"left": "type", "operation": "in_range", "right": ["stock", "dr"]}],
                "options": {"lang": "tr"},
                "symbols": {"query": {"types": []}, "tickers": []},
                "columns": ["name"],
                "sort": {"sortBy": "name", "sortOrder": "asc"},
                "range": [0, 1000]
            },
            headers=headers,
            timeout=8
        ).json()
        for row in res.get("data", []):
            s = row.get("s", "")
            if ":" in s:
                exch, code = s.split(":", 1)
                if exch == "BIST" and code.isalnum():
                    symbols.add(code.upper())
    except Exception:
        pass

    # 2. İş Yatırım API
    if len(symbols) < 100:
        try:
            res = requests.get(
                "https://www.isyatirim.com.tr/_layouts/15/Isyatirim.Website/Common/Data.aspx/HisseSenetleri",
                headers=headers,
                timeout=8
            ).json()
            for item in res.get("value", []):
                code = str(item.get("HisseKodu", "")).strip().upper()
                if code and code.isalnum() and len(code) <= 6:
                    symbols.add(code)
        except Exception:
            pass

    # 3. Google E-Tablo kalıcı önbelleği veya yerleşik tam havuz
    if len(symbols) < 100 and GSHEET_URL:
        try:
            res = requests.get(GSHEET_URL, params={"key": "BIST_ALL_CACHE"}, timeout=6).json()
            if isinstance(res, list) and len(res) > 100:
                symbols.update(res)
        except Exception:
            pass

    if len(symbols) < 100:
        symbols.update(BIST_FALLBACK_POOL)

    sorted_syms = sorted(list(symbols))
    BIST_CACHE["symbols"] = sorted_syms
    BIST_CACHE["updated_at"] = now

    if GSHEET_URL and len(sorted_syms) > 100:
        try:
            requests.post(GSHEET_URL, json={"key": "BIST_ALL_CACHE", "drawings": sorted_syms}, timeout=5)
        except Exception:
            pass

    return sorted_syms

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

def calculate_supertrend(df, period=10, multiplier=3.0):
    high = df["high"]
    low = df["low"]
    close = df["close"]
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1/period, adjust=False).mean()

    hl2 = (high + low) / 2.0
    upperband = hl2 + (multiplier * atr)
    lowerband = hl2 - (multiplier * atr)

    in_uptrend = [True] * len(df)
    st = [np.nan] * len(df)

    for i in range(1, len(df)):
        curr_close = close.iloc[i]
        prev_upper = upperband.iloc[i - 1]
        prev_lower = lowerband.iloc[i - 1]

        if curr_close > prev_upper:
            in_uptrend[i] = True
        elif curr_close < prev_lower:
            in_uptrend[i] = False
        else:
            in_uptrend[i] = in_uptrend[i - 1]
            if in_uptrend[i] and lowerband.iloc[i] < prev_lower:
                lowerband.iloc[i] = prev_lower
            if not in_uptrend[i] and upperband.iloc[i] > prev_upper:
                upperband.iloc[i] = prev_upper

        st[i] = lowerband.iloc[i] if in_uptrend[i] else upperband.iloc[i]

    return pd.Series(st, index=df.index), pd.Series(in_uptrend, index=df.index), atr

YAHOO_SESSION = requests.Session()
YAHOO_SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Origin": "https://finance.yahoo.com",
    "Referer": "https://finance.yahoo.com/"
})

def fetch_yahoo_raw(ticker, interval="1d", target_bars=1500):
    if interval == "15m":
        yh_interval = "15m"
        yh_range = "60d"
    elif interval in ["1h", "4h"]:
        yh_interval = "1h"
        yh_range = "2y" if target_bars > 300 else "6mo"
    elif interval == "1wk":
        yh_interval = "1wk"
        yh_range = "10y" if target_bars > 300 else "3y"
    else:
        yh_interval = "1d"
        yh_range = "5y" if target_bars > 300 else "1y"

    params = {
        "range": yh_range,
        "interval": yh_interval,
        "includePrePost": "false"
    }

    for host in ["query1.finance.yahoo.com", "query2.finance.yahoo.com"]:
        try:
            url = f"https://{host}/v8/finance/chart/{ticker}"
            r = YAHOO_SESSION.get(url, params=params, timeout=8)
            if r.status_code == 401 or r.status_code == 429:
                YAHOO_SESSION.get("https://fc.yahoo.com", timeout=5)
                r = YAHOO_SESSION.get(url, params=params, timeout=8)

            res = r.json()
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

def get_crypto_data(symbol, interval="1d", target_bars=1500):
    sym = symbol.upper().replace("-", "").strip()
    base = sym.replace("USDT", "").replace("BUSD", "") or "BTC"
    kucoin_sym = f"{base}-USDT"
    kucoin_map = {"15m": "15min", "1h": "1hour", "4h": "4hour", "1d": "1day", "1wk": "1week"}
    sec_map = {"15m": 900, "1h": 3600, "4h": 14400, "1d": 86400, "1wk": 604800}
    kc_type = kucoin_map.get(interval, "1day")
    bar_sec = sec_map.get(interval, 86400)

    # KuCoin startAt + endAt ile tek istekte 1500 mum döndürür (parametresiz 100 mum sınırını aşar)
    try:
        now = int(time.time())
        start_at = now - (target_bars * bar_sec)
        res = requests.get(
            "https://api.kucoin.com/api/v1/market/candles",
            params={"type": kc_type, "symbol": kucoin_sym, "startAt": start_at, "endAt": now},
            timeout=7
        ).json()
        rows = res.get("data", [])
        if len(rows) > 5:
            df = pd.DataFrame(rows, columns=["time", "open", "close", "high", "low", "volume", "turnover"])
            df["time"] = df["time"].astype(int)
            for col in ["open", "high", "low", "close", "volume"]:
                df[col] = df[col].astype(float)
            df = df[["time", "open", "high", "low", "close", "volume"]].sort_values("time").drop_duplicates("time")
            return df.tail(target_bars).reset_index(drop=True)
    except Exception:
        pass

    kraken_base = "XBT" if base == "BTC" else base
    kraken_pair = f"{kraken_base}USD"
    kraken_map = {"15m": 15, "1h": 60, "4h": 240, "1d": 1440, "1wk": 10080}
    kr_int = kraken_map.get(interval, 1440)
    res = requests.get(
        "https://api.kraken.com/0/public/OHLC",
        params={"pair": kraken_pair, "interval": kr_int},
        timeout=7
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

def get_gram_metal_data(metal_code, interval="1d", target_bars=1500):
    ons_ticker, label = GRAM_COMMODITIES[metal_code]
    with ThreadPoolExecutor(max_workers=2) as ex:
        f_ons = ex.submit(fetch_yahoo_raw, ons_ticker, interval, target_bars)
        f_try = ex.submit(fetch_yahoo_raw, "USDTRY=X", interval, target_bars)
        df_ons = f_ons.result()
        df_try = f_try.result()

    if df_ons.empty or df_try.empty:
        raise ValueError(f"{label} hesaplaması için Ons veya USDTRY verisi alınamadı.")

    if interval in ["1d", "1wk"]:
        df_ons["mkey"] = df_ons["time"] // 86400
        df_try["mkey"] = df_try["time"] // 86400
    else:
        df_ons["mkey"] = df_ons["time"] // 900
        df_try["mkey"] = df_try["time"] // 900

    merged = pd.merge(
        df_ons,
        df_try[["mkey", "open", "high", "low", "close"]],
        on="mkey",
        suffixes=("_ons", "_try")
    )
    if merged.empty:
        raise ValueError(f"{label} zaman serileri eşleştirilemedi.")

    gram_factor = 31.1034768
    df_out = pd.DataFrame({
        "time": merged["time"],
        "open": (merged["open_ons"] * merged["open_try"]) / gram_factor,
        "high": (merged["high_ons"] * merged["high_try"]) / gram_factor,
        "low": (merged["low_ons"] * merged["low_try"]) / gram_factor,
        "close": (merged["close_ons"] * merged["close_try"]) / gram_factor,
        "volume": merged["volume"]
    })
    return df_out.sort_values("time").drop_duplicates("time").tail(target_bars).reset_index(drop=True)

def fetch_universal_df(symbol, market_hint="", interval="1d", target_bars=1500):
    sym = symbol.upper().strip()
    m = market_hint.upper().strip()

    cache_key = f"{sym}|{interval}|{target_bars}"
    now = time.time()
    cached = MARKET_CACHE.get(cache_key)
    if cached and (now - cached["ts"] < get_cache_ttl(interval)):
        return cached["df"].copy()

    df = pd.DataFrame()
    if m == "CRYPTO" or sym.endswith("USDT") or sym.endswith("BUSD") or sym.endswith("-USDT"):
        df = get_crypto_data(sym, interval, target_bars)
    elif (sym.endswith("TRYG") or sym.endswith("TRY")) and len(sym) in [6, 7] and sym[:3] in GRAM_COMMODITIES:
        df = get_gram_metal_data(sym[:3], interval, target_bars)
    elif sym.endswith("USD") and len(sym) == 6 and sym[:3] in GRAM_COMMODITIES:
        ons_ticker, _ = GRAM_COMMODITIES[sym[:3]]
        df = fetch_yahoo_raw(ons_ticker, interval, target_bars)
        if df.empty:
            df = fetch_yahoo_raw(f"{sym}=X", interval, target_bars)
    elif len(sym) == 6 and sym[:3] in CURRENCY_CODES and sym[3:] in CURRENCY_CODES:
        df = fetch_yahoo_raw(f"{sym}=X", interval, target_bars)
    elif any(ch in sym for ch in ["=", ".", "-", "^"]) or m == "GLOBAL":
        df = fetch_yahoo_raw(sym, interval, target_bars)
    else:
        df = fetch_yahoo_raw(f"{sym}.IS", interval, target_bars)
        if df.empty:
            df = fetch_yahoo_raw(sym, interval, target_bars)

    if df.empty:
        raise ValueError(f"Veri bulunamadı: {sym}")

    if len(MARKET_CACHE) > 150:
        MARKET_CACHE.clear()
    MARKET_CACHE[cache_key] = {"ts": now, "df": df.copy()}
    return df

def compute_indicators(df):
    df["ema20"] = df["close"].ewm(span=20, adjust=False).mean()
    df["ema50"] = df["close"].ewm(span=50, adjust=False).mean()
    df["ema200"] = df["close"].ewm(span=200, adjust=False).mean()
    df["sma50"] = df["close"].rolling(window=50).mean()
    df["sma200"] = df["close"].rolling(window=200).mean()
    df["psar"] = calculate_psar(df["high"].tolist(), df["low"].tolist(), df["close"].tolist())

    st_val, st_bull, atr_val = calculate_supertrend(df, period=10, multiplier=3.0)
    df["supertrend"] = st_val
    df["st_bull"] = st_bull
    df["atr"] = atr_val

    tp = (df["high"] + df["low"] + df["close"]) / 3.0
    vol = df["volume"].replace(0, 1.0)
    df["vwap"] = (tp * vol).rolling(window=20, min_periods=1).sum() / vol.rolling(window=20, min_periods=1).sum()

    sma20 = df["close"].rolling(window=20).mean()
    std20 = df["close"].rolling(window=20).std()
    df["bb_upper"] = sma20 + (2 * std20)
    df["bb_lower"] = sma20 - (2 * std20)

    delta = df["close"].diff()
    gain = (delta.where(delta > 0, 0)).ewm(alpha=1/14, adjust=False).mean()
    loss = (-delta.where(delta < 0, 0)).ewm(alpha=1/14, adjust=False).mean()
    rs = gain / loss.replace(0, 1e-10)
    df["rsi"] = 100 - (100 / (1 + rs))

    rsi_min = df["rsi"].rolling(14).min()
    rsi_max = df["rsi"].rolling(14).max()
    stoch_raw = ((df["rsi"] - rsi_min) / (rsi_max - rsi_min).replace(0, 1e-10)) * 100.0
    df["stoch_k"] = stoch_raw.rolling(3).mean()
    df["stoch_d"] = df["stoch_k"].rolling(3).mean()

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
        if fn == "ATR":
            period = int(args[0]) if args else 14
            tr = pd.concat([df["high"] - df["low"], (df["high"] - df["close"].shift(1)).abs(), (df["low"] - df["close"].shift(1)).abs()], axis=1).max(axis=1)
            return tr.ewm(alpha=1/period, adjust=False).mean()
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
        if fn == "SUPERTREND":
            return df["supertrend"]
        if fn == "VWAP":
            return df["vwap"]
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

def compute_custom_indicator_series(expr_str, df):
    cleaned = (
        expr_str.replace(" VE ", " and ")
        .replace(" VEYA ", " or ")
        .replace(" ve ", " and ")
        .replace(" veya ", " or ")
    )
    tree = ast.parse(cleaned, mode="eval")

    def get_var(name):
        n = name.lower()
        is_prev = False
        if n.startswith("prev_"):
            is_prev = True
            n = n[5:]
        if n in df.columns:
            s = df[n]
            return s.shift(1) if is_prev else s
        raise ValueError(f"Bilinmeyen değişken: {name}")

    def call_fn(func_name, args):
        fn = func_name.upper()
        if fn == "EMA":
            p = int(args[0]) if args else 20
            return df["close"].ewm(span=p, adjust=False).mean()
        if fn == "SMA":
            p = int(args[0]) if args else 20
            return df["close"].rolling(window=p).mean()
        if fn == "RSI":
            p = int(args[0]) if args else 14
            d = df["close"].diff()
            g = (d.where(d > 0, 0)).ewm(alpha=1/p, adjust=False).mean()
            l = (-d.where(d < 0, 0)).ewm(alpha=1/p, adjust=False).mean()
            return 100 - (100 / (1 + (g / l.replace(0, 1e-10))))
        if fn == "ATR":
            p = int(args[0]) if args else 14
            tr = pd.concat([df["high"] - df["low"], (df["high"] - df["close"].shift(1)).abs(), (df["low"] - df["close"].shift(1)).abs()], axis=1).max(axis=1)
            return tr.ewm(alpha=1/p, adjust=False).mean()
        if fn == "BB_UPPER":
            p = int(args[0]) if args else 20
            m = float(args[1]) if len(args) > 1 else 2.0
            return df["close"].rolling(window=p).mean() + m * df["close"].rolling(window=p).std()
        if fn == "BB_LOWER":
            p = int(args[0]) if args else 20
            m = float(args[1]) if len(args) > 1 else 2.0
            return df["close"].rolling(window=p).mean() - m * df["close"].rolling(window=p).std()
        if fn == "PSAR":
            return df["psar"]
        if fn == "SUPERTREND":
            return df["supertrend"]
        if fn == "VWAP":
            return df["vwap"]
        if fn == "MACD":
            return df["macd"]
        if fn == "MACD_SIGNAL":
            return df["macd_signal"]
        if fn == "PREV":
            s = args[0]
            b = int(args[1]) if len(args) > 1 else 1
            return s.shift(b) if isinstance(s, pd.Series) else s
        raise ValueError(f"Bilinmeyen fonksiyon: {func_name}")

    def _eval(node):
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant):
            return float(node.value)
        if isinstance(node, ast.Name):
            return get_var(node.id)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            return call_fn(node.func.id, [_eval(a) for a in node.args])
        if isinstance(node, ast.UnaryOp) and type(node.op) in SAFE_OPS:
            return SAFE_OPS[type(node.op)](_eval(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in SAFE_OPS:
            return SAFE_OPS[type(node.op)](_eval(node.left), _eval(node.right))
        raise ValueError("Geçersiz gösterge formülü")

    res = _eval(tree)
    if not isinstance(res, pd.Series):
        res = pd.Series([float(res)] * len(df), index=df.index)
    return res

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/bist_all")
def api_bist_all():
    force = request.args.get("force", "0") == "1"
    syms = fetch_live_bist_all(force=force)
    return jsonify({"symbols": syms, "count": len(syms)})

@app.route("/api/search")
def api_search():
    q = request.args.get("q", "").strip()
    if len(q) < 2:
        return jsonify([])

    results = []
    q_up = q.upper()

    local_catalog = [
        {"symbol": "XAUUSD", "name": "Ons Altın (USD)", "type": "EMTIA", "keys": ["XAU", "ALTIN", "GOLD", "ONS"]},
        {"symbol": "XAUTRYG", "name": "Gram Altın (TL) - Spot Hesaplama", "type": "EMTIA", "keys": ["XAU", "ALTIN", "GRAM"]},
        {"symbol": "XAGUSD", "name": "Ons Gümüş (USD)", "type": "EMTIA", "keys": ["XAG", "GÜMÜŞ", "GUMUS", "SILVER", "ONS"]},
        {"symbol": "XAGTRYG", "name": "Gram Gümüş (TL) - Spot Hesaplama", "type": "EMTIA", "keys": ["XAG", "GÜMÜŞ", "GUMUS", "GRAM"]},
        {"symbol": "XPTUSD", "name": "Ons Platin (USD)", "type": "EMTIA", "keys": ["XPT", "PLATİN", "PLATIN", "PLATINUM"]},
        {"symbol": "XPTTRYG", "name": "Gram Platin (TL) - Spot Hesaplama", "type": "EMTIA", "keys": ["XPT", "PLATİN", "PLATIN", "GRAM"]},
        {"symbol": "XPDUSD", "name": "Ons Paladyum (USD)", "type": "EMTIA", "keys": ["XPD", "PALADYUM", "PALLADIUM"]},
        {"symbol": "XPDTRYG", "name": "Gram Paladyum (TL) - Spot Hesaplama", "type": "EMTIA", "keys": ["XPD", "PALADYUM", "GRAM"]},
        {"symbol": "USDTRY", "name": "ABD Doları / Türk Lirası", "type": "DÖVİZ", "keys": ["USD", "DOLAR", "TRY", "KUR"]},
        {"symbol": "EURTRY", "name": "Euro / Türk Lirası", "type": "DÖVİZ", "keys": ["EUR", "EURO", "TRY", "KUR"]},
        {"symbol": "EURUSD", "name": "Euro / ABD Doları", "type": "DÖVİZ", "keys": ["EUR", "USD", "PARİTE"]},
        {"symbol": "GBPTRY", "name": "İngiliz Sterlini / Türk Lirası", "type": "DÖVİZ", "keys": ["GBP", "STERLİN", "STERLIN", "TRY"]},
        {"symbol": "HG=F", "name": "Bakır Vadeli (Copper Futures)", "type": "EMTIA", "keys": ["BAKIR", "COPPER", "HG"]},
        {"symbol": "BZ=F", "name": "Brent Ham Petrol", "type": "EMTIA", "keys": ["BRENT", "PETROL", "OIL"]},
        {"symbol": "CL=F", "name": "WTI Ham Petrol", "type": "EMTIA", "keys": ["WTI", "PETROL", "OIL"]},
        {"symbol": "NG=F", "name": "Doğalgaz (Natural Gas)", "type": "EMTIA", "keys": ["DOĞALGAZ", "DOGALGAZ", "GAS", "NG"]},
        {"symbol": "XU100.IS", "name": "BIST 100 Endeksi", "type": "ENDEKS", "keys": ["XU100", "BIST", "ENDEKS"]},
        {"symbol": "DX-Y.NYB", "name": "Dolar Endeksi (DXY)", "type": "ENDEKS", "keys": ["DXY", "DOLAR ENDEKSİ"]}
    ]

    for item in local_catalog:
        sym_match = (q_up in item["symbol"]) or (item["symbol"] in q_up)
        key_match = any((k in q_up) or (q_up in k) for k in item["keys"])
        if sym_match or key_match:
            results.append({"symbol": item["symbol"], "name": item["name"], "type": item["type"]})

    tr_to_en = {
        "BAKIR": "Copper", "PETROL": "Crude Oil", "BRENT": "Brent Crude",
        "DOĞALGAZ": "Natural Gas", "DOGALGAZ": "Natural Gas",
        "BUĞDAY": "Wheat", "BUGDAY": "Wheat", "MISIR": "Corn",
        "KAHVE": "Coffee", "PAMUK": "Cotton", "ŞEKER": "Sugar", "SEKER": "Sugar",
        "ALTIN": "Gold", "GÜMÜŞ": "Silver", "GUMUS": "Silver",
        "PLATİN": "Platinum", "PLATIN": "Platinum", "PALADYUM": "Palladium"
    }
    search_term = tr_to_en.get(q_up, q)

    try:
        res = YAHOO_SESSION.get(
            "https://query2.finance.yahoo.com/v1/finance/search",
            params={"q": search_term, "quotesCount": 12, "newsCount": 0},
            timeout=4
        ).json()
        for quote in res.get("quotes", []):
            sym = quote.get("symbol", "")
            qtype = quote.get("quoteType", "")
            name = quote.get("shortname") or quote.get("longname") or sym
            if not sym or qtype not in ["EQUITY", "FUTURE", "CURRENCY", "INDEX", "ETF", "COMMODITY"]:
                continue

            if sym.endswith(".IS"):
                clean_sym = sym.replace(".IS", "")
                badge = "BIST"
            elif qtype in ["FUTURE", "COMMODITY"]:
                clean_sym = sym
                badge = "EMTIA"
            elif qtype == "CURRENCY":
                clean_sym = sym.replace("=X", "")
                badge = "DÖVİZ"
            elif qtype == "INDEX":
                clean_sym = sym
                badge = "ENDEKS"
            else:
                clean_sym = sym
                badge = "BORSA"

            if not any(r["symbol"] == clean_sym for r in results):
                results.append({"symbol": clean_sym, "name": name, "type": badge})
    except Exception:
        pass

    crypto_popular = [
        ("BTCUSDT", "Bitcoin / Tether"), ("ETHUSDT", "Ethereum / Tether"),
        ("SOLUSDT", "Solana / Tether"), ("XRPUSDT", "Ripple / Tether"),
        ("AVAXUSDT", "Avalanche / Tether"), ("BNBUSDT", "BNB / Tether"),
        ("DOGEUSDT", "Dogecoin / Tether"), ("ADAUSDT", "Cardano / Tether")
    ]
    for c_sym, c_name in crypto_popular:
        if (q_up in c_sym or q_up in c_name.upper()) and not any(r["symbol"] == c_sym for r in results):
            results.append({"symbol": c_sym, "name": c_name, "type": "KRİPTO"})

    return jsonify(results[:15])

@app.route("/api/data")
def api_data():
    market = request.args.get("market", "")
    symbol = request.args.get("symbol", "BTCUSDT").strip()
    interval = request.args.get("interval", "1d")

    try:
        df = fetch_universal_df(symbol, market, interval, target_bars=1500)
        if df.empty or len(df) < 2:
            return jsonify({"error": "Yeterli mum verisi bulunamadi"}), 404

        df = compute_indicators(df)

        def to_series(col, digits=4):
            return [{"time": int(r.time), "value": round(getattr(r, col), digits)} for r in df.itertuples() if pd.notna(getattr(r, col))]

        supertrend_series = []
        for r in df.itertuples():
            if pd.notna(r.supertrend):
                supertrend_series.append({
                    "time": int(r.time),
                    "value": round(r.supertrend, 4),
                    "color": "#26a69a" if r.st_bull else "#ef5350"
                })

        candles = df[["time", "open", "high", "low", "close"]].to_dict(orient="records")
        volume_series = [
            {
                "time": int(r.time),
                "value": float(r.volume),
                "color": "rgba(38, 166, 154, 0.45)" if r.close >= r.open else "rgba(239, 83, 80, 0.45)"
            }
            for r in df.itertuples() if pd.notna(r.volume)
        ]
        macd_hist = [
            {"time": int(r.time), "value": round(r.macd_hist, 4), "color": "#26a69a" if r.macd_hist >= 0 else "#ef5350"}
            for r in df.itertuples() if pd.notna(r.macd_hist)
        ]

        return jsonify({
            "candles": candles,
            "volume": volume_series,
            "ema20": to_series("ema20"),
            "ema50": to_series("ema50"),
            "ema200": to_series("ema200"),
            "sma50": to_series("sma50"),
            "sma200": to_series("sma200"),
            "vwap": to_series("vwap"),
            "supertrend": supertrend_series,
            "psar": to_series("psar"),
            "bb_upper": to_series("bb_upper"),
            "bb_lower": to_series("bb_lower"),
            "rsi": to_series("rsi", 2),
            "stoch_k": to_series("stoch_k", 2),
            "stoch_d": to_series("stoch_d", 2),
            "atr": to_series("atr", 4),
            "macd": to_series("macd"),
            "macd_signal": to_series("macd_signal"),
            "macd_hist": macd_hist,
            "count": len(candles)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

def evaluate_symbol(item, interval, strategy, custom_formula=""):
    market = item.get("market", "")
    symbol = item.get("symbol", "").upper().strip()
    if not symbol:
        return None
    try:
        df = fetch_universal_df(symbol, market, interval, target_bars=250)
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
        elif strategy == "supertrend_buy":
            if bool(curr["st_bull"]):
                fresh = not bool(prev["st_bull"])
                matched = True
                note = "Yeni SuperTrend AL!" if fresh else f"SuperTrend Destek: {round(curr['supertrend'], 2)}"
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
                "market": market or "VARLIK",
                "symbol": symbol,
                "price": price,
                "change": change_pct,
                "rsi": rsi_val,
                "note": note
            }
    except Exception:
        return None
    return None

    def fast_scan_bist_via_tv(symbols_set, interval, strategy):
    tf_map = {"15m": "|15", "1h": "|60", "4h": "|240", "1d": "", "1wk": "|1W"}
    tf = tf_map.get(interval, "")

    cols = [
        "name",
        f"close{tf}",
        f"change{tf}",
        f"RSI{tf}",
        f"EMA20{tf}",
        f"EMA50{tf}",
        f"P.SAR{tf}",
        f"MACD.macd{tf}",
        f"MACD.signal{tf}",
        f"BB.lower{tf}"
    ]

    try:
        res = requests.post(
            "https://scanner.tradingview.com/turkey/scan",
            json={
                "filter": [{"left": "type", "operation": "in_range", "right": ["stock", "dr"]}],
                "options": {"lang": "tr"},
                "symbols": {"query": {"types": []}, "tickers": []},
                "columns": cols,
                "range": [0, 1000]
            },
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=10
        ).json()
    except Exception:
        return None

    rows = res.get("data", [])
    if not rows:
        return None

    matched_list = []
    for r in rows:
        full_s = r.get("s", "")
        if ":" not in full_s:
            continue
        exch, sym = full_s.split(":", 1)
        sym = sym.upper()
        if exch != "BIST" or (symbols_set and sym not in symbols_set):
            continue

        d = r.get("d", [])
        if len(d) < 10 or d[1] is None:
            continue

        close_val = float(d[1])
        chg_val = round(float(d[2] or 0), 2)
        rsi_val = round(float(d[3]), 1) if d[3] is not None else 50.0
        ema20 = d[4]
        ema50 = d[5]
        psar = d[6]
        macd_v = d[7]
        macd_s = d[8]
        bb_low = d[9]

        matched = False
        note = ""

        if strategy == "all":
            matched = True
            note = f"RSI: {rsi_val}"
        elif strategy == "psar_buy" and psar is not None and close_val > float(psar):
            matched = True
            note = f"PSAR Destek: {round(float(psar), 2)}"
        elif strategy == "ema_bull" and ema20 is not None and ema50 is not None:
            if float(ema20) > float(ema50) and close_val > float(ema20):
                matched = True
                note = f"EMA20 > EMA50 | RSI: {rsi_val}"
        elif strategy == "ema_cross_up" and ema20 is not None and ema50 is not None:
            if float(ema20) > float(ema50) and abs(float(ema20) - float(ema50)) / close_val < 0.015:
                matched = True
                note = f"EMA 20/50 Yükseliş Bölgesi | RSI: {rsi_val}"
        elif strategy == "rsi_oversold" and rsi_val < 35:
            matched = True
            note = f"Düşük RSI: {rsi_val}"
        elif strategy == "rsi_overbought" and rsi_val > 70:
            matched = True
            note = f"Yüksek RSI: {rsi_val}"
        elif strategy == "macd_bull" and macd_v is not None and macd_s is not None:
            if float(macd_v) > float(macd_s):
                matched = True
                note = f"MACD Pozitif | RSI: {rsi_val}"
        elif strategy == "bb_lower" and bb_low is not None:
            if close_val <= float(bb_low) * 1.015:
                matched = True
                note = f"BB Alt Bant Yakını ({round(float(bb_low), 2)})"

        if matched:
            matched_list.append({
                "market": "BIST",
                "symbol": sym,
                "price": round(close_val, 4),
                "change": chg_val,
                "rsi": rsi_val,
                "note": note
            })

    return matched_list

def evaluate_symbol(item, interval, strategy, custom_formula=""):
    market = item.get("market", "")
    symbol = item.get("symbol", "").upper().strip()
    if not symbol:
        return None
    try:
        df = fetch_universal_df(symbol, market, interval, target_bars=250)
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
        elif strategy == "supertrend_buy":
            if bool(curr["st_bull"]):
                fresh = not bool(prev["st_bull"])
                matched = True
                note = "Yeni SuperTrend AL!" if fresh else f"SuperTrend Destek: {round(curr['supertrend'], 2)}"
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
                "market": market or "VARLIK",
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

    # Hazır stratejilerde BIST hisselerini tek HTTP isteğiyle saniyede tara
    bist_all_set = set(fetch_live_bist_all())
    tv_supported = {"all", "psar_buy", "ema_bull", "ema_cross_up", "rsi_oversold", "rsi_overbought", "macd_bull", "bb_lower"}

    bist_targets = []
    other_targets = []
    for it in items:
        s = it.get("symbol", "").upper().strip()
        if not s:
            continue
        if s in bist_all_set and strategy in tv_supported:
            bist_targets.append(s)
        else:
            other_targets.append(it)

    results = []

    if bist_targets:
        tv_res = fast_scan_bist_via_tv(set(bist_targets), interval, strategy)
        if tv_res is not None:
            results.extend(tv_res)
        else:
            # TradingView erişilemezse diğer havuza aktar
            other_targets.extend([{"symbol": s} for s in bist_targets])

    if other_targets:
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = [executor.submit(evaluate_symbol, item, interval, strategy, custom_formula) for item in other_targets]
            for future in as_completed(futures):
                try:
                    res = future.result()
                    if res:
                        results.append(res)
                except Exception:
                    continue

    results.sort(key=lambda x: x["change"], reverse=True)
    return jsonify({"results": results})

@app.route("/api/custom_indicator_eval", methods=["POST"])
def api_custom_indicator_eval():
    body = request.get_json() or {}
    symbol = body.get("symbol", "BTCUSDT").strip()
    interval = body.get("interval", "1d")
    formula = body.get("formula", "").strip()
    if not formula:
        return jsonify({"error": "Formül boş olamaz"}), 400
    try:
        df = fetch_universal_df(symbol, "", interval, target_bars=1500)
        df = compute_indicators(df)
        series = compute_custom_indicator_series(formula, df)
        points = [
            {"time": int(df["time"].iloc[i]), "value": round(float(series.iloc[i]), 4)}
            for i in range(len(df)) if pd.notna(series.iloc[i])
        ]
        return jsonify({"points": points})
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route("/api/custom_indicators", methods=["GET", "POST"])
def handle_custom_indicators():
    if not GSHEET_URL:
        return jsonify([]) if request.method == "GET" else jsonify({"status": "no_url"})
    try:
        if request.method == "GET":
            res = requests.get(GSHEET_URL, params={"key": "CUSTOM_INDICATORS"}, timeout=8)
            data = res.json()
            return jsonify(data if isinstance(data, list) else [])
        else:
            payload = request.get_json()
            requests.post(GSHEET_URL, json={"key": "CUSTOM_INDICATORS", "drawings": payload.get("indicators", [])}, timeout=8)
            return jsonify({"status": "ok"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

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
            res = requests.get(GSHEET_URL, params={"key": "CUSTOM_FORMULAS"}, timeout=8)
            data = res.json()
            return jsonify(data if isinstance(data, list) and len(data) > 0 else default_formulas)
        else:
            payload = request.get_json()
            requests.post(GSHEET_URL, json={"key": "CUSTOM_FORMULAS", "drawings": payload.get("formulas", [])}, timeout=8)
            return jsonify({"status": "ok"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/alerts", methods=["GET", "POST"])
def handle_alerts():
    if not GSHEET_URL:
        return jsonify([]) if request.method == "GET" else jsonify({"status": "no_url"})
    try:
        if request.method == "GET":
            res = requests.get(GSHEET_URL, params={"key": "ALERTS_V1"}, timeout=8)
            data = res.json()
            return jsonify(data if isinstance(data, list) else [])
        else:
            payload = request.get_json()
            requests.post(GSHEET_URL, json={"key": "ALERTS_V1", "drawings": payload.get("alerts", [])}, timeout=8)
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
            res = requests.get(GSHEET_URL, params={"key": key}, timeout=8)
            return jsonify(res.json())
        else:
            payload = request.get_json()
            res = requests.post(GSHEET_URL, json=payload, timeout=8)
            return jsonify(res.json())
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/watchlist", methods=["GET", "POST"])
def handle_watchlist():
    bist_syms = fetch_live_bist_all()
    bist_items = [{"symbol": s} for s in bist_syms]

    default_lists = {
        "Genel Liste": [
            {"symbol": "BTCUSDT"},
            {"symbol": "THYAO"},
            {"symbol": "XAUTRYG"},
            {"symbol": "XAGTRYG"}
        ],
        "BIST Tüm": bist_items
    }
    if not GSHEET_URL:
        return jsonify(default_lists) if request.method == "GET" else jsonify({"status": "no_url"})
    try:
        if request.method == "GET":
            res = requests.get(GSHEET_URL, params={"key": "WATCHLISTS_V2"}, timeout=8)
            data = res.json()
            if isinstance(data, dict) and len(data) > 0:
                if bist_items:
                    data["BIST Tüm"] = bist_items
                return jsonify(data)
            return jsonify(default_lists)
        else:
            payload = request.get_json()
            lists_to_save = dict(payload.get("lists", {}))
            if "BIST Tüm" in lists_to_save and len(lists_to_save["BIST Tüm"]) > 100:
                del lists_to_save["BIST Tüm"]
            requests.post(GSHEET_URL, json={"key": "WATCHLISTS_V2", "drawings": lists_to_save}, timeout=8)
            return jsonify({"status": "ok"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
