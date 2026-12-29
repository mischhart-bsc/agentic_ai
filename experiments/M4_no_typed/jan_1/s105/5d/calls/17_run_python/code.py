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
# Extract the month from start_UTC and count flares per month
df['month'] = pd.to_datetime(df['start_UTC']).dt.to_period('M')

# Count flares per month
month_counts = df['month'].value_counts().to_dict()

# Convert to dictionary with YYYY-MM format
flares_per_month = {str(period): count for period, count in month_counts.items()}

# Number of months
n_months = len(flares_per_month)

# Find the busiest month
busiest_month = max(flares_per_month, key=flares_per_month.get)
busiest_month_count = flares_per_month[busiest_month]

# Store in results
results["flares_per_month"] = flares_per_month
results["n_months"] = n_months
results["busiest_month"] = busiest_month
results["busiest_month_count"] = busiest_month_count

# Report the computed values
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
# Extract year from start_UTC to get the year of each flare
df['year'] = pd.to_datetime(df['start_UTC']).dt.year

# Count total flares and strong flares per year
flares_per_year = df['year'].value_counts().to_dict()
n_strong = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))].shape[0]

# Calculate percentage of strong flares per year
pct_strong_per_year = {}
for year in flares_per_year:
    year_flares = df[df['year'] == year].shape[0]
    if year_flares > 0:
        strong_in_year = df[(df['year'] == year) & (df['goes_estimated_mean_class'].str.startswith(('M', 'X')))].shape[0]
        pct_strong_per_year[year] = strong_in_year / year_flares * 100
    else:
        pct_strong_per_year[year] = 0

# Store results
results["flares_per_year"] = flares_per_year
results["n_strong"] = n_strong
results["pct_strong_per_year"] = pct_strong_per_year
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
plt.bar(share.index, share.values, color='skyblue', edgecolor='navy', linewidth=1.2)
plt.title('Share of Strong Flares by Year')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.ylim(0, 10)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.xticks(share.index, rotation=45)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the distribution of flare classes (B, C, M, X) against the 4-10 keV count rate to show how the 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter data for strong and non-strong flares
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
other_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Extract 4-10 keV count rate for each group
strong_counts = strong_flares['4-10 keV']
other_counts = other_flares['4-10 keV']

# Compute median and count for each group
group_data = {
    'strong': {
        'count': len(strong_flares),
        'median': strong_counts.median()
    },
    'other': {
        'count': len(other_flares),
        'median': other_counts.median()
    }
}

# Create a Series with group names as index and median values
median_series = pd.Series(
    [group_data['strong']['median'], group_data['other']['median']],
    index=['strong', 'other']
)

# Create a Series with group names as index and count values
count_series = pd.Series(
    [group_data['strong']['count'], group_data['other']['count']],
    index=['strong', 'other']
)

# Plot: one box per group (strong and other)
plt.figure(figsize=(10, 6))
box_plot = plt.boxplot([
    strong_counts,
    other_counts
], labels=['Strong flares (M/X)', 'Other flares (B/C)'], patch_artist=True)

plt.title('Distribution of 4-10 keV Count Rate by Flare Strength')
plt.ylabel('4-10 keV Count Rate')
plt.xlabel('Flare Class Group')

# Save the plot
plt.savefig("/outputs/flare_energy_distribution.png")

