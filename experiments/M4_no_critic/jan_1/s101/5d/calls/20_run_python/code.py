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
import matplotlib.pyplot as plt
import numpy as np

# Select only numeric columns for plotting
numeric_columns = df.select_dtypes(include=[np.number]).columns

# Filter only rows where both 4-10 keV and 10-15 keV are non-zero
valid_data = df[(df['4-10 keV'] > 0) & (df['10-15 keV'] > 0)]

# Create logarithmic histogram of the ratio of 10-15 keV to 4-10 keV
data_log = np.log10(valid_data['10-15 keV'] / valid_data['4-10 keV'])

# Plot histogram with proper scaling
plt.figure(figsize=(10, 6))
n, bins, patches = plt.hist(data_log, bins=50, edgecolor='black', alpha=0.7, density=True)

# Set labels and title
plt.title('Logarithmic Distribution of Ratio (10-15 keV / 4-10 keV) in Solar Flares')
plt.xlabel('Log₁₀(10-15 keV / 4-10 keV)')
plt.ylabel('Frequency Density')

# Add statistics as text on plot
min_val = data_log.min()
q1 = np.percentile(data_log, 25)
median = np.median(data_log)
q3 = np.percentile(data_log, 75)
max_val = data_log.max()

# Report the statistics
report("log_ratio_statistics", pd.Series([min_val, q1, median, q3, max_val], 
                                        index=['min', 'q1', 'median', 'q3', 'max']))

# Save the plot
plt.savefig("/outputs/log_ratio_histogram.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the distribution of flare latitudes (hgs_lat) for flares visible from Earth versus those not
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter flares visible from Earth and those not visible from Earth
visible_flares = df[df['visible_from_earth'] == True]
non_visible_flares = df[df['visible_from_earth'] == False]

# Extract hgs_lat for each group
visible_lat = visible_flares['hgs_lat'].dropna()
non_visible_lat = non_visible_flares['hgs_lat'].dropna()

# Create a Series with group names as index and median hgs_lat as values
median_lat = pd.Series({
    'visible_from_earth': visible_lat.median() if len(visible_lat) > 0 else None,
    'not_visible_from_earth': non_visible_lat.median() if len(non_visible_lat) > 0 else None
})

# Create a Series with group names as index and count as values
count = pd.Series({
    'visible_from_earth': len(visible_lat),
    'not_visible_from_earth': len(non_visible_lat)
})

# Report the computed numbers
report("flare_latitude_median_by_visibility", median_lat)
report("flare_count_by_visibility", count)

# Plot the median hgs_lat with bar chart
plt.figure(figsize=(8, 6))
median_lat_plot = median_lat.rename("median_hgs_lat")
median_lat_plot.plot(kind='bar', color=['skyblue', 'lightcoral'], title="Median Flare Latitude by Visibility", ylabel="Latitude (degrees)", xlabel="Visibility from Earth")
plt.tight_layout()
plt.savefig("/outputs/flare_latitude_median_by_visibility.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median 4-10 keV count for flares in each heliographic latitude bin, grouped by flare str
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the groups: strong flares (starts with 'M' or 'X') and others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by is_strong and hgs_lat bin (bins of 10 degrees from -87.5 to 89.34)
lat_bins = pd.cut(df['hgs_lat'], bins=10, include_lowest=True, dtype='category')
grouped = df.groupby(['is_strong', lat_bins])['4-10 keV']

# Compute median 4-10 keV for each group
median_4_10_kev = grouped.median()

# Pivot to have group (strong/other) as index and bin as columns
median_4_10_kev_df = median_4_10_kev.unstack(level=1, fill_value=0)

# Create a Series with group names as index: 'strong' and 'other'
# The value is the median 4-10 keV for each group (across all bins)
group_medians = median_4_10_kev_df.median(axis=1)

# Create a Series with the count of flares in each group
group_counts = df.groupby('is_strong').size()

# Prepare the data for plotting: one bar per group (strong vs other)
group_names = ['strong', 'other']
median_values = group_medians.reindex(group_names).fillna(0)
count_values = group_counts.reindex(group_names).fillna(0)

# Plot
plt.figure(figsize=(10, 6))
bar_width = 0.35
index = range(len(group_names))
bars = plt.bar(index, median_values, bar_width, label='Median 4-10 keV counts', color='skyblue')
plt.xlabel('Flare Strength Group')
plt.ylabel('Median 4-10 keV Count')
plt.title('Median 4-10 keV Count by Flare Strength Group')
plt.xticks(index, group_names)
plt.ylim(0, max(median_values) * 1.2)
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Save plot
plt.savefig("/outputs/median_4_10_kev_by_strength.png")
plt.close()

# Report the computed numbers
report("median_4_10_kev_by_strength", pd.Series({
    "strong": median_values.get("strong", 0),
    "other": median_values.get("other", 0)
}))
report("count_by_strength", pd.Series({
    "strong": count_values.get("strong", 0),
    "other": count_values.get("other", 0)
}))
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
