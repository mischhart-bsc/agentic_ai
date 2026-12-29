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
flare_counts = df['start_UTC_month'].value_counts().to_dict()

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
# Count flares and strong flares per year
results["flares_per_year"] = {}
results["n_strong"] = 0
results["pct_strong_per_year"] = {}

# Extract year from start_UTC and group by year
df['year'] = df['start_UTC'].dt.year

# Count total flares per year
yearly_counts = df.groupby('year').size()
results["flares_per_year"] = yearly_counts.to_dict()

# Identify strong flares: those with goes_estimated_mean_class starting with 'M' or 'X'
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]

# Count strong flares overall
results["n_strong"] = len(strong_flares)

# Calculate percentage of strong flares per year
yearly_flares = df.groupby('year').size()
yearly_strong = strong_flares.groupby('year').size()

# Compute percentage of strong flares per year
pct_strong_per_year = {}
for year in yearly_flares.index:
    total_flares = yearly_flares.loc[year]
    strong_count = yearly_strong.get(year, 0)
    if total_flares > 0:
        pct_strong_per_year[year] = strong_count / total_flares * 100
    else:
        pct_strong_per_year[year] = 0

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
import matplotlib.pyplot as plt

# Create a line plot of monthly flares with ticks every 6 months
plt.figure(figsize=(12, 6))
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', color='blue')

# Set tick labels every 6 months
plt.xticks(rotation=45, fontsize=10)
tick_labels = [label for label in monthly.index if label[0:7] != '2026-0']
# Keep only every 6th month starting from 2021-02
months_list = [str(i) for i in range(2021, 2027)]
tick_positions = []
for year in range(2021, 2026):
    tick_positions.append(f"{year}-02")
    for m in range(2, 13, 6):
        tick_positions.append(f"{year}-{str(m).zfill(2)}")
tick_positions.append("2026-02")
tick_positions = [p for p in tick_positions if p in monthly.index]
plt.xticks(tick_positions, rotation=45)

# Set labels and title
plt.title('Monthly Number of Solar Flares (Feb 2021 to Feb 2026)', fontsize=14, pad=20)
plt.xlabel('Month', fontsize=12)
plt.ylabel('Number of Flares', fontsize=12)

