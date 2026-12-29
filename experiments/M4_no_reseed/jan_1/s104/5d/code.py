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
# Count flares per calendar month based on start_UTC
df['start_UTC'] = pd.to_datetime(df['start_UTC'])
df['year_month'] = df['start_UTC'].dt.to_period('M')

flares_per_month = df['year_month'].value_counts().to_dict()

# Convert period to string format "YYYY-MM"
month_dict = {str(period): count for period, count in flares_per_month.items()}

# Find the busiest month
n_months = len(flares_per_month)
busiest_month = max(month_dict, key=month_dict.get)
busiest_month_count = month_dict[busiest_month]

results["flares_per_month"] = month_dict
results["n_months"] = n_months
results["busiest_month"] = busiest_month
results["busiest_month_count"] = busiest_month_count

report("flares_per_month", month_dict)
report("n_months", n_months)
report("busiest_month", busiest_month)
report("busiest_month_count", busiest_month_count)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Decide from results["pct_strong_per_year"] whether the share of strong flares rises from each year t
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
results["strong_share_increasing"] = True

# Correctly access the existing results dictionary
years = [2022, 2023, 2024, 2025]
yearly_pct_strong = results.get("pct_strong_per_year", {})

# Extract yearly percentages, default to 0 if missing
pct_values = [yearly_pct_strong.get(f"{year}", 0) for year in years]

# Check if each year's percentage is strictly greater than the previous one
for i in range(1, len(pct_values)):
    if pct_values[i] <= pct_values[i - 1]:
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
plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45, fontsize=10)
plt.grid(True, alpha=0.3)
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/flares_per_month_lineplot.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the distribution of flare classes (strong vs. weak) relates to the 4-10 keV count rate, rev
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the groups: strong flares (starts with M or X) and weak flares (others)
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Extract the 4-10 keV count rate for each group
strong_flares = df[df['is_strong']]['4-10 keV']
weak_flares = df[~df['is_strong']]['4-10 keV']

# Create a Series with group names as index and median 4-10 keV as values
median_4_10_kev = pd.Series({
    'strong': strong_flares.median() if len(strong_flares) > 0 else 0,
    'weak': weak_flares.median() if len(weak_flares) > 0 else 0
})

# Create a Series with group names as index and count of flares as values
count_flares = pd.Series({
    'strong': len(strong_flares),
    'weak': len(weak_flares)
})

# Plot: boxplot for the 4-10 keV count rate by group
plt.figure(figsize=(10, 6))
box_plot = plt.boxplot([
    strong_flares if len(strong_flares) > 0 else [],
    weak_flares if len(weak_flares) > 0 else []
], labels=['strong', 'weak'], patch_artist=True)

plt.title('Distribution of 4-10 keV Count Rate by Flare Strength')
plt.xlabel('Flare Strength Group')
plt.ylabel('4-10 keV Count Rate')
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Save the plot
plt.savefig("/outputs/flare_strength_vs_4_10_keV.png")
plt.close()

# Report the counts and medians
report("flare_count_by_group", count_flares)
report("median_4_10_keV_by_group", median_4_10_kev)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the distance of Solar Orbiter from the Sun affects the observed flare position accuracy,
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Select numeric columns for analysis
numeric_columns = [col for col in df.columns if pd.api.types.is_numeric_dtype(df[col])]

# Choose two columns: solo_position_AU_distance and hpc_x_solo
distance_col = 'solo_position_AU_distance'
x_position_col = 'hpc_x_solo'

# Filter out rows where either column has missing values
valid_rows = df.dropna(subset=[distance_col, x_position_col])

# Create scatter plot
plt.figure(figsize=(10, 6))
plt.scatter(valid_rows[distance_col], valid_rows[x_position_col], s=1, alpha=0.6)

# Logarithmic axis for x_position_col (hpc_x_solo)
plt.xscale('log')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('Flare Position (x-direction, arcseconds)')
plt.title('Flare Position Accuracy vs. Solar Orbiter Distance from Sun')

