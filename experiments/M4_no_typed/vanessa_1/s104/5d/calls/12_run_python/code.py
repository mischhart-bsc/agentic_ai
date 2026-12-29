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


DATA = load_data("/data/stix_flarelist.csv", typed=False)
results = {}


# ---- Count the flares per calendar month (by `start_UTC`) and find the busiest month.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Extract year and month from start_UTC
df['start_UTC'] = pd.to_datetime(df['start_UTC'])
df['year_month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flares_per_month = df['year_month'].value_counts().to_dict()

# Total number of months
n_months = len(flares_per_month)

# Find the busiest month
busiest_month = max(flares_per_month, key=flares_per_month.get)
busiest_month_count = flares_per_month[busiest_month]

# Store results
results["flares_per_month"] = flares_per_month
results["n_months"] = n_months
results["busiest_month"] = busiest_month
results["busiest_month_count"] = busiest_month_count

# Report the numbers
report("flares_per_month", flares_per_month)
report("n_months", n_months)
report("busiest_month", busiest_month)
report("busiest_month_count", busiest_month_count)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Count all flares and the strong flares per calendar year, for every year in the data.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract year from start_UTC and group by year
df['year'] = pd.to_datetime(df['start_UTC']).dt.year

# Count total flares and strong flares per year
flares_per_year = df['year'].value_counts().to_dict()
n_strong = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))].shape[0]

# Filter strong flares and compute percentage per year
strong_flares_per_year = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))].groupby('year').size()
pct_strong_per_year = (
    (strong_flares_per_year / df.groupby('year').size()) * 100
).fillna(0).to_dict()

# Store results
results["flares_per_year"] = flares_per_year
results["n_strong"] = n_strong
results["pct_strong_per_year"] = pct_strong_per_year

# Report the computed values
report("flares_per_year", flares_per_year)
report("n_strong", n_strong)
report("pct_strong_per_year", pct_strong_per_year)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Decide from results["pct_strong_per_year"] whether the share of strong flares rises from each year t
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
results["strong_share_increasing"] = True
years = list(results["pct_strong_per_year"].keys())
pct_values = [results["pct_strong_per_year"][year] for year in years]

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
plt.figure(figsize=(12, 6))
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', color='blue')
plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45, ha='right')
plt.tight_layout()
plt.savefig("/outputs/monthly_flares_plot.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a bar plot of the Series `share` (index: year as text, values: percent of strong flares) for al
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
share = pd.Series(results['pct_strong_per_year'])
plt.bar(share.index, share.values, color='skyblue', edgecolor='navy', linewidth=1.2)
plt.title('Share of Strong Flares by Year')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.ylim(0, 10)
plt.grid(axis='y', alpha=0.3)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the distribution of flare classes (strong vs. weak) relates to the 4-10 keV count rate, rev
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the groups: strong flares (goes_estimated_mean_class starts with 'M' or 'X') and weak flares
strong_mask = df['goes_estimated_mean_class'].str.startswith(('M', 'X'))
weak_mask = ~strong_mask

# Select numeric column: 4-10 keV (int)
count_column = '4-10 keV'

# Extract the 4-10 keV values for each group
strong_counts = df.loc[strong_mask, count_column]
weak_counts = df.loc[weak_mask, count_column]

# Create a Series with group names as index and values as median of 4-10 keV
median_series = pd.Series({
    "strong": strong_counts.median() if len(strong_counts) > 0 else 0,
    "weak": weak_counts.median() if len(weak_counts) > 0 else 0
})

# Create a Series with group names as index and values as count of flares in each group
count_series = pd.Series({
    "strong": len(strong_counts),
    "weak": len(weak_counts)
})

# Report the computed numbers
report("flare_class_distribution_counts", count_series)
report("flare_class_distribution_median_4_10_kev", median_series)

# Plot: one box plot per group
plt.figure(figsize=(10, 6))
box_plot = plt.boxplot([
    strong_counts if len(strong_counts) > 0 else [],
    weak_counts if len(weak_counts) > 0 else []
], labels=["Strong Flares", "Weak Flares"], patch_artist=True)

plt.title("Distribution of 4-10 keV Count Rate by Flare Strength")
plt.xlabel("Flare Strength Group")
plt.ylabel("4-10 keV Count Rate")
plt.ylim(0, max(max(strong_counts) if len(strong_counts) > 0 else 0, max(weak_counts) if len(weak_counts) > 0 else 0) * 1.1)

# Save the plot
plt.savefig("/outputs/flare_class_vs_4_10_kev_distribution.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Visualize the spatial distribution of flares across the solar disk as seen from Solar Orbiter, to id
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import numpy as np

# Select numeric column for spatial distribution: use hpc_x_solo as representative
column = 'hpc_x_solo'

# Extract numeric values; filter out NaNs
values = df[column].dropna()

# Compute basic statistics
data = values.copy()

# Use logarithmic histogram if values span several powers of ten
if data.min() < 1e-1 and data.max() > 1e1:
    log_data = np.log10(data)
    bins = np.logspace(np.log10(data.min()), np.log10(data.max()), 50)
    hist, bins = np.histogram(log_data, bins=bins)
    
    # Report statistics on the original scale
    report("hpc_x_solo_log_distribution", {
        "count": len(data),
        "min": data.min(),
        "q1": np.percentile(data, 25),
        "median": np.median(data),
        "q3": np.percentile(data, 75),
        "max": data.max()
    })
    
    # Ensure valid axis limits for logarithmic plot
    min_log = np.log10(data.min()) if data.min() > 0 else 0
    max_log = np.log10(data.max()) if data.max() > 0 else 10
    plt.figure(figsize=(10, 6))
    plt.hist(log_data, bins=bins, edgecolor='black', alpha=0.7)
    plt.xlabel('Log10 of hpc_x_solo (arcseconds)')
    plt.ylabel('Count')
    plt.title('Logarithmic Histogram of hpc_x_solo (flare position from disk center)')
    plt.xlim([min_log - 0.5, max_log + 0.5])
else:
    # Use linear bins if values don't span large ranges
    bins = np.linspace(data.min(), data.max(), 50)
    hist, bins = np.histogram(data, bins=bins)
    
    # Report statistics on the original scale
    report("hpc_x_solo_distribution", {
        "count": len(data),
        "min": data.min(),
        "q1": np.percentile(data, 25),
        "median": np.median(data),
        "q3": np.percentile(data, 75),
        "max": data.max()
    })
    
    # Ensure valid axis limits for linear plot
    plt.figure(figsize=(10, 6))
    plt.hist(data, bins=bins, edgecolor='black', alpha=0.7)
    plt.xlabel('hpc_x_solo (arcseconds)')
    plt.ylabel('Count')
    plt.title('Histogram of hpc_x_solo (flare position from disk center)')
    plt.xlim([data.min() - 1, data.max() + 1])

plt.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig("/outputs/hpc_x_solo_distribution.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
