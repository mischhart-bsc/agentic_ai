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
total_flares = len(df)
strong_flares = df[df["goes_estimated_mean_class"].str.startswith(("M", "X"))].shape[0]
results["n_strong"] = strong_flares
results["pct_strong_per_year"] = {
    year: (strong_count / total_count) * 100 
    for year, total_count in results["flares_per_year"].items()
    for strong_count in [
        df[
            (df["start_UTC"].dt.year == year) & 
            (df["goes_estimated_mean_class"].str.startswith(("M", "X")))
        ].shape[0]
    ]
}
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Decide from results["pct_strong_per_year"] whether the share of strong flares rises from each year t
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
strong_share_increasing = True
years = list(results["pct_strong_per_year"].keys())
pct_values = list(results["pct_strong_per_year"].values())

for i in range(1, len(pct_values)):
    if pct_values[i] <= pct_values[i - 1]:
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
monthly = pd.Series(results['flares_per_month'])
monthly_plot = monthly.copy()
monthly_plot.index = [idx[:7] for idx in monthly_plot.index]
plt.figure(figsize=(12, 6))
plt.plot(monthly_plot.index, monthly_plot.values, marker='o', linewidth=2, markersize=4)
plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45, ha='right')
plt.tight_layout()
plt.savefig("/outputs/monthly_flares.png")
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
plt.ylim(0, 10)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/share_of_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the 4-10 keV and 10-15 keV X-ray counts correlate to understand the relationship between
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
column_4_10 = df["4-10 keV"]
column_10_15 = df["10-15 keV"]

# Logarithmic histogram for 4-10 keV and 10-15 keV
log_4_10 = np.log10(column_4_10)
log_10_15 = np.log10(column_10_15)

# Histogram with log scale
plt.figure(figsize=(12, 6))
plt.hist(log_4_10, bins=50, alpha=0.7, label='4-10 keV (log10)', color='skyblue', edgecolor='black')
plt.hist(log_10_15, bins=50, alpha=0.7, label='10-15 keV (log10)', color='lightcoral', edgecolor='black')
plt.title('Logarithmic Distribution of 4-10 keV and 10-15 keV X-ray Counts')
plt.xlabel('Log₁₀(X-ray Counts)')
plt.ylabel('Frequency')
plt.legend()
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/log_xray_counts_histogram.png")
plt.close()

# Report summary statistics
report("log_4_10_counts_summary", pd.Series({
    "count": len(log_4_10),
    "min": log_4_10.min(),
    "Q1": np.percentile(log_4_10, 25),
    "median": np.median(log_4_10),
    "Q3": np.percentile(log_4_10, 75),
    "max": log_4_10.max()
}))

report("log_10_15_counts_summary", pd.Series({
    "count": len(log_10_15),
    "min": log_10_15.min(),
    "Q1": np.percentile(log_10_15, 25),
    "median": np.median(log_10_15),
    "Q3": np.percentile(log_10_15, 75),
    "max": log_10_15.max()
}))
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the distribution of flare classes across different Solar Orbiter distances from the Sun to a
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract the two numeric columns for analysis
flux = df["goes_estimated_mean_flux"]
distance = df["solo_position_AU_distance"]

# Use qcut to divide the distance into 4 equal groups
distance_groups = pd.qcut(distance, q=4, labels=False, duplicates='drop')

# Compute median of flux within each group using the correct grouping
median_flux_per_group = pd.concat([
    pd.Series([np.median(flux[distance_groups == i]) for i in range(4)]),
    pd.Series([i for i in range(4)])
], axis=1).rename(columns={0: "median_flux", 1: "distance_group"})

# Compute rank correlation between distance and flux
rank_corr = rank_correlation(distance, flux)

# Save the results in report
report("median_flux_by_distance_group", median_flux_per_group)
report("rank_correlation_distance_flux", rank_corr)

# Draw scatter plot with logarithmic y-axis
plt.figure(figsize=(10, 6))
plt.scatter(distance, flux, alpha=0.5, s=2, label='Flare Events')
plt.xscale('linear')
plt.yscale('log')
plt.title('Solar Flare Flux vs. Solar Orbiter Distance from Sun')
plt.xlabel('Solar Orbiter Distance (AU)')
plt.ylabel('GOES-Equivalent Flux (log scale)')
plt.grid(True, which="both", ls="--", alpha=0.3)
plt.tight_layout()
plt.savefig("/outputs/flare_flux_vs_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the 4-10 keV X-ray count varies with flare strength (M or X class) to understand the rel
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define groups: strong flares (M or X) and others
strong_flares = df[df["goes_estimated_mean_class"].str.startswith(("M", "X"))]
others = df[~df["goes_estimated_mean_class"].str.startswith(("M", "X"))]

# Extract 4-10 keV counts for each group
strong_counts = strong_flares["4-10 keV"]
other_counts = others["4-10 keV"]

# Compute group sizes and median values
group_summary = pd.DataFrame({
    "count": [len(strong_counts), len(other_counts)],
    "median_4_10_kev": [np.median(strong_counts), np.median(other_counts)]
}, index=["strong", "others"])

# Save results
report("4_10_kev_group_summary", group_summary)

# Plot bar chart of median 4-10 keV per group
plt.figure(figsize=(10, 6))
plt.bar(group_summary.index, group_summary["median_4_10_kev"], color=['skyblue', 'lightcoral'], edgecolor='black', linewidth=1.2)
plt.title('Median 4-10 keV X-ray Count by Flare Strength Group')
plt.xlabel('Flare Strength Group')
plt.ylabel('Median 4-10 keV X-ray Counts')
plt.ylim(0, 27000)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/median_4_10_kev_by_strength.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Determine whether flares occurring at specific positions (in arcseconds from the solar disk center) 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define groups: strong flares (M or X) and others
strong_flares = df[df["goes_estimated_mean_class"].str.startswith(("M", "X"))]
others = df[~df["goes_estimated_mean_class"].str.startswith(("M", "X"))]

# Extract hpc_x_solo for each group
strong_positions = strong_flares["hpc_x_solo"]
other_positions = others["hpc_x_solo"]

# Compute group sizes and median positions
group_summary = pd.DataFrame({
    "count": [len(strong_positions), len(other_positions)],
    "median_hpc_x_solo": [np.median(strong_positions), np.median(other_positions)]
}, index=["strong", "others"])

# Save results
report("flare_position_group_summary", group_summary)

# Plot bar chart of median position per group
plt.figure(figsize=(10, 6))
plt.bar(group_summary.index, group_summary["median_hpc_x_solo"], color=['skyblue', 'lightcoral'], edgecolor='black', linewidth=1.2)
plt.title('Median Flare Position (hpc_x_solo) by Strength Group')
plt.xlabel('Flare Strength Group')
plt.ylabel('Median Position (arcseconds from disk center)')
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/median_hpc_x_solo_by_strength.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
