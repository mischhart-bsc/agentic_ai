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
# Extract the start_UTC column and convert to calendar month
df['start_UTC_month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flare_monthly_count = df['start_UTC_month'].value_counts().to_dict()

# Create the result dictionary
results["flares_per_month"] = flare_monthly_count
results["n_months"] = len(flare_monthly_count)
results["busiest_month"] = max(flare_monthly_count, key=flare_monthly_count.get)
results["busiest_month_count"] = flare_monthly_count[results["busiest_month"]]

# Report the numbers
report("flares_per_month", flare_monthly_count)
report("n_months", results["n_months"])
report("busiest_month", results["busiest_month"])
report("busiest_month_count", results["busiest_month_count"])
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Count all flares and the strong flares per calendar year, for every year in the data.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Count flares and strong flares per year
results["flares_per_year"] = {}
results["n_strong"] = 0
results["pct_strong_per_year"] = {}

# Extract year from start_UTC and group by year
df_yearly = df.groupby(df['start_UTC'].dt.year)

# Count total flares per year
for year in df_yearly.groups.keys():
    year_data = df[df['start_UTC'].dt.year == year]
    total_flares = len(year_data)
    results["flares_per_year"][year] = total_flares
    
    # Count strong flares (GOES class starts with M or X)
    strong_flares = year_data[year_data['goes_estimated_mean_class'].str.startswith('M') | year_data['goes_estimated_mean_class'].str.startswith('X')]
    strong_count = len(strong_flares)
    results["n_strong"] += strong_count
    results["pct_strong_per_year"][year] = (strong_count / total_flares) * 100 if total_flares > 0 else 0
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
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', linewidth=2, markersize=4)
plt.title("Monthly Number of Solar Flares (February 2021 to February 2026)")
plt.xlabel("Month")
plt.ylabel("Number of Flares")
plt.xticks(ticks=monthly.index[::6], labels=[m.split('-')[0] + '-' + m.split('-')[1] for m in monthly.index[::6]], rotation=45, fontsize=10)
plt.grid(True, alpha=0.3)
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
plt.title('Share of Strong Flares by Year', fontsize=14, fontweight='bold', pad=20)
plt.xlabel('Year', fontsize=12, labelpad=10)
plt.ylabel('Percentage of Strong Flares', fontsize=12, labelpad=10)
plt.ylim(0, 10)  # Ensure visibility and clarity
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the distribution of strong flares (M/X-class) by Solar Orbiter's distance from the Sun, show
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Compute distribution of strong flares by Solar Orbiter's distance from the Sun
# Group flares by whether they are strong (M/X-class) or not
strong_mask = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')
strong_flares = df[strong_mask]
other_flares = df[~strong_mask]

# Extract solo_position_AU_distance for both groups
distance_strong = strong_flares['solo_position_AU_distance']
distance_other = other_flares['solo_position_AU_distance']

# Count flares in each group
n_strong = len(strong_flares)
n_other = len(other_flares)

# Compute median distance for each group
median_strong = distance_strong.median()
median_other = distance_other.median()

# Create a Series with group names as index
distribution = pd.Series({
    'strong': median_strong,
    'other': median_other
})

# Report the numbers
report("median_solo_distance_by_group", distribution)

# Plot: one bar per group showing median distance
plt.figure(figsize=(8, 6))
groups = ['strong', 'other']
median_vals = [median_strong, median_other]
plt.bar(groups, median_vals, color=['red', 'blue'])
plt.title('Median Solar Orbiter Distance from Sun by Flare Strength Group')
plt.xlabel('Flare Group')
plt.ylabel('Median Distance (AU)')
plt.ylim(0, 1.1)
plt.savefig("/outputs/median_distance_by_group.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the correlation between 4-10 keV and 10-15 keV counts to understand how the intensity of lower-
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import numpy as np
import matplotlib.pyplot as plt

# Extract the 4-10 keV and 10-15 keV columns
data_4_10 = df['4-10 keV'].dropna()
data_10_15 = df['10-15 keV'].dropna()

# Logarithm of the values for visualization
log_4_10 = np.log10(data_4_10)
log_10_15 = np.log10(data_10_15)

# Plot histogram of the logarithm of 4-10 keV and 10-15 keV
plt.figure(figsize=(10, 6))
plt.hist([log_4_10, log_10_15], bins=50, alpha=0.7, label=['4-10 keV (log10)', '10-15 keV (log10)'], color=['blue', 'orange'])
plt.title('Logarithmic Distribution of 4-10 keV and 10-15 keV Counts')
plt.xlabel('Log₁₀ (X-ray Counts)')
plt.ylabel('Frequency')
plt.legend()
plt.grid(True, alpha=0.3)

# Add statistical summary as a report
stats = {
    'count': [len(log_4_10), len(log_10_15)],
    'min': [np.min(log_4_10), np.min(log_10_15)],
    'q1': [np.percentile(log_4_10, 25), np.percentile(log_10_15, 25)],
    'median': [np.median(log_4_10), np.median(log_10_15)],
    'q3': [np.percentile(log_4_10, 75), np.percentile(log_10_15, 75)],
    'max': [np.max(log_4_10), np.max(log_10_15)]
}

report("logarithmic_distribution_stats", pd.DataFrame(stats, index=['4-10 keV', '10-15 keV']))

# Save the plot
plt.savefig("/outputs/logarithmic_distribution_histogram.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the distribution of flare latitudes (hgs_lat) for flares visible from Earth versus those not
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter flares visible from Earth and not visible from Earth
visible_earth = df[df['visible_from_earth'] == True]
not_visible_earth = df[df['visible_from_earth'] == False]

# Extract hgs_lat for both groups
hgs_lat_visible = visible_earth['hgs_lat'].dropna()
hgs_lat_not_visible = not_visible_earth['hgs_lat'].dropna()

# Create a Series for each group: count and median of hgs_lat
group_data = {
    'visible_from_earth': pd.Series({
        'count': len(hgs_lat_visible),
        'median': hgs_lat_visible.median()
    }),
    'not_visible_from_earth': pd.Series({
        'count': len(hgs_lat_not_visible),
        'median': hgs_lat_not_visible.median()
    })
}

# Create a DataFrame with group names as index
group_summary = pd.DataFrame(group_data).T

# Plot: one boxplot per group
plt.figure(figsize=(10, 6))
box_plot = plt.boxplot([
    hgs_lat_visible.dropna(),
    hgs_lat_not_visible.dropna()
], labels=['Visible from Earth', 'Not Visible from Earth'], patch_artist=True)

plt.title('Distribution of Flare Latitudes by Visibility from Earth')
plt.xlabel('Visibility from Earth')
plt.ylabel('Heliographic Latitude (degrees)')
plt.grid(True, axis='y', alpha=0.3)

# Save the plot
plt.savefig("/outputs/flare_latitude_by_visibility.png")
plt.close()

# Report the summary
report("flare_latitude_summary", group_summary)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the median heliographic latitude of strong flares for flares visible from Earth versus those
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the condition for strong flares
df_filtered = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]

# Group by visibility and compute median heliographic latitude for strong flares
strong_visible = df_filtered[df_filtered['visible_from_earth'] == True]['hgs_lat']
strong_not_visible = df_filtered[df_filtered['visible_from_earth'] == False]['hgs_lat']

# All other flares (non-strong)
other_visible = df[~((df['goes_estimated_mean_class'].str.startswith('M')) | (df['goes_estimated_mean_class'].str.startswith('X')))] \
                [df['visible_from_earth'] == True]['hgs_lat']
other_not_visible = df[~((df['goes_estimated_mean_class'].str.startswith('M')) | (df['goes_estimated_mean_class'].str.startswith('X')))] \
                    [df['visible_from_earth'] == False]['hgs_lat']

# Prepare the data for plotting: one series per group
groups = ['Strong flares, visible from Earth', 'Strong flares, not visible from Earth', 
          'Other flares, visible from Earth', 'Other flares, not visible from Earth']

medians = [
    strong_visible.median() if len(strong_visible) > 0 else None,
    strong_not_visible.median() if len(strong_not_visible) > 0 else None,
    other_visible.median() if len(other_visible) > 0 else None,
    other_not_visible.median() if len(other_not_visible) > 0 else None
]

counts = [
    len(strong_visible),
    len(strong_not_visible),
    len(other_visible),
    len(other_not_visible)
]

# Create a DataFrame with group names and values
data = pd.DataFrame({
    'group': groups,
    'count': counts,
    'median_heliographic_latitude': medians
})

# Plot: boxplot of median heliographic latitude per group
plt.figure(figsize=(10, 6))
box_data = [
    strong_visible.dropna() if len(strong_visible) > 0 else [],
    strong_not_visible.dropna() if len(strong_not_visible) > 0 else [],
    other_visible.dropna() if len(other_visible) > 0 else [],
    other_not_visible.dropna() if len(other_not_visible) > 0 else []
]

plt.boxplot(box_data, labels=groups, patch_artist=True)
plt.title('Median Heliographic Latitude of Flares by Visibility and Strength Group')
plt.xlabel('Flare Group')
plt.ylabel('Heliographic Latitude (degrees)')
plt.ylim(-90, 90)

# Save the plot
plt.savefig("/outputs/heliographic_latitude_by_group.png")
plt.close()

# Report the series with group names and values
report("median_heliographic_latitude_by_group", data[['group', 'count', 'median_heliographic_latitude']])
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the distribution of 4-10 keV counts for flares by heliographic latitude and GOES class, to s
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the groups: strong flares (GOES class starts with 'M' or 'X') and others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Filter out rows with missing hgs_lat
df_filtered = df.dropna(subset=['hgs_lat'])

# Group by 'is_strong' and 'hgs_lat', then compute median of 4-10 keV and count
grouped = df_filtered.groupby(['is_strong', 'hgs_lat'], observed=False).agg({
    '4-10 keV': ['median', 'count']
}).reset_index()

# Rename columns for clarity
grouped.columns = ['is_strong', 'hgs_lat', 'median_4_10_keV', 'count']

# Convert 'is_strong' to a string for the index
grouped['group_name'] = grouped['is_strong'].map({True: 'Strong', False: 'Weaker'})

# Create a pivot table to show median 4-10 keV and count by group and latitude
pivot_median = grouped.pivot_table(
    values='median_4_10_keV',
    index='group_name',
    columns='hgs_lat',
    aggfunc='mean'
)

pivot_count = grouped.pivot_table(
    values='count',
    index='group_name',
    columns='hgs_lat',
    aggfunc='sum'
)

# Select only latitudes that have at least 5 flares in either group
latitudes = pivot_median.columns[pivot_median.sum(axis=0) >= 5]

# Fallback to a single latitude if none found
if len(latitudes) == 0:
    latitudes = [0]

# Create a plot for median 4-10 keV by group and latitude
plt.figure(figsize=(12, 8))

# Only plot latitudes with meaningful data
bar_width = 0.35
n_latitudes = len(latitudes)
index = ['Strong', 'Weaker']
x_positions = range(n_latitudes)

# Plot each latitude as a pair of bars
for i, lat in enumerate(latitudes):
    med_strong = pivot_median.loc['Strong', lat]
    med_weaker = pivot_median.loc['Weaker', lat]
    
    # Only plot if values are not NaN
    if pd.notna(med_strong) and pd.notna(med_weaker):
        plt.bar(i, med_strong, width=bar_width, label=f'Strong @ {lat}°', alpha=0.8, color='red', edgecolor='black', linewidth=0.5)
        plt.bar(i + bar_width, med_weaker, width=bar_width, label=f'Weaker @ {lat}°', alpha=0.8, color='blue', edgecolor='black', linewidth=0.5)

# Add count labels on top of each bar
for i, lat in enumerate(latitudes):
    count_strong = pivot_count.loc['Strong', lat]
    count_weaker = pivot_count.loc['Weaker', lat]
    if pd.notna(count_strong) and pd.notna(count_weaker):
        plt.text(i, med_strong + 1000, f'{int(count_strong)}', ha='center', va='bottom', fontsize=8, color='red', fontweight='bold')
        plt.text(i + bar_width, med_weaker + 1000, f'{int(count_weaker)}', ha='center', va='bottom', fontsize=8, color='blue', fontweight='bold')

# Safe ylim: find the maximum median value across all latitudes and groups
all_medians = pivot_median.values.flatten()
valid_medians = [x for x in all_medians if pd.notna(x)]
if len(valid_medians) == 0:
    max_median = 0
else:
    max_median = max(valid_medians)

# Set the y-axis limit safely
plt.ylim(0, max_median * 1.5)

plt.title('Median 4-10 keV Counts by Flare Strength and Heliographic Latitude')
plt.xlabel('Heliographic Latitude (°)')
plt.ylabel('Median 4-10 keV (counts)')
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.legend(title='Flare Type', bbox_to_anchor=(1.05, 1), loc='upper left')
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/median_4_10_keV_by_strength_and_latitude.png")
plt.close()

# Report the summary of median and count per group and latitude
report("median_4_10_keV_by_strength_and_latitude", pivot_median)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
