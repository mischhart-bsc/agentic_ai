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
# Extract the month from start_UTC and count flares per month
df['month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flare_counts = df['month'].value_counts().to_dict()

# Create the result dictionary
results["flares_per_month"] = flare_counts
results["n_months"] = len(flare_counts)
results["busiest_month"] = max(flare_counts, key=flare_counts.get)
results["busiest_month_count"] = flare_counts[results["busiest_month"]]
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
    year_mask = df["start_UTC"].dt.year == year
    total_flares = len(df[year_mask])
    results["flares_per_year"][year] = total_flares
    
    # Filter strong flares: goes_estimated_mean_class starts with 'M' or 'X'
    strong_mask = (df["goes_estimated_mean_class"].str.startswith('M')) | (df["goes_estimated_mean_class"].str.startswith('X'))
    strong_in_year = df[year_mask & strong_mask]
    strong_count = len(strong_in_year)
    results["n_strong"] += strong_count
    results["pct_strong_per_year"][year] = (strong_count / total_flares) * 100 if total_flares > 0 else 0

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
s = pd.Series(results['flares_per_month'])
plt.figure(figsize=(10, 4))
plt.plot(range(len(s)), s.values)
plt.xticks(range(0, len(s), 6), s.index[::6], rotation=45)
plt.title('Flares per month')
plt.xlabel('Month')
plt.ylabel('Number of flares')
plt.tight_layout()
plt.savefig('/outputs/fallback_month.png')
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a bar plot of the Series `share` (index: year as text, values: percent of strong flares) for al
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
s = pd.Series(results['pct_strong_per_year'])
plt.figure(figsize=(8, 4))
plt.bar(s.index, s.values)
plt.title('Share of strong flares per year')
plt.xlabel('Year')
plt.ylabel('Percent of all flares')
plt.tight_layout()
plt.savefig('/outputs/fallback_year.png')
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the distribution of flare strength (by GOES class) relates to the 4-10 keV X-ray count rate
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define groups: strong flares (starts with M or X) and all others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Select numeric column: 4-10 keV (already int, no missing)
column_name = '4-10 keV'

# Extract data for each group
strong_data = df[df['is_strong']][column_name]
other_data = df[~df['is_strong']][column_name]

# Compute median and count per group
group_medians = pd.Series({
    'strong': strong_data.median(),
    'other': other_data.median()
})

group_counts = pd.Series({
    'strong': len(strong_data),
    'other': len(other_data)
})

# Create a DataFrame with the results for reporting
strength_distribution = pd.DataFrame({
    'count': group_counts,
    'median_4_10_kev': group_medians
}).T

# Plot: box plot for comparison
plt.figure(figsize=(10, 6))
box_plot = plt.boxplot([
    strong_data,
    other_data
], labels=['Strong Flares (M/X)', 'All Other Flares'], patch_artist=True)

plt.title('Distribution of 4-10 keV X-ray Count Rate by Flare Strength Group')
plt.xlabel('Flare Strength Group')
plt.ylabel('4-10 keV X-ray Count Rate')
plt.grid(True, axis='y', alpha=0.3)

# Save plot
plt.savefig("/outputs/strength_vs_4_10_kev.png")
plt.close()

# Report the computed numbers
report("strength_distribution", strength_distribution)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the distance of Solar Orbiter from the Sun influences the measured flare position accura
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Select numeric columns for analysis: solo_position_AU_distance and hpc_x_solo
x_col = 'solo_position_AU_distance'
y_col = 'hpc_x_solo'

# Ensure we only use numeric data
df_numeric = df[[x_col, y_col]].dropna()

# Compute rank correlation between the two columns
rank_corr = rank_correlation(df_numeric[x_col], df_numeric[y_col])

# Create quartiles of solo_position_AU_distance for grouping
df_numeric['quartile'] = pd.qcut(df_numeric[x_col], q=4, labels=False, duplicates='drop')

# Compute median of hpc_x_solo in each quartile
median_hpc_x_by_quartile = df_numeric.groupby('quartile')[y_col].median()

# Prepare the plot
plt.figure(figsize=(10, 6))
plt.scatter(df_numeric[x_col], df_numeric[y_col], s=1, alpha=0.6, label='Flare data points')
plt.xscale('log')
plt.yscale('log')
plt.title('Flare Position Accuracy vs. Solar Orbiter Distance from Sun (x-direction)')
plt.xlabel('Solar Orbiter Distance from Sun (AU) - Log Scale')
plt.ylabel('Flare Position (arcseconds) - Log Scale')
plt.grid(True, which="both", ls="--", alpha=0.3)

# Add median values as points
for i, (q, median_val) in enumerate(median_hpc_x_by_quartile.items()):
    plt.axhline(y=median_val, color='red', linestyle='--', linewidth=1, alpha=0.7)
    plt.text(0.05, 0.95 - i * 0.15, f'Q{i+1} median: {median_val:.3f}', 
             transform=plt.gca().transAxes, fontsize=8, verticalalignment='center', 
             bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.8))

