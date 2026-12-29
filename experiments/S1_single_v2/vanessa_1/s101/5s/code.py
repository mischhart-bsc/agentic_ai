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

results["pct_strong_per_year"] = {}
for year in df["start_UTC"].dt.year.unique():
    year_flares = df[df["start_UTC"].dt.year == year].shape[0]
    strong_in_year = df[(df["start_UTC"].dt.year == year) & (df["goes_estimated_mean_class"].str.startswith(("M", "X")))].shape[0]
    results["pct_strong_per_year"][year] = strong_in_year / year_flares * 100 if year_flares > 0 else 0
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Decide from results["pct_strong_per_year"] whether the share of strong flares rises from each year t
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
years = list(results["pct_strong_per_year"].keys())
pct_values = list(results["pct_strong_per_year"].values())

# Check if the share of strong flares increases from year to year (2021 to 2025)
strong_share_increasing = True
for i in range(len(pct_values) - 1):
    if pct_values[i] >= pct_values[i + 1]:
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
# Ensure the index is of datetime type before applying strftime
monthly_plot.index = pd.to_datetime(monthly_plot.index)
monthly_plot.index = [idx.strftime("%Y-%m") for idx in monthly_plot.index]

plt.figure(figsize=(12, 6))
plt.plot(monthly_plot.index, monthly_plot.values, marker='o', linestyle='-', color='b')
plt.title("Monthly Number of Solar Flares (February 2021 to February 2026)")
plt.xlabel("Month")
plt.ylabel("Number of Flares")
plt.xticks(rotation=45, ha='right')
plt.tight_layout()

# Tick labels every 6 months
tick_indices = [i for i in range(0, len(monthly_plot), 6)]
tick_labels = [monthly_plot.index[i] for i in tick_indices]
plt.xticks(tick_labels, rotation=45, ha='right')

