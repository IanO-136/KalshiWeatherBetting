"""Downloads the free weather data. Args: START END TAG [forecast obs pub]"""
import sys, io, re, time; sys.path.insert(0, "src")
from concurrent.futures import ThreadPoolExecutor
import pandas as pd, requests
from weather.config import DATA_DIR
from weather.store import write_parquet
ST = dict(NY="NYC", PHIL="PHL", AUS="AUS", MIA="MIA", LAX="LAX", CHI="MDW", DEN="DEN", DAL="DFW", HOU="HOU"); IEM = "https://mesonet.agron.iastate.edu/cgi-bin/request/"
a, b, tag = pd.Timestamp(sys.argv[1]), pd.Timestamp(sys.argv[2]), sys.argv[3]; what = sys.argv[4:]


S = requests.Session(); S.headers['User-Agent'] = 'research-client/0.1'


def get(u, q):
    for i in range(7):
        try:
            r = S.get(u, params=q, timeout=90)
            if r.status_code == 200: return r.text
            print("HTTP", r.status_code, r.text[:80].replace("\n", " "), flush=True)
        except requests.RequestException as e: print("retry", type(e).__name__, flush=True)
        time.sleep(min(60, 5 * 2 ** i))
    raise RuntimeError(u)


mon = list(pd.date_range(a.replace(day=1), b, freq="MS")); per = [(max(a, m), min(b, m + pd.offsets.MonthBegin(1))) for m in mon]


def fc(j):
    c, (s, e) = j; t = get(IEM + "mos.py", dict(station="K" + ST[c], model="NBS", sts=f"{s:%Y-%m-%dT%H:%MZ}", ets=f"{e:%Y-%m-%dT%H:%MZ}", format="csv"))
    d = pd.read_csv(io.StringIO(t), low_memory=False); return d[["runtime", "ftime", "tmp", "tsd", "txn", "xnd"]].assign(city=c)


def ob(j):
    c, (s, e) = j; t = get(IEM + "asos.py", [("station", ST[c]), ("data", "tmpf"), ("data", "metar"), ("sts", f"{s:%Y-%m-%dT%H:%MZ}"), ("ets", f"{e:%Y-%m-%dT%H:%MZ}"), ("tz", "UTC"), ("format", "onlycomma"), ("missing", "empty"), ("trace", "empty"), ("report_type", 3), ("report_type", 4)])
    d = pd.read_csv(io.StringIO(t)); rm = d.metar.fillna("").str.partition("RMK")[2]      # in the remarks, 1sTTT is the 6-hour high and 2sTTT the 6-hour low, in tenths of a degree C
    for col, k in (("max_tmpf_6hr", 1), ("min_tmpf_6hr", 2)):
        g = rm.str.extract(rf"(?:^|\s){k}([01])(\d{{3}})(?=\s|$|=)"); d[col] = (g[1].astype(float) / 10 * g[0].map({"0": 1, "1": -1}) * 9 / 5 + 32).round()
    return d.drop(columns="metar").assign(city=c)


def pb(r):
    t = get("https://noaa-nbm-grib2-pds.s3.amazonaws.com/", {"list-type": 2, "prefix": f"blend.{r:%Y%m%d}/{r:%H}/text/blend_nbstx", "max-keys": 5}); m = re.search(r"<LastModified>(.*?)</LastModified>", t)
    return dict(runtime=r, pub=pd.Timestamp(m[1]) if m else pd.NaT)


J = [(c, (a, b)) for c in ST]; t0 = time.time()
for name, fn in (("forecast", fc), ("obs", ob)):
    if name in what:
        out = []
        for c, p in J:                                   # one at a time, since it's a free university server and we don't want to hammer it
            f = DATA_DIR / f"wx/parts/{name}_{c}_{p[0]:%Y%m%d}_{p[1]:%Y%m%d}.parquet"
            if not f.exists(): write_parquet(fn((c, p)), f); time.sleep(3)
            out.append(pd.read_parquet(f))
        d = pd.concat(out, ignore_index=True).drop_duplicates()
        write_parquet(d, DATA_DIR / f"wx/{name}_{tag}.parquet"); print(name, len(d), d.groupby("city").size().to_dict(), f"{time.time()-t0:.0f}s", flush=True)
if "pub" in what:
    runs = sorted(pd.to_datetime(pd.read_parquet(DATA_DIR / f"wx/forecast_{tag}.parquet", columns=["runtime"]).runtime.unique()))
    with ThreadPoolExecutor(16) as ex: d = pd.DataFrame(ex.map(pb, runs))
    write_parquet(d, DATA_DIR / f"wx/pub_{tag}.parquet"); lag = (d["pub"] - d.runtime.dt.tz_localize("UTC")).dt.total_seconds() / 60
    print("runs", len(d), "missing", int(d["pub"].isna().sum()), "lag minutes", lag.describe(percentiles=[.05, .5, .95, .99]).round(0).to_dict()); print(d.runtime.dt.hour.value_counts().to_dict())