# Save the plot
plt.savefig("/outputs/hpc_x_vs_solo_distance_log.png")
plt.close()

# Report computed values
report("rank_correlation_hpc_x_solo", rank_corr)
report("median_hpc_x_by_quartile", median_hpc_x_by_quartile)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the median flare positions (hpc_x_solo and hpc_y_solo) in the far-side (visible_from_earth =
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Filter data by visibility side
near_side = df[df['visible_from_earth'] == True]
far_side = df[df['visible_from_earth'] == False]

# Group by visibility side and compute median positions and count
grouped = pd.DataFrame({
    'group': ['near-side', 'far-side'],
    'count': [len(near_side), len(far_side)],
    'median_hpc_x': [near_side['hpc_x_solo'].median() if len(near_side) > 0 else None, far_side['hpc_x_solo'].median() if len(far_side) > 0 else None],
    'median_hpc_y': [near_side['hpc_y_solo'].median() if len(near_side) > 0 else None, far_side['hpc_y_solo'].median() if len(far_side) > 0 else None]
})

# Plot: boxplot of median hpc_x and hpc_y by group
plt.figure(figsize=(12, 6))

# Create a subplot for hpc_x
plt.subplot(1, 2, 1)
box_x = [near_side['hpc_x_solo'], far_side['hpc_x_solo']]
plt.boxplot(box_x, labels=['near-side', 'far-side'], patch_artist=True)
plt.title('Median Flare Position (hpc_x_solo) by Visibility Side')
plt.xlabel('Visibility Side')
plt.ylabel('hpc_x_solo (arcseconds)')
plt.grid(axis='y', alpha=0.3)

# Create a subplot for hpc_y
plt.subplot(1, 2, 2)
box_y = [near_side['hpc_y_solo'], far_side['hpc_y_solo']]
plt.boxplot(box_y, labels=['near-side', 'far-side'], patch_artist=True)
plt.title('Median Flare Position (hpc_y_solo) by Visibility Side')
plt.xlabel('Visibility Side')
plt.ylabel('hpc_y_solo (arcseconds)')
plt.grid(axis='y', alpha=0.3)

# Adjust layout and save
plt.tight_layout()
plt.savefig("/outputs/flare_position_by_visibility_side.png")
plt.close()

# Report the computed series
report("median_positions_by_visibility", grouped)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the distribution of flare positions on the Earth-facing side (visible_from_earth=True) and t
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the groups: strong flares (goes_estimated_mean_class starts with M or X) and all other flares
strong_mask = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')
other_mask = ~strong_mask

# Group by visible_from_earth and goes_estimated_mean_class
grouped = df.groupby(['visible_from_earth', 'goes_estimated_mean_class'])

# Create a DataFrame to store the results: count and median of hpc_x_earth for each group
result_data = []

for (visible, class_), group in grouped:
    count = len(group)
    median_hpc_x = group['hpc_x_earth'].median() if not group['hpc_x_earth'].empty else None
    result_data.append({
        'visible_from_earth': visible,
        'goes_class': class_,
        'count': count,
        'median_hpc_x': median_hpc_x
    })

# Convert to DataFrame
result_df = pd.DataFrame(result_data)

# Pivot to have one row per (visible_from_earth, goes_estimated_mean_class)
result_pivot = result_df.pivot_table(
    index=['visible_from_earth', 'goes_estimated_mean_class'],
    values=['count', 'median_hpc_x'],
    aggfunc={'count': 'sum', 'median_hpc_x': 'median'}
)

# Prepare the Series for report: one Series per group with group names as index
group_names = result_pivot.index.tolist()
group_series = pd.Series(dtype='float')

# Construct the final series with the median values for each group
group_series = pd.Series(
    result_pivot['median_hpc_x'].reset_index(name='median_hpc_x').set_index(['visible_from_earth', 'goes_estimated_mean_class'])['median_hpc_x']
)

# Report the distribution of median hpc_x_earth per group
report("distribution_median_hpc_x_earth_by_group", group_series)

# Plot: one bar per group (visible_from_earth and goes_estimated_mean_class)
plt.figure(figsize=(12, 8))
ax = plt.subplot()

# Create a list of group names
groups = result_pivot.index.tolist()

# Create a bar plot with proper labels
bar_positions = range(len(groups))
labels = [f"{v} - {c}" for v, c in groups]

# Extract median values
medians = result_pivot['median_hpc_x'].values

# Plot bars
ax.bar(bar_positions, medians, align='center', alpha=0.8)

# Labels and title
ax.set_xlabel('Flare Group (visible_from_earth, goes_estimated_mean_class)')
ax.set_ylabel('Median hpc_x_earth (Earth-view position)')
ax.set_title('Median hpc_x_earth by Flare Visibility and GOES Class')
ax.set_xticks(bar_positions)
ax.set_xticklabels(labels, rotation=45)

# Ensure the plot is visible
plt.tight_layout()

# Save plot
plt.savefig("/outputs/distribution_median_hpc_x_earth_by_group.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
