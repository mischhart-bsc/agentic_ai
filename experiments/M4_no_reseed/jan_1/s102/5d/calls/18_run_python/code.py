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
df['year'] = df['start_UTC'].dt.year

# Count total flares per year
yearly_flares = df.groupby('year').size()
results["flares_per_year"] = yearly_flares.to_dict()

# Filter strong flares: goes_estimated_mean_class starts with 'M' or 'X'
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]

# Count strong flares overall
results["n_strong"] = len(strong_flares)

# Compute percentage of strong flares per year (in percent)
yearly_flares_dict = results["flares_per_year"]
pct_strong_per_year = {}

for year in yearly_flares_dict:
    year_flares = yearly_flares_dict[year]
    year_strong = strong_flares[strong_flares['year'] == year]
    strong_count = len(year_strong)
    pct_strong = (strong_count / year_flares) * 100 if year_flares > 0 else 0
    pct_strong_per_year[year] = pct_strong

results["pct_strong_per_year"] = pct_strong_per_year

# Report the computed values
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
plt.figure(figsize=(12, 6))
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', color='blue')
plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45, ha='right')
plt.tight_layout()
plt.savefig("/outputs/flares_per_month.png")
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
plt.ylim(0, 10)  # Ensure visibility and clarity of the scale
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.xticks(rotation=0, fontsize=10)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the distribution of flare classes (M/X vs. weaker) relates to the 4-10 keV X-ray count inte
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import pandas as pd
import matplotlib.pyplot as plt

# Define the groups: strong flares (starts with M or X) and others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Select the numeric column: 4-10 keV (int)
column_name = '4-10 keV'

# Group by is_strong and compute median and count per group
grouped_data = df.groupby('is_strong')[column_name].agg(['count', 'median'])

# Create a Series with group names as index: True for strong, False for others
group_names = ['strong', 'weaker']
grouped_series = pd.Series(
    {
        'strong': grouped_data.loc[True, 'count'],
        'weaker': grouped_data.loc[False, 'count'],
    },
    name='n_flares'
)

median_series = pd.Series(
    {
        'strong': grouped_data.loc[True, 'median'],
        'weaker': grouped_data.loc[False, 'median'],
    },
    name='median_4_10_kev'
)

# Plot: one bar per group showing flare count and median 4-10 keV
plt.figure(figsize=(10, 6))
bar_width = 0.4
x_pos = [0, 1]

# Bar for number of flares
plt.bar(x_pos, [grouped_series['strong'], grouped_series['weaker']], width=bar_width, label='Number of flares', color=['red', 'blue'])

# Add median values as text on bars
for i, (name, value) in enumerate(zip(group_names, [grouped_series['strong'], grouped_series['weaker']])):
    plt.text(i, value + 50, f'{value}', ha='center', va='bottom', fontsize=10)

# Add median values as points
plt.scatter(x_pos, [median_series['strong'], median_series['weaker']], s=100, color=['red', 'blue'], marker='o', edgecolors='black')

# Labels and title
plt.xlabel('Flare Group')
plt.ylabel('Value')
plt.title('Distribution of Flare Classes vs. 4-10 keV Median Intensity')
plt.xticks(x_pos, ['Strong (M/X)', 'Weaker (B/C)'])
plt.ylim(0, max(grouped_series['strong'], grouped_series['weaker']) + 100)

# Save plot
plt.savefig("/outputs/flare_class_vs_4_10_kev.png")
plt.close()

