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
monthly_counts = list(results["flares_per_month"].values())
max_count = max(monthly_counts)
busiest_month_key = next(k for k, v in results["flares_per_month"].items() if v == max_count)
results["busiest_month"] = busiest_month_key
results["busiest_month_count"] = max_count
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Count all flares and the strong flares per calendar year, for every year in the data.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
results["flares_per_year"] = df.groupby(df["start_UTC"].dt.year)["start_UTC"].count().to_dict()
total_flares = len(df)
strong_flares = df[df["goes_estimated_mean_class"].str.startswith("M") | df["goes_estimated_mean_class"].str.startswith("X")].shape[0]
results["n_strong"] = strong_flares

yearly_strong_counts = df.groupby(df["start_UTC"].dt.year)["goes_estimated_mean_class"].apply(
    lambda x: (x.str.startswith("M") | x.str.startswith("X")).sum()
).to_dict()
results["pct_strong_per_year"] = {
    year: (strong_counts / total_flares_per_year * 100) 
    for year, total_flares_per_year in results["flares_per_year"].items()
    for strong_counts in [yearly_strong_counts.get(year, 0)]
}
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Decide from results["pct_strong_per_year"] whether the share of strong flares rises from each year t
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
strong_share_increasing = True
shares = list(results["pct_strong_per_year"].values())
for i in range(1, len(shares)):
    if shares[i] <= shares[i-1]:
        strong_share_increasing = False
        break
results["strong_share_increasing"] = strong_share_increasing
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a line plot of the Series `monthly` (index: month as text, values: number of flares) with a tic
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
monthly = pd.Series(results['flares_per_month'])
plt.figure(figsize=(12, 6))
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', color='blue')
plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45)
plt.grid(True)
plt.tight_layout()
plt.savefig("/outputs/monthly_flares_tick_every_6_months.png")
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
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/share_of_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine the relationship between the 4-10 keV and 10-15 keV X-ray counts to understand how energy ba
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
log_4_10_kev = np.log10(df["4-10 keV"])
log_10_15_kev = np.log10(df["10-15 keV"])

# Histogram of log-transformed 4-10 keV and 10-15 keV counts
plt.figure(figsize=(12, 6))
plt.hist(log_4_10_kev, bins=50, alpha=0.7, label="4-10 keV (log scale)", color='blue', edgecolor='black')
plt.hist(log_10_15_kev, bins=50, alpha=0.7, label="10-15 keV (log scale)", color='orange', edgecolor='black')
plt.title('Log-Scale Histogram of 4-10 keV and 10-15 keV X-Ray Counts')
plt.xlabel('Log10(X-ray Counts)')
plt.ylabel('Frequency')
plt.legend()
plt.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig("/outputs/log_histogram_4_10_vs_10_15_kev.png")
plt.close()

report("log_4_10_kev_stats", pd.Series({
    "count": len(log_4_10_kev),
    "min": log_4_10_kev.min(),
    "25th_percentile": np.percentile(log_4_10_kev, 25),
    "median": np.median(log_4_10_kev),
    "75th_percentile": np.percentile(log_4_10_kev, 75),
    "max": log_4_10_kev.max()
}))

report("log_10_15_kev_stats", pd.Series({
    "count": len(log_10_15_kev),
    "min": log_10_15_kev.min(),
    "25th_percentile": np.percentile(log_10_15_kev, 25),
    "median": np.median(log_10_15_kev),
    "75th_percentile": np.percentile(log_10_15_kev, 75),
    "max": log_10_15_kev.max()
}))
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Explore whether the distance of Solar Orbiter from the Sun influences the strength of detected flare
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract the distance from the Sun and the estimated flux
solo_distance = df["solo_position_AU_distance"]
flux = df["goes_estimated_mean_flux"]

