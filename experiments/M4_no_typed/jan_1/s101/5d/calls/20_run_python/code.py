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
flares_per_month = df['month'].value_counts().to_dict()

# Convert to standard YYYY-MM format
flares_per_month = {str(period): count for period, count in flares_per_month.items()}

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
# Extract year from start_UTC and group by year
df['year'] = pd.to_datetime(df['start_UTC']).dt.year

# Count total flares and strong flares per year
flares_per_year = df.groupby('year').size().to_dict()
n_strong = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))].shape[0]

# Calculate percentage of strong flares per year
pct_strong_per_year = {}
for year in flares_per_year:
    year_data = df[df['year'] == year]
    strong_count = year_data[year_data['goes_estimated_mean_class'].str.startswith(('M', 'X'))].shape[0]
    pct_strong_per_year[year] = strong_count / flares_per_year[year] * 100 if flares_per_year[year] > 0 else 0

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
monthly.plot(kind='line', marker='o', figsize=(12, 6), title='Monthly Number of Solar Flares (February 2021 to February 2026)', 
             xlabel='Month', ylabel='Number of Flares', grid=True)

# Set tick labels every 6 months
months_list = list(monthly.index)
plt.xticks(ticks=[pd.to_datetime(m).month for m in months_list], 
           labels=[m.split('-')[0] + '-' + m.split('-')[1] for m in months_list], 
           rotation=45)

# Adjust layout to prevent clipping
plt.tight_layout()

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
plt.xticks(rotation=0, fontsize=10)
plt.ylim(0, 10)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the share of flares in each GOES class (M/X/B/C) as a function of Solar Orbiter's distance from
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define groups: strong flares (M or X) and others (B, C)
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by distance and classification
grouped = df.groupby(['solo_position_AU_distance', 'is_strong'])

# Extract the number of flares and median of goes_estimated_mean_class (as text) per group
flare_count = grouped.size()
median_class = grouped['goes_estimated_mean_class'].apply(lambda x: pd.Series(x).mode()[0] if len(x) > 0 else 'Unknown')

# Create a Series with group names as index: "strong" and "other"
group_names = ['strong', 'other']
flare_count_series = pd.Series({
    'strong': flare_count[flare_count.index.get_level_values('is_strong') == True].sum(),
    'other': flare_count[flare_count.index.get_level_values('is_strong') == False].sum()
})

median_class_series = pd.Series({
    'strong': median_class[median_class.index.get_level_values('is_strong') == True].dropna().mode()[0] if len(median_class[median_class.index.get_level_values('is_strong') == True].dropna()) > 0 else 'Unknown',
    'other': median_class[median_class.index.get_level_values('is_strong') == False].dropna().mode()[0] if len(median_class[median_class.index.get_level_values('is_strong') == False].dropna()) > 0 else 'Unknown'
})

# Plot: one bar per group (strong and other), showing flare count and median class
plt.figure(figsize=(10, 6))
x = ['strong', 'other']
count_data = flare_count_series.values
median_data = median_class_series.values

# Bar plot for flare count
plt.bar(x, count_data, label='Number of Flares', color=['red', 'blue'])
plt.title('Number of Flares and Median GOES Class by Group (Strong vs. Others) by Distance')
plt.xlabel('Flare Group')
plt.ylabel('Count')
plt.xticks(x)
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Annotate the bars with the median class
for i, (name, median_val) in enumerate(zip(x, median_data)):
    plt.text(i, count_data[i] + 10, f'Median Class: {median_val}', ha='center', va='bottom', fontsize=10, color='black', weight='bold')

# Save the plot
plt.savefig("/outputs/flares_by_group_distance.png")
plt.close()