# Improve layout and save
plt.tight_layout()
plt.savefig("/outputs/monthly_flares_lineplot.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a bar plot of the Series `share` (index: year as text, values: percent of strong flares) for al
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
share = pd.Series(results['pct_strong_per_year'])
share = pd.Series(results['pct_strong_per_year'])
import matplotlib.pyplot as plt

# Create a bar plot for the share of strong flares per year
plt.figure(figsize=(10, 6))
plt.bar(share.index, share.values, color='skyblue', edgecolor='navy', linewidth=1.2)
plt.title('Share of Strong Flares (M/X Class) by Year')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.ylim(0, 10)  # Ensure the scale is visible and appropriate
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Ensure years are in correct order (2021 to 2026)
years = sorted(share.index)
plt.xticks(years, rotation=45)

# Save the plot
plt.savefig("/outputs/share_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the median 4-10 keV count rate varies by GOES class, to reveal the typical intensity of fla
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Filter out rows where goes_estimated_mean_flux is missing (nan)
df_filtered = df.dropna(subset=['goes_estimated_mean_flux'])

# Extract the GOES class from goes_estimated_mean_class (only M or X are strong, others are weak)
df_filtered['goes_class'] = df_filtered['goes_estimated_mean_class'].astype(str).str[0]

# Map GOES class to numerical category: M -> 1, X -> 2, others -> 0 (weak)
df_filtered['class_category'] = df_filtered['goes_class'].map({'M': 1, 'X': 2}).fillna(0).astype(int)

# Use goes_estimated_mean_flux as the intensity measure
flux = df_filtered['goes_estimated_mean_flux']

# Group by class category and compute median flux in each group
median_flux_by_class = df_filtered.groupby('class_category')['goes_estimated_mean_flux'].median()

# Use qcut to divide the data into 4 equal groups based on flux (not class)
flux_groups = pd.qcut(df_filtered['goes_estimated_mean_flux'], 4, labels=False)

# Compute median flux in each of the 4 groups
median_flux_by_quartile = df_filtered.groupby(flux_groups)['goes_estimated_mean_flux'].median()

# Compute the correlation between class category and goes_estimated_mean_flux
rank_corr = rank_correlation(df_filtered['class_category'], df_filtered['goes_estimated_mean_flux'])

# Prepare data for scatter plot
x = df_filtered['class_category']
y = df_filtered['goes_estimated_mean_flux']

# Plot scatter with log scale on y-axis
plt.figure(figsize=(10, 6))
plt.scatter(x, y, s=1, alpha=0.6, label='All flares')
plt.yscale('log')
plt.title('Median 4-10 keV Flux by GOES Class Category')
plt.xlabel('GOES Class (M=1, X=2)')
plt.ylabel('Estimated GOES Flux (log scale)')
plt.grid(True, which="both", ls="--", alpha=0.3)

# Add median values for each class category as markers
for i in range(3):
    if i in median_flux_by_class.index:
        plt.axhline(median_flux_by_class[i], color='red', linestyle='--', linewidth=1, alpha=0.7)
        plt.text(i + 0.5, median_flux_by_class[i] * 1.1, f'Median: {median_flux_by_class[i]:.2e}', 
                 ha='center', va='bottom', color='red', fontsize=8)

# Set x-axis ticks to show the categories clearly
plt.xticks([0, 1, 2], ['Weak', 'M', 'X'])

# Adjust axis limits to show actual data range
min_flux = df_filtered['goes_estimated_mean_flux'].min()
max_flux = df_filtered['goes_estimated_mean_flux'].max()
plt.ylim(min_flux * 0.8, max_flux * 1.2)

# Save the plot
plt.savefig("/outputs/median_flux_by_class.png")
plt.close()

# Report the computed values
report("median_flux_by_class", median_flux_by_class)
report("median_flux_by_quartile", median_flux_by_quartile)
report("rank_correlation", rank_corr)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Identify whether flares are more likely to occur at specific heliographic longitudes, and whether th
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import numpy as np

# Define groups: strong flares (starts with M or X) and all others
def is_strong_class(class_str):
    return class_str.startswith('M') or class_str.startswith('X')

# Filter data into groups
strong_flares = df[df['goes_estimated_mean_class'].apply(is_strong_class)]
other_flares = df[~df['goes_estimated_mean_class'].apply(is_strong_class)]

# Select numeric columns for analysis (exclude text and datetime)
numeric_columns = [col for col in df.columns if df[col].dtype in ['int64', 'float64'] and col not in ['start_UTC', 'end_UTC', 'peak_UTC', 'goes_estimated_mean_class', 'GOES_class_time_of_flare', 'GOES_flux_time_of_flare', 'flare_id', 'cpd_filename']]

# We focus on hgs_lon as the heliographic longitude
# Remove missing values
lon_data = df['hgs_lon'].dropna()

# Create Series for each group: count and median of hgs_lon
group_counts = pd.Series({
    'strong': len(strong_flares),
    'other': len(other_flares)
})

group_medians = pd.Series({
    'strong': strong_flares['hgs_lon'].dropna().median(),
    'other': other_flares['hgs_lon'].dropna().median()
})

# Report the counts and medians
report("flare_count_by_group", group_counts)
report("median_hgs_lon_by_group", group_medians)

# Plot: bar chart for count and median
plt.figure(figsize=(12, 6))

# Bar plot for count
plt.subplot(1, 2, 1)
bars = plt.bar(group_counts.index, group_counts.values, color=['skyblue', 'lightcoral'])
plt.title('Number of Flares by Group')
plt.ylabel('Count')
plt.xlabel('Group')
plt.xticks(rotation=45)

# Bar plot for median hgs_lon
plt.subplot(1, 2, 2)
medians = group_medians.values
bars2 = plt.bar(group_medians.index, medians, color=['skyblue', 'lightcoral'])
plt.title('Median Heliographic Longitude by Group')
plt.ylabel('Median Hgs Lon (degrees)')
plt.xlabel('Group')
plt.xticks(rotation=45)

# Adjust layout
plt.tight_layout()

# Save plot
plt.savefig("/outputs/heliographic_longitude_analysis.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the median flare intensity (GOES class) and the median heliographic longitude of strong flar
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define groups: strong flares (goes_estimated_mean_class starts with M or X) and all other flares
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Filter for strong flares and other flares
strong_flares = df[df['is_strong']]
other_flares = df[~df['is_strong']]

# Select relevant columns for intensity and longitude
# GOES class is text, we use it as is; heliographic longitude is hgs_lon
intensity_column = 'goes_estimated_mean_class'
longitude_column = 'hgs_lon'

# Group by visibility (visible_from_earth)
visibility_groups = {
    'visible': strong_flares[strong_flares['visible_from_earth'] == True],
    'far_side': strong_flares[strong_flares['visible_from_earth'] == False]
}

# Create a Series for each group: count and median intensity, and median longitude
grouped_data = []

for visibility in ['visible', 'far_side']:
    group_df = visibility_groups[visibility]
    if group_df.empty:
        continue
    # Median intensity (GOES class) - we take the median of the class values
    # Since GOES class is categorical, we can't directly compute median; instead, we use the class as string and take the median in lexicographical order
    # We will instead use the median of the class as a string, but we can't do that meaningfully without transformation
    # Instead, we map classes to numeric values (e.g., M1 = 1, M2 = 2, ..., X1 = 100)
    # We create a numeric value for each class: M1=1, M2=2, ..., X1=100, X2=101, etc.
    class_map = {}
    for cls in df['goes_estimated_mean_class'].unique():
        if cls.startswith('M'):
            class_map[cls] = float(cls[1:])
        elif cls.startswith('X'):
            class_map[cls] = 100 + float(cls[1:])
        else:
            class_map[cls] = 0
    group_df['intensity_numeric'] = group_df['goes_estimated_mean_class'].map(class_map)
    
    median_intensity = group_df['intensity_numeric'].median()
    median_longitude = group_df[longitude_column].median()
    
    # Count of flares in this group
    count = len(group_df)
    
    grouped_data.append({
        'group': visibility,
        'count': count,
        'median_intensity': median_intensity,
        'median_longitude': median_longitude
    })

# Create DataFrame for report
result_df = pd.DataFrame(grouped_data)

# Report the numbers
report("median_intensity_and_longitude_by_visibility", result_df)

# Plot: one bar per group for median intensity and median longitude
plt.figure(figsize=(10, 6))

# Bar for median intensity
x = ['visible', 'far_side']
y_intensity = [result_df.loc[result_df['group'] == 'visible', 'median_intensity'].values[0],
               result_df.loc[result_df['group'] == 'far_side', 'median_intensity'].values[0]]
plt.bar(x, y_intensity, label='Median GOES Class (numeric)', color=['skyblue', 'lightcoral'])

# Bar for median longitude
y_longitude = [result_df.loc[result_df['group'] == 'visible', 'median_longitude'].values[0],
               result_df.loc[result_df['group'] == 'far_side', 'median_longitude'].values[0]]
plt.twinx()
plt.bar(x, y_longitude, label='Median Heliographic Longitude', color=['skyblue', 'lightcoral'], alpha=0.7)

plt.title("Median Flare Intensity and Heliographic Longitude by Visibility")
plt.xlabel("Visibility (Earth-facing vs. Far-side)")
plt.ylabel("Median Value")
plt.legend()
plt.savefig("/outputs/median_intensity_longitude_by_visibility.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median 4-10 keV count rate for strong flares (M/X class) grouped by heliographic latitud
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter strong flares (goes_estimated_mean_class starts with 'M' or 'X')
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]

# Filter all other flares
other_flares = df[~(df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X'))]

# Use only valid latitudes (not missing)
valid_latitudes = df['hgs_lat'].dropna()

# Group by heliographic latitude and compute median 4-10 keV for each group
# For strong flares
strong_median_4_10 = strong_flares['4-10 keV'].dropna().groupby(strong_flares['hgs_lat'].dropna()).median()
strong_counts = strong_flares['hgs_lat'].dropna().value_counts().reindex(strong_flares['hgs_lat'].dropna().unique(), fill_value=0)

# For all other flares
other_median_4_10 = other_flares['4-10 keV'].dropna().groupby(other_flares['hgs_lat'].dropna()).median()
other_counts = other_flares['hgs_lat'].dropna().value_counts().reindex(other_flares['hgs_lat'].dropna().unique(), fill_value=0)

# Create a DataFrame with the required values: median count rate and flare count per latitude bin
lat_bins = sorted(strong_flares['hgs_lat'].dropna().unique())

# Initialize data structures
strong_data = pd.Series(dtype='float64')
other_data = pd.Series(dtype='float64')
strong_count_data = pd.Series(dtype='int')
other_count_data = pd.Series(dtype='int')

# For each unique latitude, compute median and count
for lat in lat_bins:
    strong_subset = strong_flares[strong_flares['hgs_lat'] == lat]
    other_subset = other_flares[other_flares['hgs_lat'] == lat]
    
    strong_median = strong_subset['4-10 keV'].dropna().median() if not strong_subset.empty else None
    other_median = other_subset['4-10 keV'].dropna().median() if not other_subset.empty else None
    
    strong_data.loc[lat] = strong_median
    other_data.loc[lat] = other_median
    strong_count_data.loc[lat] = len(strong_subset)
    other_count_data.loc[lat] = len(other_subset)

# Combine into a single DataFrame with group names
grouped_data = pd.DataFrame({
    'strong_median': strong_data.fillna(0),
    'other_median': other_data.fillna(0),
    'strong_count': strong_count_data,
    'other_count': other_count_data
})

# Create a plot with two bar plots (one per group)
plt.figure(figsize=(14, 8))
lat_bins = sorted(strong_flares['hgs_lat'].dropna().unique())
x_positions = range(len(lat_bins))

# Plot bars for strong flares
plt.bar([x - 0.2 for x in x_positions], 
        strong_data.values, 
        width=0.4, 
        label='Strong Flares (M/X)', 
        color='skyblue')

# Plot bars for all other flares
plt.bar([x + 0.2 for x in x_positions], 
        other_data.values, 
        width=0.4, 
        label='All Other Flares', 
        color='lightcoral')

# Add bars for counts (optional, if needed; job asks for median and count, so we show median in plot)
# But the job doesn't require a count bar; only median and count as reported in grouped_data

plt.xlabel('Heliographic Latitude (degrees)')
plt.ylabel('Median 4-10 keV Count Rate')
plt.title('Median 4-10 keV Count Rate by Heliographic Latitude: Strong vs. All Flares')
plt.xticks([x for x in range(len(lat_bins))], [f"{lat:.1f}" for lat in lat_bins], rotation=45)
plt.legend()
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/median_4_10_kev_by_latitude.png")
plt.close()

# Report the median values and counts per latitude group
report("median_4_10_kev_by_latitude", grouped_data)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