# Create a scatter plot with log scale for flux
plt.figure(figsize=(12, 8))
plt.scatter(solo_distance, flux, s=2, alpha=0.6, color='blue', label='Flare Data Points')
plt.xscale('linear')
plt.yscale('log')
plt.title('Solar Orbiter Distance vs. GOES-Equivalent Flux (Log Scale)')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('GOES-Equivalent Flux (W/m²) - Log Scale')
plt.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig("/outputs/solo_distance_vs_flux_log.png")
plt.close()

# Compute rank correlation between distance and flux
rank_corr = rank_correlation(solo_distance, flux)
report("rank_correlation_solo_distance_vs_flux", rank_corr)

# Divide the data into four equal groups by distance and compute median flux in each group
distance_groups = pd.qcut(solo_distance, q=4, labels=False)
median_flux_per_group = distance_groups.map(lambda group: flux.groupby(distance_groups).median()).dropna()
report("median_flux_per_distance_quartile", median_flux_per_group)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Determine whether flares occurring at specific heliographic longitudes are more likely to be strong,
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Identify strong and non-strong flares based on goes_estimated_mean_class
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Filter for valid heliographic longitudes
valid_lon = df[df['hgs_lon'].notna() & (df['hgs_lon'] > -180) & (df['hgs_lon'] < 180)]

# Separate flares by strength group
strong_flares = valid_lon[valid_lon['is_strong']]
non_strong_flares = valid_lon[~valid_lon['is_strong']]

# Count total flares in each group
total_strong = len(strong_flares)
total_non_strong = len(non_strong_flares)

# Compute median flux for each group
median_flux_strong = strong_flares['goes_estimated_mean_flux'].dropna().median()
median_flux_non_strong = non_strong_flares['goes_estimated_mean_flux'].dropna().median()

# Report total counts and median flux per group
report("total_flares_per_strength_group", pd.Series({
    "strong": total_strong,
    "non_strong": total_non_strong
}))

report("median_flux_per_strength_group", pd.Series({
    "strong": median_flux_strong,
    "non_strong": median_flux_non_strong
}))

# Plot a bar chart showing the median flux per group
plt.figure(figsize=(12, 6))
plt.bar(["Strong Flares", "Non-Strong Flares"], 
        [median_flux_strong, median_flux_non_strong], 
        color=['red', 'blue'], edgecolor='black', linewidth=1.2)
plt.title('Median GOES-Equivalent Flux by Flare Strength Group')
plt.xlabel('Flare Group')
plt.ylabel('Median GOES-Equivalent Flux (W/m²)')
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/median_flux_per_strength_group.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the 4-10 keV X-ray count varies with flare strength, to assess whether higher-flare stre
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define strong and non-strong flares based on goes_estimated_mean_class
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by strength and compute counts and median 4-10 keV counts
strong_flares = df[df['is_strong']]
non_strong_flares = df[~df['is_strong']]

# Count total flares in each group
total_strong = len(strong_flares)
total_non_strong = len(non_strong_flares)

# Compute median 4-10 keV count for each group
median_4_10_strong = strong_flares['4-10 keV'].dropna().median()
median_4_10_non_strong = non_strong_flares['4-10 keV'].dropna().median()

# Report the results
report("total_flares_per_strength_group", pd.Series({
    "strong": total_strong,
    "non_strong": total_non_strong
}))

report("median_4_10_kev_per_strength_group", pd.Series({
    "strong": median_4_10_strong,
    "non_strong": median_4_10_non_strong
}))

# Plot a bar chart showing median 4-10 keV per group
plt.figure(figsize=(12, 6))
plt.bar(["Strong Flares", "Non-Strong Flares"], 
        [median_4_10_strong, median_4_10_non_strong], 
        color=['red', 'blue'], edgecolor='black', linewidth=1.2)
plt.title('Median 4-10 keV Count by Flare Strength Group')
plt.xlabel('Flare Group')
plt.ylabel('Median 4-10 keV Count')
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/median_4_10_kev_per_strength_group.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