plt.savefig("/outputs/monthly_flares_trend.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a bar plot of the Series `share` (index: year as text, values: percent of strong flares) for al
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
share = pd.Series(results['pct_strong_per_year'])
plt.figure(figsize=(10, 6))
plt.bar(share.index, share.values, color='salmon', edgecolor='black', linewidth=1)
plt.title("Share of Strong Flares by Year")
plt.xlabel("Year")
plt.ylabel("Percentage of Strong Flares (%)")
plt.ylim(0, 100)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/share_of_strong_flares_by_year.png")
plt.close()

report("share_of_strong_flares_by_year", share)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the distribution of 4-10 keV counts and show how it relates to 10-15 keV counts to understand t
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract 4-10 keV and 10-15 keV columns
four_to_ten = df["4-10 keV"]
ten_to_fifteen = df["10-15 keV"]

# Compute summary statistics
stats_4_10 = {
    "count": len(four_to_ten),
    "min": four_to_ten.min(),
    "q1": four_to_ten.quantile(0.25),
    "median": four_to_ten.median(),
    "q3": four_to_ten.quantile(0.75),
    "max": four_to_ten.max()
}

stats_10_15 = {
    "count": len(ten_to_fifteen),
    "min": ten_to_fifteen.min(),
    "q1": ten_to_fifteen.quantile(0.25),
    "median": ten_to_fifteen.median(),
    "q3": ten_to_fifteen.quantile(0.75),
    "max": ten_to_fifteen.max()
}

# Create a histogram of the logarithm of the values if they span several orders of magnitude
log_4_10 = np.log10(four_to_ten)
log_10_15 = np.log10(ten_to_fifteen)

# Plot histogram of log-transformed values
plt.figure(figsize=(12, 6))

# Histogram for 4-10 keV
plt.subplot(1, 2, 1)
plt.hist(log_4_10, bins=50, edgecolor='black', alpha=0.7, color='skyblue')
plt.title("Distribution of log(4-10 keV) Counts")
plt.xlabel("log(4-10 keV) Counts")
plt.ylabel("Frequency")
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Histogram for 10-15 keV
plt.subplot(1, 2, 2)
plt.hist(log_10_15, bins=50, edgecolor='black', alpha=0.7, color='lightcoral')
plt.title("Distribution of log(10-15 keV) Counts")
plt.xlabel("log(10-15 keV) Counts")
plt.ylabel("Frequency")
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Save the plot
plt.tight_layout()
plt.savefig("/outputs/energy_band_distribution_log.png")
plt.close()

# Report summary statistics
report("4-10_keV_summary", stats_4_10)
report("10-15_keV_summary", stats_10_15)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the share of strong flares (M/X class) across different Solar Orbiter distances to assess ho
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define groups: strong flares (M/X) and all other flares
strong_flares = df[df["goes_estimated_mean_class"].str.startswith(("M", "X"))]
other_flares = df[~df["goes_estimated_mean_class"].str.startswith(("M", "X"))]

# Extract solo_position_AU_distance for both groups
distance_strong = strong_flares["solo_position_AU_distance"]
distance_other = other_flares["solo_position_AU_distance"]

# Compute counts and median of distance for each group
group_stats = {
    "strong": {
        "count": len(strong_flares),
        "median_distance": distance_strong.median()
    },
    "other": {
        "count": len(other_flares),
        "median_distance": distance_other.median()
    }
}

# Create a Series with group names as index and values as median distance
median_distance_series = pd.Series(
    [group_stats["strong"]["median_distance"], group_stats["other"]["median_distance"]],
    index=["strong", "other"]
)

# Create a Series with group names as index and values as count
count_series = pd.Series(
    [group_stats["strong"]["count"], group_stats["other"]["count"]],
    index=["strong", "other"]
)

# Plot the median distance for each group
plt.figure(figsize=(10, 6))
plt.bar(group_stats.keys(), median_distance_series.values, color=['skyblue', 'lightcoral'], edgecolor='black', alpha=0.8)
plt.title("Median Solar Orbiter Distance (AU) by Flare Type")
plt.xlabel("Flare Type")
plt.ylabel("Median Distance (AU)")
plt.ylim(0.29, 1.02)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/median_distance_by_flare_type.png")
plt.close()

# Report the counts and median distances
report("count_by_flare_type", count_series)
report("median_distance_by_flare_type", median_distance_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Assess how the 4-10 keV count varies between strong flares (M/X) and weaker flares (A–C), to underst
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define groups: strong flares (M/X) and weaker flares (A–C)
strong_flares = df[df["goes_estimated_mean_class"].str.startswith(("M", "X"))]
weaker_flares = df[~df["goes_estimated_mean_class"].str.startswith(("M", "X"))]

# Extract 4-10 keV counts for both groups
four_to_ten_strong = strong_flares["4-10 keV"]
four_to_ten_weaker = weaker_flares["4-10 keV"]

# Compute summary statistics
stats_strong = {
    "count": len(strong_flares),
    "median": four_to_ten_strong.median()
}
stats_weaker = {
    "count": len(weaker_flares),
    "median": four_to_ten_weaker.median()
}

# Create a Series with group names as index and values as median 4-10 keV counts
median_4_10_series = pd.Series(
    [stats_strong["median"], stats_weaker["median"]],
    index=["strong", "weaker"]
)

# Create a Series with group names as index and values as count
count_series = pd.Series(
    [stats_strong["count"], stats_weaker["count"]],
    index=["strong", "weaker"]
)

# Plot median 4-10 keV counts for each group
plt.figure(figsize=(10, 6))
plt.bar(["strong", "weaker"], median_4_10_series.values, color=['skyblue', 'lightcoral'], edgecolor='black', alpha=0.8)
plt.title("Median 4-10 keV Count by Flare Strength Group")
plt.xlabel("Flare Group")
plt.ylabel("Median 4-10 keV Count")
plt.ylim(0, 27216076)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/median_4_10_kev_by_strength.png")
plt.close()

# Report the counts and median values
report("count_by_strength_group", count_series)
report("median_4_10_kev_by_strength_group", median_4_10_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
