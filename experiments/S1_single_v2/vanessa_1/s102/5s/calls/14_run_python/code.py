import json
import re

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def load_data(path, typed=True):
    """Load a CSV; text columns whose values are all ISO timestamps become datetime64."""
    data = pd.read_csv(path, low_memory=False)
    if typed:
        for col in data.columns:
            text = data[col].dropna()
            if len(text) and text.map(lambda v: isinstance(v, str)).all() \
                    and text.str.match(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}").all():
                data[col] = pd.to_datetime(data[col], format="ISO8601")
    return data


class Years(dict):
    """{year: value}; results["x"][2024] and results["x"]["2024"] both work."""

    def __missing__(self, key):
        if isinstance(key, str):
            raise KeyError(key)
        return self[str(key)]

    def get(self, key, default=None):
        return dict.get(self, str(key), default)

    def __contains__(self, key):
        return dict.__contains__(self, str(key))


def _plain_result(o):
    return o.to_dict() if isinstance(o, (pd.Series, pd.DataFrame)) else o.tolist() if hasattr(o, "tolist") else str(o)


def rank_correlation(x, y):
    """Spearman rank correlation of two numeric columns; rows with a missing value are left out."""
    both = pd.DataFrame({"x": np.asarray(x, dtype=float), "y": np.asarray(y, dtype=float)}).dropna()
    return float(both["x"].corr(both["y"], method="spearman"))


def report(name, value):
    """Reports a computed value: number, Series or DataFrame. Tables also get their largest and smallest entry."""
    def text(v):
        if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, float, np.number)):
            return str(v)
        return f"{v:,.0f}".replace(",", "") if abs(v) >= 1000 or float(v).is_integer() else f"{v:.4g}"

    if isinstance(value, dict):
        value = pd.Series(value)
    if isinstance(value, pd.DataFrame):
        labels = [c for c in value.columns if not pd.api.types.is_numeric_dtype(value[c]) or value[c].dtype == bool]
        if labels and isinstance(value.index, pd.RangeIndex) and value[labels[0]].is_unique:
            value = value.set_index(labels[0])  # the group names after reset_index()
        value = value.select_dtypes("number")
        if value.shape[1] > 6:
            print(f"{name}: table with {len(value)} rows and {value.shape[1]} columns, too large to report")
            return
        for col in value.columns:
            report(f"{name}, {col}" if value.shape[1] > 1 else name, value[col])
    elif isinstance(value, pd.Series):
        if not pd.api.types.is_numeric_dtype(value) or value.dropna().empty:
            return
        if value.name in DATA.columns and len(value) > 1 and value.index.isin(DATA.index).all() \
                and (DATA.loc[value.index, value.name].to_numpy() == value.to_numpy()).mean() > 0.9:
            return                              # rows of the data as they are, nothing computed
        shown = value if len(value) <= 15 else value.head(0)
        print(f"{name} ({len(value)} entries):" + "".join(f"\n  {text(i)}: {text(v)}" for i, v in shown.items()))
        if len({str(i).lower() for i in value.index} & {"count", "mean", "std", "min", "max", "median", "25%", "50%", "75%"}) >= 2:
            return                              # describe(): its entries are different measures, not groups to compare
        if len(value) > 2 and value.dtype != bool:
            print(f"  largest: {text(value.idxmax())} ({text(value.max())}), smallest: {text(value.idxmin())} ({text(value.min())})")
        if 2 <= len(value) <= 8 and value.min() > 0:
            ratio = value.max() / value.min()
            print(f"  the largest is {ratio:.3g} times the smallest: "
                  + ("hardly any difference" if ratio < 1.05 else "a small difference" if ratio < 1.5 else "a moderate difference" if ratio < 2 else "a large difference"))
    elif isinstance(value, (int, float, np.number, np.bool_)):
        size = abs(value)
        meaning = "" if "corr" not in name.lower() or not size <= 1 else (
            " (no relationship)" if size < 0.1 else " (weak relationship)" if size < 0.3 else
            " (moderate relationship)" if size < 0.6 else " (strong relationship)")
        print(f"{name}: {text(value)}{meaning}")


def _show_new(space, old):
    """Nothing was reported: shows the small tables and numbers this cell has computed."""
    new = [(k, v) for k, v in space.items() if not k.startswith("_") and k not in ("df", "results") and old.get(k) != id(v)]
    tables = [(k, v) for k, v in new if isinstance(v, (pd.Series, pd.DataFrame)) and 1 < len(v) <= 30]
    numbers = [(k, v) for k, v in new if isinstance(v, (int, float, np.number)) and not isinstance(v, bool)]
    for k, v in tables[-3:] + numbers[-6:]:
        report(k.replace("_", " "), v)


DATA = load_data("/data/stix_flarelist.csv", typed=True)
results = {}


