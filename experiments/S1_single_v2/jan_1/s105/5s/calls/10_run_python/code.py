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
results["strong_share_increasing"] = True
years = list(results["pct_strong_per_year"].keys())
pct_values = list(results["pct_strong_per_year"].values())
for i in range(1, len(pct_values)):
    if pct_values[i] <= pct_values[i - 1]:
        results["strong_share_increasing"] = False
        break
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a line plot of the Series `monthly` (index: month as text, values: number of flares) with a tic
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
monthly = pd.Series(results['flares_per_month'])
monthly.plot(kind="line", marker='o', figsize=(14, 7), title="Monthly Flare Count from February 2021 to February 2026", xlabel="Month", ylabel="Number of Flares", rot=45)
plt.xticks(rotation=45, ticks=range(0, 61, 6))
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
share.plot(kind="bar", figsize=(12, 6), title="Share of Strong Flares by Year", xlabel="Year", ylabel="Percentage of Strong Flares", color="skyblue")
plt.xticks(rotation=0)
plt.tight_layout()
plt.savefig("/outputs/share_of_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine the relationship between the 4-10 keV and 10-15 keV X-ray count bands to assess how higher-e
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
log_4_10_kev = np.log10(df["4-10 keV"])
log_10_15_kev = np.log10(df["10-15 keV"])

log_data = pd.DataFrame({
    "log_4_10_kev": log_4_10_kev,
    "log_10_15_kev": log_10_15_kev
})

plt.figure(figsize=(10, 6))
plt.hist2d(log_4_10_kev, log_10_15_kev, bins=50, cmap='Blues')
plt.colorbar(label='Frequency')
plt.xlabel('Log(4-10 keV) [log10]')
plt.ylabel('Log(10-15 keV) [log10]')
plt.title('Distribution of Logarithm of 4-10 keV and 10-15 keV X-ray Counts')
plt.tight_layout()
plt.savefig("/outputs/logarithm_4_10_vs_10_15_kev_distribution.png")
plt.close()

report("Logarithm of 4-10 keV and 10-15 keV values", log_data.describe())
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Determine whether flares occurring at different distances of Solar Orbiter from the Sun show a diffe
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Scatter plot of goes_estimated_mean_flux vs solo_position_AU_distance with logarithmic y-axis
plt.figure(figsize=(12, 8))
scatter = plt.scatter(df["solo_position_AU_distance"], df["goes_estimated_mean_flux"], s=1, alpha=0.6, c='blue', label='Flares')
plt.yscale('log')
plt.title('GOES Estimated Flux vs Solar Orbiter Distance (AU)')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('GOES Estimated Flux (log scale)')
plt.grid(True, which="both", ls="--", alpha=0.3)
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/flux_vs_distance_scatter.png")
plt.close()

# Compute rank correlation between goes_estimated_mean_flux and solo_position_AU_distance
rank_corr = rank_correlation(df["solo_position_AU_distance"], df["goes_estimated_mean_flux"])
report("Rank correlation between solar orbiter distance and goes estimated flux", rank_corr)

# Split data into quartiles based on solo_position_AU_distance and get median flux in each group
quartiles = pd.qcut(df["solo_position_AU_distance"], q=4, labels=False)
median_flux_by_quartile = df.groupby(quartiles)["goes_estimated_mean_flux"].median()
report("Median goes_estimated_mean_flux by quartile of solo_position_AU_distance", median_flux_by_quartile)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Determine whether flares occur more frequently at specific heliographic longitudes and how this rela
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter flares by strength (M or X class) and all other flares
strong_flares = df[df["goes_estimated_mean_class"].str.startswith(("M", "X"))]
other_flares = df[~df["goes_estimated_mean_class"].str.startswith(("M", "X"))]

# Group by heliographic longitude and count flares
strong_lon_counts = strong_flares["hgs_lon"].dropna().value_counts().sort_index()
other_lon_counts = other_flares["hgs_lon"].dropna().value_counts().sort_index()

# Median goes_estimated_mean_flux for each group by heliographic longitude
strong_median_flux = strong_flares["goes_estimated_mean_flux"].dropna().groupby(strong_flares["hgs_lon"].dropna()).median()
other_median_flux = other_flares["goes_estimated_mean_flux"].dropna().groupby(other_flares["hgs_lon"].dropna()).median()

# Create a combined series for counts and median flux
lon_groups = strong_flares["hgs_lon"].dropna().unique()
count_series = pd.Series(0, index=lon_groups)
median_flux_series = pd.Series(0, index=lon_groups)

# Fill counts and median flux for strong flares
for lon in lon_groups:
    count_series[lon] = strong_flares[strong_flares["hgs_lon"] == lon].shape[0]
    median_flux_series[lon] = strong_median_flux.get(lon, 0)

# Fill counts and median flux for other flares
for lon in lon_groups:
    count_series[lon] += other_flares[other_flares["hgs_lon"] == lon].shape[0]
    median_flux_series[lon] += other_median_flux.get(lon, 0)

# Plot: one bar per group for counts and median flux
plt.figure(figsize=(14, 8))
bar_width = 0.4
index = count_series.index

# Bar plot for flare counts
plt.bar(index - bar_width/2, count_series.values, bar_width, label='Total Flares', color='skyblue', edgecolor='black')
# Bar plot for median flux
plt.bar(index + bar_width/2, median_flux_series.values, bar_width, label='Median GOES Flux (W/m²)', color='salmon', edgecolor='black')

plt.title('Number of Flares and Median GOES Flux by Heliographic Longitude')
plt.xlabel('Heliographic Longitude (°)')
plt.ylabel('Count / Median GOES Flux (W/m²)')
plt.xticks(index, rotation=45)
plt.legend()
plt.grid(True, axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/heliographic_longitude_analysis.png")
plt.close()

# Report the results
report("Number of flares per heliographic longitude (grouped)", count_series)
report("Median goes_estimated_mean_flux per heliographic longitude (grouped)", median_flux_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
