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
    strong_flares = len(year_data[year_data["goes_estimated_mean_class"].str.startswith(("M", "X"))])
    results["pct_strong_per_year"][year] = strong_flares / total_flares * 100 if total_flares > 0 else 0
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Decide from results["pct_strong_per_year"] whether the share of strong flares rises from each year t
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
results["strong_share_increasing"] = True
years = list(results["pct_strong_per_year"].keys())
pct_values = list(results["pct_strong_per_year"].values())
for i in range(1, len(pct_values)):
    if pct_values[i] <= pct_values[i-1]:
        results["strong_share_increasing"] = False
        break
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a line plot of the Series `monthly` (index: month as text, values: number of flares) with a tic
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
monthly = pd.Series(results['flares_per_month'])
monthly.plot(kind='line', marker='o', figsize=(12, 6), title='Monthly Flare Count from February 2021 to February 2026', ylabel='Number of Flares', xlabel='Month')
plt.xticks(rotation=45, fontsize=10)
plt.tight_layout()
plt.savefig("/outputs/monthly_flare_trend.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a bar plot of the Series `share` (index: year as text, values: percent of strong flares) for al
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
share = pd.Series(results['pct_strong_per_year'])
share.plot(kind='bar', figsize=(12, 6), title='Share of Strong Flares by Year', xlabel='Year', ylabel='Percentage of Strong Flares', color='skyblue')
plt.xticks(rotation=0, fontsize=10)
plt.tight_layout()
plt.savefig("/outputs/share_of_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine the relationship between the 4-10 keV and 10-15 keV X-ray bands to assess how energy distrib
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
log_4_10_kev = np.log10(df["4-10 keV"])
log_10_15_kev = np.log10(df["10-15 keV"])

# Create histogram plot for logarithmic values
plt.figure(figsize=(12, 6))
plt.hist(log_4_10_kev, bins=50, alpha=0.7, label='4-10 keV (log10)', color='skyblue', density=True)
plt.hist(log_10_15_kev, bins=50, alpha=0.7, label='10-15 keV (log10)', color='lightcoral', density=True)
plt.title('Logarithmic Distribution of 4-10 keV and 10-15 keV X-Ray Bands')
plt.xlabel('Log10(X-ray Counts)')
plt.ylabel('Frequency Density')
plt.legend()
plt.grid(True, alpha=0.3)
plt.savefig("/outputs/log_energy_distribution_histo.png")
plt.close()

log_4_10_kev_vals = {
    "count": len(log_4_10_kev),
    "min": log_4_10_kev.min(),
    "q1": np.percentile(log_4_10_kev, 25),
    "median": np.median(log_4_10_kev),
    "q3": np.percentile(log_4_10_kev, 75),
    "max": log_4_10_kev.max()
}

log_10_15_kev_vals = {
    "count": len(log_10_15_kev),
    "min": log_10_15_kev.min(),
    "q1": np.percentile(log_10_15_kev, 25),
    "median": np.median(log_10_15_kev),
    "q3": np.percentile(log_10_15_kev, 75),
    "max": log_10_15_kev.max()
}

report("Logarithmic Distribution of 4-10 keV and 10-15 keV Bands", {"4-10 keV": log_4_10_kev_vals, "10-15 keV": log_10_15_kev_vals})
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Determine whether the distance of Solar Orbiter from the Sun correlates with the strength of flares 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
plt.figure(figsize=(10, 6))
plt.scatter(df["solo_position_AU_distance"], df["goes_estimated_mean_flux"], alpha=0.5, s=1, label="Flare Flux vs. Distance")
plt.xscale("log")
plt.yscale("log")
plt.title("Flare Flux vs. Solar Orbiter Distance (Log-Log Scale)")
plt.xlabel("Solar Orbiter Distance (AU)")
plt.ylabel("GOES-Equivalent Flux (W/m²)")
plt.grid(True, which="both", linestyle="--", alpha=0.5)
plt.tight_layout()
plt.savefig("/outputs/flare_flux_vs_distance.png")
plt.close()

correlation = rank_correlation(df["solo_position_AU_distance"], df["goes_estimated_mean_flux"])
median_flux_groups = df.groupby(pd.qcut(df["solo_position_AU_distance"], q=4, duplicates='drop'))["goes_estimated_mean_flux"].median()

report("Rank Correlation Between Solar Orbiter Distance and Flare Flux", correlation)
report("Median Flare Flux by Solar Orbiter Distance Quartile", median_flux_groups)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Determine whether flares occurring at specific heliographic longitudes are more likely to be strong,
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
strong_flares = df[df["goes_estimated_mean_class"].str.startswith(("M", "X"))]
other_flares = df[~df["goes_estimated_mean_class"].str.startswith(("M", "X"))]

strong_counts = strong_flares["hgs_lon"].count()
other_counts = other_flares["hgs_lon"].count()

strong_median = strong_flares["hgs_lon"].median()
other_median = other_flares["hgs_lon"].median()

report("Count and Median Heliographic Longitude by Flare Strength Group", {
    "strong": {"count": strong_counts, "median": strong_median},
    "other": {"count": other_counts, "median": other_median}
})

plt.figure(figsize=(12, 6))
plt.bar(["Strong Flares", "Other Flares"], [strong_counts, other_counts], color=["skyblue", "lightcoral"], alpha=0.8, edgecolor="black", label="Number of Flares")
plt.axhline(y=1000, color="gray", linestyle="--", linewidth=1)
plt.title("Number of Flares by Strength Group")
plt.xlabel("Flare Strength Group")
plt.ylabel("Number of Flares")
plt.grid(True, axis="y", linestyle="--", alpha=0.5)
plt.tight_layout()
plt.savefig("/outputs/flare_strength_group_count.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine whether the GOES-equivalent flux is strongly correlated with the 4-10 keV X-ray count, which
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
log_4_10 = np.log10(df["4-10 keV"])
log_flux = np.log10(df["goes_estimated_mean_flux"])

log_4_10_stats = {
    "count": len(log_4_10),
    "min": log_4_10.min(),
    "q1": np.percentile(log_4_10, 25),
    "median": np.median(log_4_10),
    "q3": np.percentile(log_4_10, 75),
    "max": log_4_10.max()
}

log_flux_stats = {
    "count": len(log_flux),
    "min": log_flux.min(),
    "q1": np.percentile(log_flux, 25),
    "median": np.median(log_flux),
    "q3": np.percentile(log_flux, 75),
    "max": log_flux.max()
}

plt.figure(figsize=(10, 6))
plt.scatter(log_4_10, log_flux, alpha=0.5, s=1, label="Flare Data Points")
plt.xscale("log")
plt.yscale("log")
plt.title("Log-Log Scatter Plot of 4-10 keV vs. GOES-Equivalent Flux")
plt.xlabel("Log₁₀(4-10 keV X-Ray Count)")
plt.ylabel("Log₁₀(GOES-Equivalent Flux)")
plt.grid(True, which="both", linestyle="--", alpha=0.5)
plt.tight_layout()
plt.savefig("/outputs/4_10_kev_vs_flux_loglog.png")
plt.close()

correlation = rank_correlation(log_4_10, log_flux)
median_flux_groups = df.groupby(pd.qcut(df["4-10 keV"], q=4, duplicates='drop'))["goes_estimated_mean_flux"].median()

report("Rank Correlation Between Log₁₀(4-10 keV) and Log₁₀(GOES-Equivalent Flux)", correlation)
report("Median GOES-Equivalent Flux by 4-10 keV Quartile", median_flux_groups)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
