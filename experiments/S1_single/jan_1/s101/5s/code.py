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
        if len(value) > 2 and value.dtype != bool:
            print(f"  largest: {text(value.idxmax())} ({text(value.max())}), smallest: {text(value.idxmin())} ({text(value.min())}), "
                  f"median: {text(value.median())}")
        if 2 <= len(value) <= 8 and value.min() > 0:
            ratio = value.max() / value.min()
            print(f"  the largest is {ratio:.3g} times the smallest: "
                  + ("hardly any difference" if ratio < 1.2 else "a moderate difference" if ratio < 2 else "a large difference"))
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
    strong_count = year_data[year_data["goes_estimated_mean_class"].str.startswith(("M", "X"))].shape[0]
    total_count = year_data.shape[0]
    results["pct_strong_per_year"][year] = strong_count / total_count * 100 if total_count > 0 else 0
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
import matplotlib.pyplot as plt

monthly_index = pd.to_datetime(list(monthly.index))
months_labels = [f"{year}-{month:02d}" for year, month in zip(monthly_index.year, monthly_index.month)]
plt.figure(figsize=(12, 6))
plt.plot(monthly_index, monthly, marker='o', linestyle='-', color='blue')
plt.title("Monthly Number of Solar Flares (February 2021 to February 2026)")
plt.xlabel("Month")
plt.ylabel("Number of Flares")
plt.xticks(rotation=45)
plt.tight_layout()
plt.gca().xaxis.set_major_locator(plt.MaxNLocator(nbins=10))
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
plt.bar(share.index, share.values, color='skyblue', edgecolor='navy', linewidth=1.2)
plt.title("Share of Strong Flares by Year")
plt.xlabel("Year")
plt.ylabel("Percentage of Strong Flares")
plt.ylim(0, 100)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/share_of_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine the relationship between the 4-10 keV and 10-15 keV X-ray bands to understand how flare inte
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
log_4_10_kev = np.log10(df["4-10 keV"])
log_10_15_kev = np.log10(df["10-15 keV"])

hist_data = pd.DataFrame({
    "log_4_10_kev": log_4_10_kev,
    "log_10_15_kev": log_10_15_kev
})

hist_data["log_4_10_kev"].hist(bins=50, alpha=0.7, label="log(4-10 keV)", color="blue", density=True)
hist_data["log_10_15_kev"].hist(bins=50, alpha=0.7, label="log(10-15 keV)", color="red", density=True)
plt.title("Logarithmic Distribution of 4-10 keV and 10-15 keV X-Ray Counts")
plt.xlabel("Logarithm of X-Ray Counts (log₁₀)")
plt.ylabel("Density")
plt.legend()
plt.tight_layout()
plt.savefig("/outputs/log_xray_bands_distribution.png")
plt.close()

report("log_4_10_kev_stats", pd.Series({
    "count": len(log_4_10_kev),
    "min": log_4_10_kev.min(),
    "25%": np.percentile(log_4_10_kev, 25),
    "median": np.median(log_4_10_kev),
    "75%": np.percentile(log_4_10_kev, 75),
    "max": log_4_10_kev.max()
}))
report("log_10_15_kev_stats", pd.Series({
    "count": len(log_10_15_kev),
    "min": log_10_15_kev.min(),
    "25%": np.percentile(log_10_15_kev, 25),
    "median": np.median(log_10_15_kev),
    "75%": np.percentile(log_10_15_kev, 75),
    "max": log_10_15_kev.max()
}))
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Investigate whether the distance of Solar Orbiter from the Sun affects the observed strength of flar
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
strong_flares = df[df["goes_estimated_mean_class"].str.startswith(("M", "X"))]
other_flares = df[~df["goes_estimated_mean_class"].str.startswith(("M", "X"))]

# Group by solo_position_AU_distance and compute median of 4-10 keV (strength) and count of flares
grouped_strong = strong_flares.groupby("solo_position_AU_distance").agg({
    "4-10 keV": "median",
    "goes_estimated_mean_class": "count"
}).round(2)
grouped_strong.columns = ["strong_median_4_10_keV", "strong_count"]

grouped_other = other_flares.groupby("solo_position_AU_distance").agg({
    "4-10 keV": "median",
    "goes_estimated_mean_class": "count"
}).round(2)
grouped_other.columns = ["other_median_4_10_keV", "other_count"]