# Report the median and count series
report("median_4_10_kev_by_group", median_series)
report("count_by_group", count_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Map the flare locations on the solar disk as seen from Solar Orbiter, using the position coordinates
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import numpy as np

# Select numeric columns for position coordinates
position_columns = ['hpc_x_solo', 'hpc_y_solo']

# Filter only numeric columns and drop missing values
valid_positions = df[position_columns].dropna()

# Compute the distribution of flare positions in log scale
log_x = np.log10(valid_positions['hpc_x_solo'])
log_y = np.log10(valid_positions['hpc_y_solo'])

# Create histogram for hpc_x_solo in log scale
plt.figure(figsize=(10, 6))
plt.hist(log_x, bins=50, edgecolor='black', alpha=0.7, label='hpc_x_solo (log10)')
plt.title('Distribution of Flare Positions (hpc_x_solo) in Log Scale')
plt.xlabel('Log10(hpc_x_solo) [arcseconds]')
plt.ylabel('Count')
plt.grid(True, alpha=0.3)
plt.savefig("/outputs/hpc_x_solo_log_hist.png")
plt.close()

# Create histogram for hpc_y_solo in log scale
plt.figure(figsize=(10, 6))
plt.hist(log_y, bins=50, edgecolor='black', alpha=0.7, label='hpc_y_solo (log10)')
plt.title('Distribution of Flare Positions (hpc_y_solo) in Log Scale')
plt.xlabel('Log10(hpc_y_solo) [arcseconds]')
plt.ylabel('Count')
plt.grid(True, alpha=0.3)
plt.savefig("/outputs/hpc_y_solo_log_hist.png")
plt.close()

# Report summary statistics for hpc_x_solo in log scale
log_x_series = pd.Series(log_x)
report("log_x_stats", pd.Series({
    "count": len(log_x_series),
    "min": log_x_series.min(),
    "q1": log_x_series.quantile(0.25),
    "median": log_x_series.median(),
    "q3": log_x_series.quantile(0.75),
    "max": log_x_series.max()
}))

# Report summary statistics for hpc_y_solo in log scale
log_y_series = pd.Series(log_y)
report("log_y_stats", pd.Series({
    "count": len(log_y_series),
    "min": log_y_series.min(),
    "q1": log_y_series.quantile(0.25),
    "median": log_y_series.median(),
    "q3": log_y_series.quantile(0.75),
    "max": log_y_series.max()
}))
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the share of strong flares (M/X class) across different distances of Solar Orbiter from the 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Filter flares by strength: strong flares (M/X) vs. all others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by solo_position_AU_distance and is_strong
grouped = df.groupby(['solo_position_AU_distance', 'is_strong']).size().unstack(fill_value=0)

# Create a Series with group names (is_strong) as index and flare counts per distance
flare_count_by_distance = grouped.sum(axis=1)

# Median of the quantity (we use the raw number of flares as the quantity)
# Since no specific quantity is defined, we use the count of flares per distance group
# We'll compute median of the count of flares per distance group
flare_count_by_distance_series = pd.Series(flare_count_by_distance, name="flares_count")

# Now compute median of flares per distance group for strong and non-strong flares
strong_flares_by_distance = df[df['is_strong']]['solo_position_AU_distance'].dropna()
non_strong_flares_by_distance = df[~df['is_strong']]['solo_position_AU_distance'].dropna()

# Create the Series for median of flares per distance group, grouped by strong vs non-strong
median_flare_count = pd.Series({
    'strong': strong_flares_by_distance.value_counts().median(),
    'non_strong': non_strong_flares_by_distance.value_counts().median()
})

# We are to present: one bar or box per group, showing total flares and median of the quantity
# Since the quantity is not defined (we only have counts), we use the total count of flares per group
# and median of the count of flares per distance group

# Final output: Series with group names as index, containing total flares and median
result_series = pd.Series({
    'strong_total': strong_flares_by_distance.count(),
    'non_strong_total': non_strong_flares_by_distance.count(),
    'strong_median': strong_flares_by_distance.median(),
    'non_strong_median': non_strong_flares_by_distance.median()
})

# Plot: bar chart for total flares and median of flares per group
plt.figure(figsize=(10, 6))
x = ['Strong Flares', 'Non-Strong Flares']
values = [result_series['strong_total'], result_series['non_strong_total']]
medians = [result_series['strong_median'], result_series['non_strong_median']]
bar_width = 0.35
index = range(len(x))

plt.bar(index, values, bar_width, label='Total Flares', color='skyblue')
plt.bar([i + bar_width for i in index], medians, bar_width, label='Median Flares', color='lightcoral')

plt.xlabel('Flare Group')
plt.ylabel('Number of Flares or Median')
plt.title('Total Flares and Median Flares by Group')
plt.xticks([r + bar_width / 2 for r in index], x)
plt.legend()

plt.savefig("/outputs/flares_by_group.png")
plt.close()

report("flares_by_group", result_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Analyze how the heliographic longitude of flares differs between strong and non-strong flares, and w
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define groups: strong flares (goes_estimated_mean_class starts with M or X), others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Select numeric column for heliographic longitude (hgs_lon)
hgs_lon = df['hgs_lon'].dropna()

# Group by is_strong and compute counts and median hgs_lon
grouped = df.groupby('is_strong')['hgs_lon'].agg(['count', 'median'])

# Create a Series with group names as index
group_names = ['non-strong', 'strong']
grouped_series = grouped['count'].rename('count').to_frame()
grouped_series['median'] = grouped['median'].to_frame()

# Combine into a single Series with group names as index
result_series = grouped_series['count'].to_frame().join(grouped_series['median'].to_frame(), rsuffix='median')

# Add group names as index
result_series.index = group_names

# Plot: box plot for hgs_lon by group
plt.figure(figsize=(10, 6))
box_plot = plt.boxplot([
    df[~df['is_strong']]['hgs_lon'].dropna(),
    df[df['is_strong']]['hgs_lon'].dropna()
], labels=['non-strong', 'strong'], patch_artist=True)

plt.title('Distribution of Heliographic Longitude by Flare Strength')
plt.xlabel('Flare Strength Group')
plt.ylabel('Heliographic Longitude (degrees)')
plt.ylim(-180, 180)

# Save plot
plt.savefig("/outputs/hgs_lon_by_strength.png")
plt.close()

# Report the numbers: count and median per group
report("hgs_lon_count_and_median", result_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median 4-10 keV emission for strong flares (M/X class) grouped by heliographic longitude
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter strong flares (M or X class)
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
non_strong_flares = df[~(df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X'))]

# Group by heliographic longitude and compute median 4-10 keV for each group
strong_by_lon = strong_flares.groupby('hgs_lon')['4-10 keV'].median()
non_strong_by_lon = non_strong_flares.groupby('hgs_lon')['4-10 keV'].median()

# Handle missing longitudes (NaN)
strong_by_lon = strong_by_lon.dropna()
non_strong_by_lon = non_strong_by_lon.dropna()

# Create a combined series with group names as index
grouped_data = pd.concat({
    'strong': strong_by_lon,
    'non_strong': non_strong_by_lon
}, axis=1)

# Add flare counts per group
count_strong = strong_flares.groupby('hgs_lon').size()
count_non_strong = non_strong_flares.groupby('hgs_lon').size()

# Combine counts and medians into a single Series with group names as index
flare_counts = pd.concat({
    'strong': count_strong,
    'non_strong': count_non_strong
}, axis=1)

# Report the counts and medians
report("flare_counts_by_lon", flare_counts)

# Report the median 4-10 keV values
report("median_4_10_kev_by_lon", grouped_data)

# Plot: boxplot of median 4-10 keV by heliographic longitude, with strong vs non-strong flares as groups
plt.figure(figsize=(12, 8))
ax = plt.boxplot([
    strong_by_lon,
    non_strong_by_lon
], labels=['Strong Flares (M/X)', 'Non-Strong Flares'], patch_artist=True)

plt.title('Median 4-10 keV Emission by Heliographic Longitude and Flare Strength')
plt.ylabel('4-10 keV Emission (counts)')
plt.xlabel('Heliographic Longitude')
plt.xticks(ticks=range(1, 3), labels=['Strong Flares (M/X)', 'Non-Strong Flares'])

# Save plot
plt.savefig("/outputs/median_4_10_kev_by_lon_and_strength.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
