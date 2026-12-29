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
# Extract the year and month from start_UTC to create YYYY-MM keys
df['month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flares_per_month = df['month'].value_counts().to_dict()

# Total number of months
n_months = len(flares_per_month)

# Find the busiest month (max count)
busiest_month = max(flares_per_month, key=flares_per_month.get)
busiest_month_count = flares_per_month[busiest_month]

# Store results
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
results["flares_per_year"] = {}
results["n_strong"] = 0
results["pct_strong_per_year"] = {}

years = df["start_UTC"].dt.year.unique()
for year in years:
    year_mask = (df["start_UTC"].dt.year == year)
    total_flares = len(df[year_mask])
    results["flares_per_year"][year] = total_flares
    
    strong_mask = (df["goes_estimated_mean_class"].str.startswith("M")) | (df["goes_estimated_mean_class"].str.startswith("X"))
    strong_in_year = len(df[year_mask & strong_mask])
    results["n_strong"] += strong_in_year
    results["pct_strong_per_year"][year] = (strong_in_year / total_flares) * 100 if total_flares > 0 else 0

report("flares_per_year", results["flares_per_year"])
report("n_strong", results["n_strong"])
report("pct_strong_per_year", results["pct_strong_per_year"])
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
import matplotlib.pyplot as plt

# Create a line plot of monthly flares with ticks every 6 months
plt.figure(figsize=(12, 6))
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', color='blue', linewidth=2, markersize=4)

# Set tick labels every 6 months
months_list = monthly.index.tolist()
tick_months = [months_list[i] for i in range(0, len(months_list), 6)]

plt.xticks(tick_months, rotation=45)

# Add title and labels
plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)', fontsize=14, pad=20)
plt.xlabel('Month', fontsize=12)
plt.ylabel('Number of Flares', fontsize=12)

# Ensure the x-axis shows years and months in correct order
plt.grid(True, axis='x', alpha=0.3)

# Save the plot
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
share.plot(kind='bar', color='skyblue', edgecolor='black', linewidth=1.2)
plt.title('Share of Strong Flares by Year', fontsize=14, fontweight='bold', pad=20)
plt.xlabel('Year', fontsize=12, labelpad=10)
plt.ylabel('Percentage of Strong Flares', fontsize=12, labelpad=10)
plt.ylim(0, 10)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the median 4-10 keV count rate varies by the estimated GOES class of the flare, to reveal w
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Filter data into strong and other flares
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
other_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Extract 4-10 keV counts for each group
median_4_10_kev_strong = strong_flares['4-10 keV'].median()
median_4_10_kev_other = other_flares['4-10 keV'].median()

# Count number of flares in each group
n_strong = len(strong_flares)
n_other = len(other_flares)

# Create a Series with group names as index and values as median and count
series = pd.Series({
    "strong": [n_strong, median_4_10_kev_strong],
    "other": [n_other, median_4_10_kev_other]
}, name="flare_group_stats")

report("median_4_10_kev_by_group", series)

# Plot: one box per group (using matplotlib)
plt.figure(figsize=(10, 6))
ax = plt.subplot()

# Create box plots for the two groups
box_plot = ax.boxplot([
    strong_flares['4-10 keV'],
    other_flares['4-10 keV']
], labels=["Strong Flares", "Other Flares"], patch_artist=True)

# Customize plot
ax.set_title("Median 4-10 keV Count Rate by GOES Class Group")
ax.set_xlabel("Flare Group")
ax.set_ylabel("4-10 keV Count Rate")
ax.set_ylim(0, max(strong_flares['4-10 keV'].max(), other_flares['4-10 keV'].max()) * 1.1)

