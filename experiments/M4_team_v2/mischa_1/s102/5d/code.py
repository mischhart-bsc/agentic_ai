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
df['year_month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flare_per_month = df['year_month'].value_counts().to_dict()

# Prepare results
results["flares_per_month"] = flare_per_month
results["n_months"] = len(flare_per_month)
results["busiest_month"] = max(flare_per_month, key=flare_per_month.get)
results["busiest_month_count"] = flare_per_month[results["busiest_month"]]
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
    year_df = df[df["start_UTC"].dt.year == year]
    total_flares = len(year_df)
    results["flares_per_year"][year] = total_flares
    
    # Count strong flares (where goes_estimated_mean_class starts with 'M' or 'X')
    strong_flares = year_df[year_df["goes_estimated_mean_class"].str.startswith(("M", "X"))]
    strong_count = len(strong_flares)
    results["n_strong"] += strong_count
    
    # Calculate percentage of strong flares in the year
    if total_flares > 0:
        pct_strong = strong_count / total_flares * 100
        results["pct_strong_per_year"][year] = pct_strong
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
monthly = pd.Series(results['flares_per_month'])
import matplotlib.pyplot as plt

# Create a line plot of monthly flares with tick labels every 6 months
plt.figure(figsize=(12, 6))
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', color='blue')

# Set x-axis ticks every 6 months
tick_months = [i for i in range(0, 61, 6)]
tick_labels = []
base_years = [2021, 2022, 2023, 2024, 2025, 2026]
base_months = [2, 3, 4, 5, 6, 7, 8, 9, 10, 11]
for i, idx in enumerate(tick_months):
    year = base_years[i // 10]
    month = base_months[idx % 10] if idx % 10 < 10 else base_months[9]
    tick_labels.append(f"{year}-{month:02d}")

plt.xticks(tick_months, tick_labels, rotation=45)

# Set title and labels
plt.title("Monthly Number of Solar Flares (February 2021 to February 2026)", fontsize=14)
plt.xlabel("Month", fontsize=12)
plt.ylabel("Number of Flares", fontsize=12)

# Improve layout and save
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
share.plot(kind='bar', color='skyblue', edgecolor='navy', linewidth=1.2)
plt.title('Share of Strong Flares by Year', fontsize=14, pad=20)
plt.xlabel('Year', fontsize=12)
plt.ylabel('Percentage of Strong Flares', fontsize=12)
plt.ylim(0, 10)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.xticks(rotation=0, fontsize=10)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show the distribution of flare strength classes (M/X vs. lower) and their relationship to the 4-10 k
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define strong flares
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by strength and compute median 4-10 keV count rate
strength_groups = df.groupby('is_strong')[['4-10 keV']].median()

# Create a Series with group names as index
median_4_10_kev = pd.Series(
    {
        'strong': strength_groups.loc[True]['4-10 keV'],
        'non-strong': strength_groups.loc[False]['4-10 keV']
    }
)

# Count number of flares in each group
flare_counts = pd.Series({
    'strong': df[df['is_strong']].shape[0],
    'non-strong': df[~df['is_strong']].shape[0]
})

# Prepare the result for reporting
result_series = pd.DataFrame({
    'flare_count': flare_counts,
    'median_4_10_kev': median_4_10_kev
})

report("flare_strength_distribution", result_series)

# Plot: one boxplot per group for 4-10 keV
plt.figure(figsize=(10, 6))
plt.boxplot([
    df[df['is_strong']]['4-10 keV'],
    df[~df['is_strong']]['4-10 keV']
], labels=['Strong flares (M/X)', 'Non-strong flares (B/C)'], patch_artist=True)

plt.title('Distribution of 4-10 keV Count Rate by Flare Strength')
plt.ylabel('4-10 keV Count Rate')
plt.xlabel('Flare Strength Group')
plt.grid(True, axis='y', linestyle='--', alpha=0.7)

plt.savefig("/outputs/flare_strength_vs_4_10_kev.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the distribution of flare positions (hpc_x_solo) across different Solar Orbiter distances (solo
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the columns for plotting
x_col = 'hpc_x_solo'
y_col = 'solo_position_AU_distance'

# Create a scatter plot with logarithmic y-axis
plt.figure(figsize=(12, 8))
scatter = plt.scatter(df[x_col], df[y_col], s=1, alpha=0.6, c=df[y_col], cmap='viridis', edgecolors='none')

# Set logarithmic y-axis
plt.yscale('log')

# Labels and title
plt.title('Distribution of Flare Positions (hpc_x_solo) by Solar Orbiter Distance (AU)')
plt.xlabel('Flare Position (arcseconds from disk center)')
plt.ylabel('Solar Orbiter Distance from Sun (AU) - Log Scale')

# Compute rank correlation between hpc_x_solo and solo_position_AU_distance
rank_corr = rank_correlation(df[x_col], df[y_col])

# Use pd.qcut to divide the data into 4 equal groups based on solo_position_AU_distance
qcut_groups = pd.qcut(df[y_col], q=4, labels=False, duplicates='drop')
median_by_group = df[x_col].groupby(qcut_groups).median()

# Report the rank correlation and median values
report("rank_correlation_hpc_x_solo_vs_distance", rank_corr)
report("median_hpc_x_solo_by_distance_quartile", median_by_group)

# Save the plot
plt.savefig("/outputs/flares_position_vs_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the average 4-10 keV emission for each GOES class group, stratified by Solar Orbiter's dista
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the columns to use
goes_flux_col = 'goes_estimated_mean_flux'
distance_col = 'solo_position_AU_distance'

# Ensure the data is numeric and filter for valid values
df_filtered = df.dropna(subset=[goes_flux_col, distance_col])

# Create a scatter plot with logarithmic y-axis (goes_flux_col)
plt.figure(figsize=(10, 6))
plt.scatter(df_filtered[distance_col], df_filtered[goes_flux_col], s=1, alpha=0.6)

# Set logarithmic y-axis to handle the wide range of flux values
plt.yscale('log')

# Labels and title
plt.title('Average 4-10 keV Emission vs Solar Orbiter Distance from Sun')
plt.xlabel('Solar Orbiter Distance (AU)')
plt.ylabel('GOES-Equivalent Flux (log scale)')

# Add median values in four equally sized groups of distance
distance_groups = pd.qcut(df_filtered[distance_col], q=4, labels=False)
flux_by_group = df_filtered.groupby(distance_groups)[goes_flux_col].median()

# Report the medians of flux in the four distance groups
report("median_flux_by_distance_group", flux_by_group)

# Compute rank correlation between distance and flux
rank_corr = rank_correlation(df_filtered[distance_col], df_filtered[goes_flux_col])
report("rank_correlation_distance_flux", rank_corr)

# Save plot
plt.savefig("/outputs/scatter_flux_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Check whether flares occurring on the far side of the Sun (as seen from Earth) are more likely to be
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the condition for strong flares
def is_strong_class(class_name):
    return class_name.startswith('M') or class_name.startswith('X')

# Group flares by whether they occur on the far side of the Sun (visible_from_earth == 'far')
df['far_side'] = df['visible_from_earth'].apply(lambda x: x == 'far' if pd.notna(x) else False)

# Filter rows for strong and non-strong flares
strong_flares = df[df['goes_estimated_mean_class'].apply(is_strong_class)]
other_flares = df[~df['goes_estimated_mean_class'].apply(is_strong_class)]

# Create a DataFrame with grouped data for both strong and non-strong flares
# We use the position (hpc_x_solo) and distance (solo_position_AU_distance) as the quantities
grouped_data = pd.DataFrame({
    'group': ['strong', 'other'],
    'count': [len(strong_flares), len(other_flares)],
    'median_hpc_x_solo': [strong_flares['hpc_x_solo'].median() if len(strong_flares) > 0 else 0,
                          other_flares['hpc_x_solo'].median() if len(other_flares) > 0 else 0],
    'median_solo_distance': [strong_flares['solo_position_AU_distance'].median() if len(strong_flares) > 0 else 0,
                             other_flares['solo_position_AU_distance'].median() if len(other_flares) > 0 else 0]
})

# Prepare the Series with group names as index
grouped_series = pd.Series({
    'count': grouped_data['count'],
    'median_hpc_x_solo': grouped_data['median_hpc_x_solo'],
    'median_solo_distance': grouped_data['median_solo_distance']
}, name='grouped_stats')

# Plot: one bar per group for count and median values
fig, ax = plt.subplots(figsize=(10, 6))

# Define the groups and their values
groups = ['strong', 'other']
values_count = grouped_data['count']
values_hpc_x = grouped_data['median_hpc_x_solo']
values_distance = grouped_data['median_solo_distance']

# Bar plot for count
bar_width = 0.3
index = range(len(groups))
ax.bar(index, values_count, bar_width, label='Count', color='skyblue', edgecolor='black')
ax.bar([i + bar_width for i in index], values_hpc_x, bar_width, label='Median hpc_x_solo', color='lightcoral', edgecolor='black', alpha=0.7)
ax.bar([i + 2*bar_width for i in index], values_distance, bar_width, label='Median solo_distance', color='lightgreen', edgecolor='black', alpha=0.7)

ax.set_xticks([i + bar_width for i in index])
ax.set_xticklabels(groups)
ax.set_xlabel('Flare Group')
ax.set_ylabel('Value')
ax.set_title('Distribution of Flares by Group: Count, Median hpc_x_solo, and Median Solo Distance')
ax.legend()

plt.tight_layout()

# Save the plot
plt.savefig("/outputs/flare_group_analysis.png")
plt.close()

# Hand over the computed Series
report("grouped_stats", grouped_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