# Report the computed values
report("flare_count_per_group", flare_count_series)
report("median_class_per_group", median_class_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the heliographic latitude of flares relates to their strength, revealing whether flares fro
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter strong and non-strong flares
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
other_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Extract heliographic latitude for each group
strong_lat = strong_flares['hgs_lat'].dropna()
other_lat = other_flares['hgs_lat'].dropna()

# Compute number of flares and median latitude per group
group_data = {
    "strong": {
        "count": len(strong_lat),
        "median_lat": strong_lat.median()
    },
    "other": {
        "count": len(other_lat),
        "median_lat": other_lat.median()
    }
}

# Create a Series with group names as index
lat_series = pd.Series(
    [group_data["strong"]["median_lat"], group_data["other"]["median_lat"]],
    index=["strong", "other"]
)

# Create a DataFrame with counts and medians
result_df = pd.DataFrame({
    "count": [group_data["strong"]["count"], group_data["other"]["count"]],
    "median_heliographic_latitude": [group_data["strong"]["median_lat"], group_data["other"]["median_lat"]]
})

# Plot: one bar per group, showing median heliographic latitude
plt.figure(figsize=(10, 6))
bar_colors = ['skyblue', 'lightcoral']
plt.bar(
    lat_series.index,
    lat_series.values,
    color=bar_colors,
    edgecolor='black',
    linewidth=1
)
plt.title("Median Heliographic Latitude of Flares by Strength Group")
plt.xlabel("Flare Strength Group")
plt.ylabel("Median Heliographic Latitude (degrees)")
plt.ylim(bottom=min(lat_series.values) - 1, top=max(lat_series.values) + 1)

# Save plot
plt.savefig("/outputs/heliographic_latitude_by_strength.png")
plt.close()

# Report the computed values
report("median_heliographic_latitude_by_strength", lat_series)
report("flare_count_and_median_lat", result_df)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median 4-10 keV and 10-15 keV counts for each GOES class (e.g. B, C, M, X), to see wheth
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define groups: strong flares (starts with M or X) and others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by goes_estimated_mean_class and is_strong
grouped = df.groupby(['goes_estimated_mean_class', 'is_strong'])

# Select only numeric columns for median computation
numeric_columns = ['4-10 keV', '10-15 keV']
median_data = grouped[numeric_columns].median()

# Prepare the series with group names as index
group_names = ['B', 'C', 'M', 'X']
grouped_labels = []

for cls in group_names:
    for is_strong in [False, True]:
        label = f"{cls}" if not is_strong else f"{cls} (strong)"
        grouped_labels.append(label)

# Create a Series with median values for each group
median_4_10 = median_data['4-10 keV'].reindex(grouped_labels, fill_value=np.nan)
median_10_15 = median_data['10-15 keV'].reindex(grouped_labels, fill_value=np.nan)

# Create a DataFrame with the median values
result_series = pd.DataFrame({
    'median_4_10_keV': median_4_10,
    'median_10_15_keV': median_10_15
})

# Plot: one bar per group (strong vs non-strong), showing median counts
plt.figure(figsize=(12, 8))
bar_width = 0.35
index = np.arange(len(grouped_labels))
color = ['skyblue', 'lightcoral']

# Create bars for each group
plt.bar(index - bar_width/2, result_series['median_4_10_keV'], bar_width, label='4-10 keV', color=color[0], edgecolor='black')
plt.bar(index + bar_width/2, result_series['median_10_15_keV'], bar_width, label='10-15 keV', color=color[1], edgecolor='black')

plt.xlabel('GOES Class')
plt.ylabel('Median Counts')
plt.title('Median 4-10 keV and 10-15 keV Counts by GOES Class (Strong vs Non-Strong Flares)')
plt.xticks(index, grouped_labels, rotation=45)
plt.legend()

# Ensure data is visible and scale is appropriate
values_4_10 = result_series['median_4_10_keV'].dropna()
values_10_15 = result_series['median_10_15_keV'].dropna()
max_val = max(values_4_10.max(), values_10_15.max()) if (not values_4_10.empty or not values_10_15.empty) else 1
plt.ylim(0, max_val * 1.1)

# Save the plot
plt.savefig("/outputs/median_energy_response_by_class.png")
plt.close()

# Report the computed Series
report("median_energy_response_by_class", result_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the median flare strength (as measured by GOES class) for flares observed from Earth-facing 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define the groups: strong flares (M or X) and all other flares
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by solar distance and viewing angle (visible_from_earth)
grouped = df.groupby(['solo_position_AU_distance', 'visible_from_earth'])

# Prepare data for median strength by group
strength_data = []
for (distance, visible), group in grouped:
    # Filter strong flares and others
    strong_group = group[group['is_strong']]
    other_group = group[~group['is_strong']]
    
    # Extract GOES class (only for strong flares; for others, use the class as text)
    strong_classes = strong_group['goes_estimated_mean_class']
    other_classes = other_group['goes_estimated_mean_class']
    
    # Convert class to strength (M/X as numeric, B/C as lower, etc.)
    def class_to_strength(cls):
        if cls.startswith('X'):
            return 10
        elif cls.startswith('M'):
            return 5
        elif cls.startswith('C'):
            return 2
        elif cls.startswith('B'):
            return 1
        else:
            return 0
    
    strong_strengths = strong_classes.apply(class_to_strength)
    other_strengths = other_classes.apply(class_to_strength)
    
    # Append data
    strength_data.append({
        'distance': distance,
        'visible': visible,
        'group': 'strong',
        'strength': strong_strengths,
        'count': len(strong_strengths)
    })
    strength_data.append({
        'distance': distance,
        'visible': visible,
        'group': 'other',
        'strength': other_strengths,
        'count': len(other_strengths)
    })

# Convert to DataFrame
strength_df = pd.DataFrame(strength_data)

# Ensure strength is numeric before aggregation
strength_df['strength'] = pd.to_numeric(strength_df['strength'], errors='coerce')

# Aggregate median strength by group and distance, with visible_from_earth as indicator
agg_df = strength_df.groupby(['solo_position_AU_distance', 'visible_from_earth', 'group'])['strength'].median()

# Prepare final series for plotting: one bar per group (strong and other), with count and median
series_data = {
    'count': agg_df.count().reset_index(name='count'),
    'median_strength': agg_df.agg('median').reset_index(name='median_strength')
}

# Combine count and median strength into a Series with group names as index
group_names = ['strong', 'other']
count_series = pd.Series(
    [series_data['count'][series_data['count']['group'] == g]['count'].values[0] for g in group_names],
    index=group_names
)
median_strength_series = pd.Series(
    [series_data['median_strength'][series_data['median_strength']['group'] == g]['median_strength'].values[0] for g in group_names],
    index=group_names
)

# Plot
plt.figure(figsize=(10, 6))
bar_positions = np.arange(len(group_names))
plt.bar(bar_positions, median_strength_series, tick_label=group_names, color=['skyblue', 'lightcoral'])
plt.title('Median Flare Strength (GOES Class) by Group')
plt.xlabel('Flare Group')
plt.ylabel('Median Strength (X=10, M=5, C=2, B=1)')
plt.ylim(0, 11)

# Add count labels on bars
for i, (group, count) in enumerate(count_series.items()):
    plt.text(bar_positions[i] + 0.1, median_strength_series[group] + 0.1, f'N={count:.0f}', 
             ha='center', va='bottom', fontsize=10, color='black')

plt.savefig("/outputs/median_strength_by_group.png")
plt.close()

# Report numbers
report("count_series", count_series)
report("median_strength_series", median_strength_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