# Save plot
plt.savefig("/outputs/median_4_10_kev_by_group.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the average GOES-equivalent flux by Solar Orbiter's distance from the Sun to assess whether mea
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

# Select numeric columns for plotting
# We want to plot goes_estimated_mean_flux (flux) against solo_position_AU_distance (distance)
# Use all rows as per requirement

# Create scatter plot with logarithmic y-axis (for flux)
plt.figure(figsize=(10, 6))
plt.scatter(df['solo_position_AU_distance'], df['goes_estimated_mean_flux'], s=5, alpha=0.6)

# Set logarithmic y-axis for flux (spans several orders of magnitude)
plt.yscale('log')

# Labels and title
plt.title('Average GOES-equivalent Flux vs Solar Orbiter Distance from Sun')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('GOES-equivalent Flux (log scale)')

# Add median flux values in four equally sized groups of distance
distance_groups = pd.qcut(df['solo_position_AU_distance'], q=4, duplicates='drop')
median_flux_by_group = df.groupby(distance_groups)['goes_estimated_mean_flux'].median()

# Report the medians
report("median_flux_by_distance_group", median_flux_by_group)

# Compute rank correlation between distance and flux
rank_correlation_value = rank_correlation(df['solo_position_AU_distance'], df['goes_estimated_mean_flux'])
report("rank_correlation_distance_flux", rank_correlation_value)

# Save the plot
plt.savefig("/outputs/flux_vs_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the distribution of flare latitudes on the Sun when visible from Earth versus when not, to i
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter flares visible from Earth and not visible from Earth
visible_from_earth_flares = df[df['visible_from_earth'] == True]
not_visible_from_earth_flares = df[df['visible_from_earth'] == False]

# Extract latitude for each group
lat_visible = visible_from_earth_flares['hgs_lat'].dropna()
lat_not_visible = not_visible_from_earth_flares['hgs_lat'].dropna()

# Create a Series with group names as index and median latitudes as values
median_latitudes = pd.Series({
    'visible_from_earth': lat_visible.median(),
    'not_visible_from_earth': lat_not_visible.median()
})

# Create a Series with group names as index and counts as values
counts = pd.Series({
    'visible_from_earth': len(lat_visible),
    'not_visible_from_earth': len(lat_not_visible)
})

# Plot: one bar per group showing count and median
plt.figure(figsize=(10, 6))
bar_width = 0.4
index = range(len(median_latitudes))
counts_plot = plt.bar([i - bar_width/2 for i in index], counts.values, width=bar_width, label='Count', align='center', color='skyblue')
median_plot = plt.bar([i + bar_width/2 for i in index], median_latitudes.values, width=bar_width, label='Median Latitude', align='center', color='lightcoral')

plt.title('Distribution of Flare Latitudes: Visible vs. Not Visible from Earth')
plt.xlabel('Group (Visible / Not Visible from Earth)')
plt.ylabel('Value')
plt.xticks([i for i in index], ['Visible from Earth', 'Not Visible from Earth'])
plt.ylim(0, max(counts.max(), 100))
plt.legend()

# Save plot
plt.savefig("/outputs/flare_latitudes_distribution.png")
plt.close()

# Report the counts and median latitudes
report("flare_counts_by_visibility", counts)
report("median_latitude_by_visibility", median_latitudes)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the estimated GOES flux of flares varies with Solar Orbiter's distance from the Sun, and
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

# Select numeric columns for analysis
numeric_cols = [
    'goes_estimated_mean_flux',
    'solo_position_AU_distance',
    'hgs_lat'
]

# Filter rows with valid data for analysis
valid_data = df[numeric_cols].dropna()

# Ensure we have at least one row for plotting
if valid_data.empty:
    raise ValueError("No valid data for plotting found.")

# Create scatter plot with log scale for flux
plt.figure(figsize=(10, 6))
scatter = plt.scatter(
    valid_data['solo_position_AU_distance'],
    valid_data['goes_estimated_mean_flux'],
    s=10,
    alpha=0.6,
    cmap='viridis'
)

# Use logarithmic scale for flux
plt.yscale('log')

# Title and labels
plt.title('GOES Flux vs Solar Orbiter Distance (log scale)')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('GOES Estimated Mean Flux (log scale)')

# Add median of flux in quartiles of distance
distance_quartiles = pd.qcut(valid_data['solo_position_AU_distance'], q=4, labels=False)
flux_medians = valid_data.groupby(distance_quartiles)['goes_estimated_mean_flux'].median()

# Add median lines on plot
for i, median in enumerate(flux_medians):
    plt.axhline(y=median, color='red', linestyle='--', alpha=0.5, linewidth=1)

# Compute rank correlation between distance and flux
rank_corr = rank_correlation(valid_data['solo_position_AU_distance'], valid_data['goes_estimated_mean_flux'])

# Report the correlation and medians
report("rank_correlation_distance_flux", rank_corr)
report("median_flux_by_distance_quartile", flux_medians)

# Save plot
plt.savefig("/outputs/flux_vs_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median GOES-estimated flux and the distribution of flare classes (M/X vs. lower classes)
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define the groups: strong flares (M or X) and others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by is_strong and hgs_lat (only for non-missing values)
filtered_df = df.dropna(subset=['hgs_lat'])

# Separate strong and non-strong flares
strong_flares = filtered_df[filtered_df['is_strong']]
other_flares = filtered_df[~filtered_df['is_strong']]

# Compute median GOES-estimated flux for each group
median_flux = pd.Series({
    'strong': strong_flares['goes_estimated_mean_flux'].median(),
    'other': other_flares['goes_estimated_mean_flux'].median()
})

# Distribution of flare classes (M/X vs. lower classes) across heliographic latitudes
hgs_lat_strong = strong_flares['hgs_lat'].dropna()
hgs_lat_other = other_flares['hgs_lat'].dropna()

# Create a DataFrame for the distribution of hgs_lat (using median and count)
dist_hgs_lat = pd.DataFrame({
    'group': ['strong', 'other'],
    'n_flares': [len(hgs_lat_strong), len(hgs_lat_other)],
    'median_hgs_lat': [hgs_lat_strong.median() if len(hgs_lat_strong) > 0 else np.nan, hgs_lat_other.median() if len(hgs_lat_other) > 0 else np.nan]
})

# Plot: boxplot of hgs_lat by group with proper axis limits and tick positions
plt.figure(figsize=(10, 6))
box_plot = plt.boxplot([
    hgs_lat_strong if len(hgs_lat_strong) > 0 else [],
    hgs_lat_other if len(hgs_lat_other) > 0 else []
], labels=['strong flares', 'other flares'], patch_artist=True)

# Set the x-axis ticks to match the actual groups
plt.xticks(ticks=[1, 2], labels=['strong flares', 'other flares'])

# Set y-axis limits to ensure data fills the plot
y_min = min([hgs_lat_strong.min() if len(hgs_lat_strong) > 0 else 0, hgs_lat_other.min() if len(hgs_lat_other) > 0 else 0]) - 5
y_max = max([hgs_lat_strong.max() if len(hgs_lat_strong) > 0 else 0, hgs_lat_other.max() if len(hgs_lat_other) > 0 else 0]) + 5
plt.ylim(y_min, y_max)

plt.title('Distribution of Heliographic Latitude by Flare Strength')
plt.xlabel('Flare Strength Group')
plt.ylabel('Heliographic Latitude (degrees)')
plt.grid(True, axis='y', alpha=0.3)

# Save the plot
plt.savefig("/outputs/hgs_lat_distribution.png")
plt.close()

# Report median flux and distribution of hgs_lat
report("median_flux_by_group", median_flux)
report("hgs_lat_distribution_summary", dist_hgs_lat)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