# ---- Count the flares per calendar month (by `start_UTC`) and find the busiest month.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
results["flares_per_month"] = df.groupby(df["start_UTC"].dt.to_period("M"))["start_UTC"].count().to_dict()
results["n_months"] = len(results["flares_per_month"])
results["busiest_month"] = max(results["flares_per_month"], key=results["flares_per_month"].get)
results["busiest_month_count"] = results["flares_per_month"][results["busiest_month"]]
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Count all flares and the strong flares per calendar year, for every year in the data.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
results["flares_per_year"] = df.groupby(df["start_UTC"].dt.year)["start_UTC"].count().to_dict()
results["n_strong"] = df[df["goes_estimated_mean_class"].str.startswith(("M", "X"))]["goes_estimated_mean_class"].count()
results["pct_strong_per_year"] = {}
for year in df["start_UTC"].dt.year.unique():
    year_data = df[df["start_UTC"].dt.year == year]
    total_flares = len(year_data)
    strong_flares = year_data[year_data["goes_estimated_mean_class"].str.startswith(("M", "X"))].shape[0]
    results["pct_strong_per_year"][year] = strong_flares / total_flares * 100 if total_flares > 0 else 0
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Decide from results["pct_strong_per_year"] whether the share of strong flares rises from each year t
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
results["strong_share_increasing"] = all(
    results["pct_strong_per_year"][year1] < results["pct_strong_per_year"][year2]
    for year1, year2 in zip(
        ["2021", "2022", "2023", "2024"],
        ["2022", "2023", "2024", "2025"]
    )
)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a line plot of the Series `monthly` (index: month as text, values: number of flares) with a tic
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
monthly = pd.Series(results['flares_per_month'])
monthly.index = pd.to_datetime(monthly.index)
plt.figure(figsize=(12, 6))
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', color='b')
plt.title('Monthly Flare Count from February 2021 to February 2026')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.tight_layout()
plt.gca().xaxis.set_major_locator(plt.MaxNLocator(nbins=10))
plt.savefig("/outputs/monthly_flare_trend.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a bar plot of the Series `share` (index: year as text, values: percent of strong flares) for al
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
share = pd.Series(results['pct_strong_per_year'])
plt.figure(figsize=(10, 6))
plt.bar(share.index, share.values, color='skyblue', edgecolor='navy', linewidth=1.2)
plt.title('Share of Strong Flares by Year')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.ylim(0, 100)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/share_of_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine the relationship between the 4-10 keV and 10-15 keV X-ray bands to assess how flare intensit
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
log_4_10 = np.log10(df["4-10 keV"])
log_10_15 = np.log10(df["10-15 keV"])

log_data = pd.DataFrame({
    "log_4_10_keV": log_4_10,
    "log_10_15_keV": log_10_15
})

plt.figure(figsize=(12, 8))
plt.hist2d(log_data["log_4_10_keV"], log_data["log_10_15_keV"], bins=50, cmap='Blues')
plt.colorbar(label='Frequency')
plt.title('Logarithmic Distribution of 4-10 keV vs 10-15 keV X-Ray Counts')
plt.xlabel('Log(4-10 keV Counts)')
plt.ylabel('Log(10-15 keV Counts)')
plt.grid(axis='x', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/x_ray_band_correlation.png")
plt.close()

report("log_4_10_keV_min_q1_median_q3_max", 
       pd.Series([
           log_data["log_4_10_keV"].min(),
           log_data["log_4_10_keV"].quantile(0.25),
           log_data["log_4_10_keV"].median(),
           log_data["log_4_10_keV"].quantile(0.75),
           log_data["log_4_10_keV"].max()
       ]))
report("log_10_15_keV_min_q1_median_q3_max", 
       pd.Series([
           log_data["log_10_15_keV"].min(),
           log_data["log_10_15_keV"].quantile(0.25),
           log_data["log_10_15_keV"].median(),
           log_data["log_10_15_keV"].quantile(0.75),
           log_data["log_10_15_keV"].max()
       ]))
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Determine whether the estimated GOES class of flares varies with Solar Orbiter's distance from the S
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
flux = df["goes_estimated_mean_flux"]
distance = df["solo_position_AU_distance"]

# Create quartiles for distance
distance_quartiles = pd.qcut(distance, q=4, labels=False, duplicates='drop')

# Group by quartile and compute median flux
median_flux_by_quartile = flux.groupby(distance_quartiles).median()

# Compute rank correlation
rank_corr = rank_correlation(flux, distance)

# Report results
report("median_flux_by_distance_quartile", median_flux_by_quartile)
report("rank_correlation_flux_distance", rank_corr)

# Scatter plot with log scale on the y-axis
plt.figure(figsize=(12, 8))
plt.scatter(distance, flux, alpha=0.3, s=10, color='blue')
plt.yscale('log')
plt.title('GOES Estimated Flux vs Solar Orbiter Distance from Sun')
plt.xlabel('Solar Orbiter Distance (AU)')
plt.ylabel('GOES Estimated Flux (log scale)')
plt.grid(True, which="both", linestyle="--", alpha=0.3)
plt.tight_layout()
plt.savefig("/outputs/flux_vs_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine whether flares occurring at specific heliographic longitudes (e.g., near active regions) are
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
valid_data = df[df["hgs_lon"].notna()]

flux = valid_data["goes_estimated_mean_flux"]
hgs_lon = valid_data["hgs_lon"]

# Create quartiles for heliographic longitude
hgs_quartiles = pd.qcut(hgs_lon, q=4, labels=False, duplicates='drop')

# Group by quartile and compute median flux
median_flux_by_quartile = flux.groupby(hgs_quartiles).median()

# Compute rank correlation
rank_corr = rank_correlation(flux, hgs_lon)

# Report results
report("median_flux_by_hgs_lon_quartile", median_flux_by_quartile)
report("rank_correlation_flux_hgs_lon", rank_corr)

# Scatter plot with log scale on the y-axis
plt.figure(figsize=(12, 8))
plt.scatter(hgs_lon, flux, alpha=0.3, s=10, color='blue')
plt.yscale('log')
plt.title('GOES Estimated Flux vs Heliographic Longitude')
plt.xlabel('Heliographic Longitude (degrees)')
plt.ylabel('GOES Estimated Flux (log scale)')
plt.grid(True, which="both", linestyle="--", alpha=0.3)
plt.tight_layout()
plt.savefig("/outputs/flux_vs_hgs_lon.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