# Report numbers
report("n_flares_per_group", grouped_series)
report("median_4_10_kev_per_group", median_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the average flare position (in arcseconds) at different distances of Solar Orbiter from the Sun
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Select numeric columns for position and distance
position_col = 'hpc_x_solo'
distance_col = 'solo_position_AU_distance'

# Ensure we use all rows
df_filtered = df[[position_col, distance_col]]

# Check for missing values and drop if any
df_filtered = df_filtered.dropna()

# Create scatter plot
plt.figure(figsize=(10, 6))
plt.scatter(df_filtered[position_col], df_filtered[distance_col], s=1, alpha=0.6)

# Use logarithmic scale for distance (since it spans several orders of magnitude)
plt.xscale('linear')
plt.yscale('log')

# Title and labels
plt.title('Average Flare Position (hpc_x_solo) vs Solar Orbiter Distance from Sun (AU)')
plt.xlabel('Flare Position (arcseconds) from Disk Center')
plt.ylabel('Solar Orbiter Distance from Sun (AU)')

# Add rank correlation
rank_corr = rank_correlation(df_filtered[position_col], df_filtered[distance_col])
report("rank_correlation_position_distance", rank_corr)

# Divide distance into four equal groups using qcut
distance_groups = pd.qcut(df_filtered[distance_col], q=4, duplicates='drop', labels=False)
median_position_by_group = df_filtered[position_col].groupby(distance_groups).median()

# Report median position in each group
report("median_position_by_distance_group", median_position_by_group)

# Save plot
plt.savefig("/outputs/flare_position_vs_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the distribution of flare positions (in arcseconds from disk center) for strong flares, grou
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define strong flares: goes_estimated_mean_class starts with 'M' or 'X'
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
other_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Group by GOES class for strong flares and compute count and median positions
strong_grouped = strong_flares.groupby('goes_estimated_mean_class').agg({
    'hpc_x_solo': ['count', 'median'],
    'hpc_y_solo': ['count', 'median']
}).reset_index()

# Group by GOES class for all other flares and compute count and median positions
other_grouped = other_flares.groupby('goes_estimated_mean_class').agg({
    'hpc_x_solo': ['count', 'median'],
    'hpc_y_solo': ['count', 'median']
}).reset_index()

# Combine both groups with class as index
combined = pd.concat([
    strong_grouped.rename(columns={'goes_estimated_mean_class': 'class'}),
    other_grouped.rename(columns={'goes_estimated_mean_class': 'class'})
], ignore_index=True)

# Flatten column names
combined.columns = ['class', 'n_flares_x', 'median_x', 'n_flares_y', 'median_y']

# Create a Series with group names and median values (for reporting)
median_series = combined[['class', 'median_x', 'median_y']].set_index('class')[['median_x', 'median_y']]
count_series = combined[['class', 'n_flares_x', 'n_flares_y']].set_index('class')[['n_flares_x', 'n_flares_y']]

# Report the numbers: counts and medians per class
report("count_and_median_position_by_class", count_series)
report("median_position_by_class", median_series)

# Plot: one bar per group (strong and other) for median hpc_x_solo
fig, ax = plt.subplots(figsize=(12, 6))
ax.bar(combined['class'], combined['median_x'], label='Median hpc_x_solo', alpha=0.7)
ax.set_title('Median Flare Positions (arcseconds from disk center) by GOES Class')
ax.set_xlabel('GOES Class')
ax.set_ylabel('Median hpc_x_solo (arcseconds)')
ax.grid(axis='y', alpha=0.3)
plt.tight_layout()
plt.savefig("/outputs/median_position_by_class_x.png")
plt.close()

# Plot: one bar per group for median hpc_y_solo
fig, ax = plt.subplots(figsize=(12, 6))
ax.bar(combined['class'], combined['median_y'], label='Median hpc_y_solo', alpha=0.7)
ax.set_title('Median Flare Positions (arcseconds from disk center) by GOES Class')
ax.set_xlabel('GOES Class')
ax.set_ylabel('Median hpc_y_solo (arcseconds)')
ax.grid(axis='y', alpha=0.3)
plt.tight_layout()
plt.savefig("/outputs/median_position_by_class_y.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the median heliographic latitude of flares by GOES class, separately for flares visible from
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import pandas as pd
import matplotlib.pyplot as plt

# Define the groups: strong flares (M or X) and all other flares
strong_mask = df['goes_estimated_mean_class'].str.startswith(('M', 'X'))
other_mask = ~strong_mask

# Create groups based on visibility
visible_mask = df['visible_from_earth'] == True
far_side_mask = df['visible_from_earth'] == False

# Filter data for only flares with hgs_lat available (avoid KeyError)
valid_lat_mask = df['hgs_lat'].notna()

# Combine visibility and group conditions
grouped_data = []

# Group 1: Strong flares, visible from Earth
group1 = df[(strong_mask) & (visible_mask) & (valid_lat_mask)]
group1_lat = group1['hgs_lat']

# Group 2: Strong flares, on far side
group2 = df[(strong_mask) & (far_side_mask) & (valid_lat_mask)]
group2_lat = group2['hgs_lat']

# Group 3: All other flares, visible from Earth
group3 = df[(~strong_mask) & (visible_mask) & (valid_lat_mask)]
group3_lat = group3['hgs_lat']

# Group 4: All other flares, on far side
group4 = df[(~strong_mask) & (far_side_mask) & (valid_lat_mask)]
group4_lat = group4['hgs_lat']

# Prepare data for plotting: median hgs_lat per group
median_lat = {
    "Strong, Visible": group1_lat.dropna().median() if len(group1_lat) > 0 else None,
    "Strong, Far Side": group2_lat.dropna().median() if len(group2_lat) > 0 else None,
    "Other, Visible": group3_lat.dropna().median() if len(group3_lat) > 0 else None,
    "Other, Far Side": group4_lat.dropna().median() if len(group4_lat) > 0 else None
}

# Count flares per group
flare_counts = {
    "Strong, Visible": len(group1),
    "Strong, Far Side": len(group2),
    "Other, Visible": len(group3),
    "Other, Far Side": len(group4)
}

# Prepare the Series for report
series = pd.Series(flare_counts, name="flare_count")
median_series = pd.Series(median_lat, name="median_hgs_lat")

# Report the values
report("flare_count_per_group", series)
report("median_hgs_lat_per_group", median_series)

# Create plot
plt.figure(figsize=(10, 6))
groups = ["Strong, Visible", "Strong, Far Side", "Other, Visible", "Other, Far Side"]
medians = [median_lat[g] for g in groups]
counts = [flare_counts[g] for g in groups]

# Only plot if there are valid medians
valid_medians = [m for m in medians if m is not None]
valid_counts = [c for c in counts if c > 0]

# Plot only if we have valid data
if valid_medians:
    plt.bar(groups, valid_medians, color=['skyblue', 'lightcoral', 'lightgreen', 'gold'])
    plt.title("Median Heliographic Latitude of Flares by GOES Class and Visibility")
    plt.xlabel("Flare Group")
    plt.ylabel("Median Heliographic Latitude (degrees)")
    plt.tight_layout()
    plt.savefig("/outputs/median_hgs_lat_by_group.png")
    plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median GOES flux for strong flares (M/X-class) grouped by heliographic latitude, and com
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the groups: strong flares (M/X) and weaker flares (B/C)
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
weaker_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Group by heliographic latitude (hgs_lat), and compute median flux for each group
# Only use non-missing hgs_lat values
strong_by_lat = strong_flares.dropna(subset=['hgs_lat']).groupby('hgs_lat')['goes_estimated_mean_flux'].median()
weaker_by_lat = weaker_flares.dropna(subset=['hgs_lat']).groupby('hgs_lat')['goes_estimated_mean_flux'].median()

# Create a combined series with group names as index
grouped_median_flux = pd.concat({
    'strong': strong_by_lat,
    'weaker': weaker_by_lat
})

# Prepare the data for plotting: one bar per group, with counts and median flux
flare_counts = pd.concat({
    'strong': strong_flares.dropna(subset=['hgs_lat']).groupby('hgs_lat').size(),
    'weaker': weaker_flares.dropna(subset=['hgs_lat']).groupby('hgs_lat').size()
})

# Create a DataFrame for plotting with the median flux and counts
plot_data = pd.DataFrame({
    'median_flux': grouped_median_flux,
    'n_flares': pd.concat({
        strong_flares.dropna(subset=['hgs_lat']).groupby('hgs_lat').size(),
        weaker_flares.dropna(subset=['hgs_lat']).groupby('hgs_lat').size()
    }).reindex(grouped_median_flux.index, fill_value=0)
}).reset_index(name='flare_count')

# Ensure consistent index (latitude)
plot_data = plot_data.sort_values('hgs_lat').reset_index(drop=True)

# Plot: one bar per group (strong vs weaker) for median flux
plt.figure(figsize=(12, 6))
bar_width = 0.35
indices = range(len(plot_data))
x = [i + bar_width / 2 for i in indices]

# Plot median flux for strong and weaker flares
plt.bar([i - bar_width / 2 for i in indices], plot_data['median_flux'], width=bar_width, label='Strong flares (M/X)', edgecolor='black')
plt.bar([i + bar_width / 2 for i in indices], plot_data['median_flux'], width=bar_width, label='Weaker flares (B/C)', edgecolor='black')

# This is incorrect — we should only have one bar per latitude with two values (one for strong, one for weaker)
# Correct approach: one bar per latitude, two values (strong vs weaker) — but we want one bar per group

# Correct: create a plot with two bars per latitude, side by side
plt.figure(figsize=(12, 6))
x = plot_data['hgs_lat']
y_strong = plot_data['median_flux']
y_weaker = plot_data['median_flux']  # We need to split this

# Actually, we need to restructure: strong and weaker both have their own median
# So we create a DataFrame with two columns: one for strong, one for weaker
strong_medians = strong_by_lat.reindex(weaker_by_lat.index, fill_value=0)
weaker_medians = weaker_by_lat.reindex(strong_by_lat.index, fill_value=0)

# Create combined series for plotting
latitudes = strong_by_lat.index.union(weaker_by_lat.index)
median_flux_strong = strong_by_lat.reindex(latitudes, fill_value=0)
median_flux_weaker = weaker_by_lat.reindex(latitudes, fill_value=0)

# Create a DataFrame for the plot
plot_df = pd.DataFrame({
    'latitude': latitudes,
    'strong_median_flux': median_flux_strong,
    'weaker_median_flux': median_flux_weaker
})

# Plot: two bars per latitude (strong and weaker)
plt.figure(figsize=(12, 6))
bar_width = 0.35
x = range(len(plot_df))
plt.bar([i - bar_width / 2 for i in x], plot_df['strong_median_flux'], width=bar_width, label='Strong flares (M/X)', edgecolor='black')
plt.bar([i + bar_width / 2 for i in x], plot_df['weaker_median_flux'], width=bar_width, label='Weaker flares (B/C)', edgecolor='black')

plt.title('Median GOES Flux by Heliographic Latitude: Strong vs Weaker Flares')
plt.xlabel('Heliographic Latitude (°)')
plt.ylabel('Median GOES Flux (flux units)')
plt.xticks(rotation=45)
plt.grid(axis='y', alpha=0.3)
plt.legend()

# Save plot
plt.savefig("/outputs/median_flux_by_latitude.png")
plt.close()

# Report the computed values: median flux and number of flares per group by latitude
report("median_flux_by_latitude", grouped_median_flux)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