# Combine both groups for plotting
combined_data = pd.concat([grouped_strong, grouped_other], axis=1)
combined_data.columns = ['strong_median_4_10_keV', 'strong_count', 'other_median_4_10_keV', 'other_count']

# Prepare data for plotting
x = combined_data.index
strong_median = combined_data["strong_median_4_10_keV"]
strong_count = combined_data["strong_count"]
other_median = combined_data["other_median_4_10_keV"]
other_count = combined_data["other_count"]

# Plot with median 4-10 keV as strength metric
plt.figure(figsize=(12, 6))
bar_width = 0.35
index = np.arange(len(x))
plt.bar(index - bar_width/2, strong_median, bar_width, label="Strong Flares (M/X)", color="red", edgecolor="black")
plt.bar(index + bar_width/2, other_median, bar_width, label="Other Flares", color="blue", edgecolor="black")
plt.xlabel("Solar Orbiter Distance (AU)")
plt.ylabel("Median 4-10 keV")
plt.title("Median 4-10 keV of Flares by Solar Orbiter Distance (AU)")
plt.xticks(index, x, rotation=45)
plt.legend()
plt.tight_layout()
plt.savefig("/outputs/median_4_10_kev_by_distance.png")
plt.close()

report("strong_flare_median_4_10_kev", strong_median)
report("strong_flare_count", strong_count)
report("other_flare_median_4_10_kev", other_median)
report("other_flare_count", other_count)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Determine whether flares of different GOES classes occur more frequently at specific heliographic lo
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
strong_flares = df[df["goes_estimated_mean_class"].str.startswith(("M", "X"))]
other_flares = df[~df["goes_estimated_mean_class"].str.startswith(("M", "X"))]

# Group by hgs_lon and compute median of 4-10 keV and count of flares
grouped_strong = strong_flares.groupby("hgs_lon").agg({
    "4-10 keV": "median",
    "goes_estimated_mean_class": "count"
}).round(2)
grouped_strong.columns = ["strong_median_4_10_keV", "strong_count"]

grouped_other = other_flares.groupby("hgs_lon").agg({
    "4-10 keV": "median",
    "goes_estimated_mean_class": "count"
}).round(2)
grouped_other.columns = ["other_median_4_10_keV", "other_count"]

# Combine both groups for reporting
combined_data = pd.concat([grouped_strong, grouped_other], axis=1)
combined_data.columns = ['strong_median_4_10_keV', 'strong_count', 'other_median_4_10_keV', 'other_count']

# Report the values
report("strong_flare_median_4_10_kev", grouped_strong["strong_median_4_10_keV"])
report("strong_flare_count", grouped_strong["strong_count"])
report("other_flare_median_4_10_kev", grouped_other["other_median_4_10_keV"])
report("other_flare_count", grouped_other["other_count"])
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the median 4-10 keV intensity varies by GOES class (M/X vs. lower classes) to confirm wh
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
strong_flares = df[df["goes_estimated_mean_class"].str.startswith(("M", "X"))]
other_flares = df[~df["goes_estimated_mean_class"].str.startswith(("M", "X"))]

# Compute median 4-10 keV and count of flares for each group
median_strong = strong_flares["4-10 keV"].median()
median_other = other_flares["4-10 keV"].median()
count_strong = len(strong_flares)
count_other = len(other_flares)

report("median_4_10_kev_strong", median_strong)
report("median_4_10_kev_other", median_other)
report("count_strong", count_strong)
report("count_other", count_other)

# Plot median 4-10 keV with count and median values
plt.figure(figsize=(10, 6))
bar_width = 0.35
index = np.arange(2)
plt.bar(index - bar_width/2, [median_strong, median_other], bar_width, label="Median 4-10 keV", color=["red", "blue"], edgecolor="black")
plt.bar(index + bar_width/2, [count_strong, count_other], bar_width, label="Number of Flares", color=["red", "blue"], edgecolor="black", alpha=0.7)
plt.xlabel("Flare Group")
plt.ylabel("Value")
plt.title("Median 4-10 keV and Number of Flares by GOES Class Group")
plt.xticks(index, ["Strong Flares (M/X)", "Other Flares (A–C)"])
plt.legend()
plt.tight_layout()
plt.savefig("/outputs/median_4_10_kev_by_class_group.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