# Compute rank correlation between distance and x-position
rank_corr = rank_correlation(valid_rows[distance_col], valid_rows[x_position_col])

# Divide data into 4 equal groups based on distance
distance_quartiles = pd.qcut(valid_rows[distance_col], q=4, duplicates='drop')
x_position_by_group = valid_rows[x_position_col].groupby(distance_quartiles).median()

# Report the rank correlation and median x-position by quartile
report("rank_correlation_distance_x_position", rank_corr)
report("median_hpc_x_solo_by_distance_quartile", x_position_by_group)

# Save plot
plt.savefig("/outputs/flare_position_accuracy_vs_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the average 4-10 keV intensity of strong flares (M or X class) grouped by Solar Orbiter's di
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter strong flares (M or X class)
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Group by solar orbiter distance and compute median 4-10 keV and count for strong flares
strong_grouped = strong_flares.groupby('solo_position_AU_distance').agg({
    '4-10 keV': 'median',
    'goes_estimated_mean_class': 'count'
}).rename(columns={'goes_estimated_mean_class': 'count'})

# All other flares (not strong)
other_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Group by solar orbiter distance and compute median 4-10 keV and count for other flares
other_grouped = other_flares.groupby('solo_position_AU_distance').agg({
    '4-10 keV': 'median',
    'goes_estimated_mean_class': 'count'
}).rename(columns={'goes_estimated_mean_class': 'count'})

# Combine results into a DataFrame with distance groups as index
result_df = pd.concat([
    strong_grouped[['4-10 keV', 'count']].reset_index(),
    other_grouped[['4-10 keV', 'count']].reset_index()
], ignore_index=True)

# Add a column to distinguish between strong and other flares
result_df['flare_type'] = ['strong'] * len(strong_grouped) + ['other'] * len(other_grouped)

# Pivot to have one row per distance group with flare type as column
result_pivot = result_df.pivot_table(
    index='solo_position_AU_distance',
    columns='flare_type',
    values=['4-10 keV', 'count'],
    aggfunc='first'
)

# Create a plot with one bar per group (strong and other) showing median intensity and count
plt.figure(figsize=(12, 6))
groups = ['strong', 'other']
# Get median values per group (across distance groups)
median_strong = strong_grouped['4-10 keV'].median()
median_other = other_grouped['4-10 keV'].median()
count_strong = strong_grouped['count'].sum()
count_other = other_grouped['count'].sum()

# Create a DataFrame for plotting with two values per group: median intensity and count
plot_data = pd.DataFrame({
    'flare_type': groups,
    'median_4_10_keV': [median_strong, median_other],
    'count': [count_strong, count_other]
})

# Plot with two bars per group (intensity and count)
bar_width = 0.35
x = range(len(groups))
plt.bar(x, plot_data['median_4_10_keV'], width=bar_width, label='Median 4-10 keV Intensity', color=['skyblue', 'lightcoral'])
plt.bar([i + bar_width for i in x], plot_data['count'], width=bar_width, label='Number of Flares', color=['lightblue', 'pink'], alpha=0.8)

plt.title('Median 4-10 keV Intensity and Number of Flares by Group')
plt.xlabel('Flare Type Group')
plt.ylabel('Value')
plt.xticks([i + bar_width/2 for i in x], groups)
plt.legend()

# Set y-axis limits to show data clearly
y_max = max(max(plot_data['median_4_10_keV']), max(plot_data['count'])) * 1.1
plt.ylim(0, y_max)

# Add value labels on top of bars
for i, (median, count) in enumerate(zip(plot_data['median_4_10_keV'], plot_data['count'])):
    plt.text(i + bar_width/2, median + 0.01, f'{median:.2f}', ha='center', va='bottom', fontsize=10)
    plt.text(i + bar_width/2 + bar_width, count + 5, f'{count}', ha='center', va='bottom', fontsize=10)

# Save plot
plt.savefig("/outputs/median_4_10_keV_and_count_by_flare_type.png")
plt.close()

# Report the median values by group (only the median, not per distance) and the count
report("median_4_10_keV_and_count_by_flare_type", pd.DataFrame({
    'flare_type': ['strong', 'other'],
    'median_4_10_keV': [strong_grouped['4-10 keV'].median(), other_grouped['4-10 keV'].median()],
    'count': [strong_grouped['count'].sum(), other_grouped['count'].sum()]
}))
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine whether the 4-10 keV X-ray intensity varies systematically with solar flare position (hpc_x_
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the columns to use
x_column = 'hpc_x_solo'
y_column = '4-10 keV'

# Create a scatter plot with logarithmic y-axis
plt.figure(figsize=(10, 6))
scatter = plt.scatter(df[x_column], df[y_column], s=1, alpha=0.6)

# Set logarithmic y-axis to handle large spans
plt.yscale('log')

# Add labels and title
plt.title('4-10 keV X-ray Intensity vs Flare Position (hpc_x_solo)')
plt.xlabel('Flare Position (arcseconds from disk center)')
plt.ylabel('4-10 keV X-ray Intensity (log scale)')

# Compute rank correlation
rank_corr = rank_correlation(df[x_column], df[y_column])

# Divide data into 4 equal groups using qcut
groups = pd.qcut(df[x_column], q=4, duplicates='drop')

# Compute median of y_column in each group
median_by_group = df[y_column].groupby(groups).median()

# Report the rank correlation and median values
report("rank_correlation_hpc_x_4kev", rank_corr)
report("median_4kev_by_position_quartile", median_by_group)

# Save the plot
plt.savefig("/outputs/hpc_x_solo_vs_4kev_intensity.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the heliographic location (longitude and latitude) of strong flares (M/X-class) versus weake
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import pandas as pd
import matplotlib.pyplot as plt

# Define the groups: strong flares (M/X) vs. weaker flares (B/C)
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
weaker_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Select relevant columns for heliographic location
hgs_columns = ['hgs_lon', 'hgs_lat']

# Prepare data for plotting: median values per group
median_hgs_lon = pd.Series([
    strong_flares[hgs_columns[0]].median() if len(strong_flares[hgs_columns[0]]) > 0 else None,
    weaker_flares[hgs_columns[0]].median() if len(weaker_flares[hgs_columns[0]]) > 0 else None
], index=['strong', 'weaker'])

median_hgs_lat = pd.Series([
    strong_flares[hgs_columns[1]].median() if len(strong_flares[hgs_columns[1]]) > 0 else None,
    weaker_flares[hgs_columns[1]].median() if len(weaker_flares[hgs_columns[1]]) > 0 else None
], index=['strong', 'weaker'])

# Create a DataFrame with the results for reporting
result_df = pd.DataFrame({
    'median_hgs_lon': median_hgs_lon,
    'median_hgs_lat': median_hgs_lat
})

# Report the computed series
report("median_heliographic_location", result_df)

# Plot: one bar per group for median longitude and latitude
plt.figure(figsize=(10, 6))

# Create bar plots for longitude and latitude
x = ['strong', 'weaker']
plt.subplot(1, 2, 1)
plt.bar(x, median_hgs_lon, color=['red', 'blue'])
plt.title('Median Heliographic Longitude')
plt.xlabel('Flare Group')
plt.ylabel('Longitude (degrees)')
plt.xticks(x)

plt.subplot(1, 2, 2)
plt.bar(x, median_hgs_lat, color=['red', 'blue'])
plt.title('Median Heliographic Latitude')
plt.xlabel('Flare Group')
plt.ylabel('Latitude (degrees)')
plt.xticks(x)

plt.tight_layout()
plt.savefig("/outputs/heliographic_location_medians.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
