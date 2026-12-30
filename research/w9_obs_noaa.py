"""Station readings for the older period, from NOAA because the usual server was down. They're the same airport
reports, and we compare them with obs_main wherever we have both."""
import warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
ID = dict(NY="00094728", PHIL="00013739", AUS="00013904", MIA="00012839", LAX="00023174", CHI="00014819", DEN="00003017", DAL="00003927", HOU="00012918")
ST = dict(NY="NYC", PHIL="PHL", AUS="AUS", MIA="MIA", LAX="LAX", CHI="MDW", DEN="DEN", DAL="DFW", HOU="HOU")


def one(a):
    c, y = a; d = pd.read_csv(f"data/wx/noaa/{ID[c]}_{y}.psv", sep="|", usecols=["DATE", "temperature", "REM"], low_memory=False)
    rem = d.REM.fillna(""); rm = rem.str.partition("RMK")[2]; f = d.temperature * 9 / 5 + 32; tenth = rm.str.contains(r"(?:^|\s)T[01]\d{3}[01]\d{3}")
    o = pd.DataFrame(dict(station=ST[c], valid=d.DATE.str[:16].str.replace("T", " "), tmpf=np.where(tenth, f.round(), f.round(2)), report=rem.str.contains(rf"K{ST[c]} \d{{6}}Z") & ~rem.str.startswith("SYN") & ~((c == "NY") & (d.DATE.str[14:16] != "51"))))
    for col, k in (("max_tmpf_6hr", 1), ("min_tmpf_6hr", 2)):
        g = rm.str.extract(rf"(?:^|\s){k}([01])(\d{{3}})(?=\s|$|=)"); o[col] = (g[1].astype(float) / 10 * g[0].map({"0": 1, "1": -1}) * 9 / 5 + 32).round()
    return o.assign(city=c)


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as ex: n = pd.concat(ex.map(one, [(c, y) for c in ID for y in (2024, 2025)]), ignore_index=True).drop_duplicates()
    print("rows without a raw report", int((~n.report).sum()), "of", len(n)); m = pd.read_parquet("data/wx/obs_main.parquet")
    n = n[n.report]                                      # real airport reports only (just the hourly ones for New York), same as the training file
    lo, hi = "2025-10-30 00:00", "2025-12-31 23:00"; A = m[m.valid.between(lo, hi)]; B = n[n.valid.between(lo, hi)]; R = []
    for c in ID:
        a, b = (z[z.city == c].dropna(subset=["tmpf"]).drop_duplicates("valid") for z in (A, B)); x = a.merge(b, on="valid", how="outer", suffixes=("", "_n"), indicator=True); k = x[x._merge == "both"]; q = dict(city=c, old=len(a), new=len(b), only_old=(x._merge == "left_only").sum(), only_new=(x._merge == "right_only").sum(), temp_same=((k.tmpf - k.tmpf_n).abs() < .11).mean().round(4), max_diff=(k.tmpf - k.tmpf_n).abs().max())
        for s in ("max", "min"): u, v = k[f"{s}_tmpf_6hr"], k[f"{s}_tmpf_6hr_n"]; q[s + "6_old"], q[s + "6_new"], q[s + "6_same"] = u.notna().sum(), v.notna().sum(), (u == v).sum()
        R.append(q)
    print(pd.DataFrame(R).to_string(index=False))
    o = n[n.valid.between("2024-09-29 00:00", "2025-11-02 00:00")].drop(columns="report").sort_values(["city", "valid"]).reset_index(drop=True); o.to_parquet("data/wx/obs_older.parquet")
    o["v"] = pd.to_datetime(o.valid); z = o.dropna(subset=["tmpf"]); g = z.groupby("city").v.diff().dt.total_seconds() / 3600
    print("older", o.groupby("city").size().to_dict()); print("gaps over 3h", (g > 3).groupby(z.city).sum().to_dict(), "longest h", g.groupby(z.city).max().round(1).to_dict()); print("6h highs per city", o.groupby("city").max_tmpf_6hr.count().to_dict())
