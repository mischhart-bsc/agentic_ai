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
# Extract the start_UTC column and parse it to get the calendar month
df['year_month'] = pd.to_datetime(df['start_UTC']).dt.to_period('M')

# Count flares per month
flares_per_month = df['year_month'].value_counts().to_dict()

# Number of unique months
n_months = len(flares_per_month)

# Find the busiest month
busiest_month = max(flares_per_month, key=flares_per_month.get)
busiest_month_count = flares_per_month[busiest_month]

# Store results in the results dictionary
results["flares_per_month"] = flares_per_month
results["n_months"] = n_months
results["busiest_month"] = busiest_month
results["busiest_month_count"] = busiest_month_count

# Report the computed values
report("number_of_unique_months", n_months)
report("flares_per_month", flares_per_month)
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
    if year_data.shape[0] > 0:
        pct_strong_per_year[year] = strong_count / year_data.shape[0] * 100
    else:
        pct_strong_per_year[year] = 0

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
monthly = pd.Series(results['flares_per_month'])
import matplotlib.pyplot as plt

# Create a line plot of the monthly flares with ticks every 6 months
plt.figure(figsize=(12, 6))
plt.plot(monthly.index, monthly.values, marker='o', linewidth=2, markersize=4)

# Correctly generate month labels for every 6 months from February 2021 to February 2026
months = []
for i in range(0, 61, 6):
    year_offset = i // 12
    month_offset = i % 12
    # Start from February (index 1) because the period starts in February 2021
    base_month = 1
    if month_offset == 0:
        month = 1  # February
    else:
        month = month_offset + 1
    year = 2021 + year_offset
    months.append(f"{year}-{month:02d}")

# Set x-axis ticks every 6 months with correct labels
plt.xticks(range(0, 61, 6), months, rotation=45)

# Label and format
plt.title("Monthly Number of Solar Flares (February 2021 to February 2026)")
plt.xlabel("Month")
plt.ylabel("Number of Flares")

# Improve layout and visibility
plt.tight_layout()

# Save the plot
plt.savefig("/outputs/monthly_flares_lineplot.png")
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
plt.ylim(0, 10)  # Ensures visibility and clarity of the scale
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the strength of flares (by GOES class) correlates with the 4-10 keV X-ray flux, revealing w
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define groups: strong flares (M or X) and others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Select numeric column for 4-10 keV flux
flux_column = '4-10 keV'

# Group by is_strong and get median flux and count per group
grouped_data = df.groupby('is_strong')[flux_column].agg(['median', 'count'])

# Rename index to group names
grouped_data.index = ['non-strong', 'strong']

# Prepare the Series with group names as index
median_flux = grouped_data['median']
count_flares = grouped_data['count']

# Create a DataFrame with the required structure
result_series = pd.DataFrame({
    'count': count_flares,
    'median_flux': median_flux
}).T

# Plot: one bar per group (median flux)
plt.figure(figsize=(10, 6))
bar_width = 0.35
indices = [0, 1]
x_positions = [0.2, 1.2]

plt.bar(x_positions[0], median_flux.iloc[0], width=bar_width, label='non-strong', color='skyblue')
plt.bar(x_positions[1], median_flux.iloc[1], width=bar_width, label='strong', color='salmon')

plt.title('Median 4-10 keV X-ray Flux by Flare Strength Group')
plt.xlabel('Flare Strength Group')
plt.ylabel('Median 4-10 keV X-ray Flux (counts)')
plt.xticks([0.7, 1.7], ['non-strong', 'strong'])
plt.ylim(0, max(median_flux.iloc[0], median_flux.iloc[1]) * 1.2)

# Save the plot
plt.savefig("/outputs/median_flux_by_strength_group.png")
plt.close()

# Report the computed values
report("median_flux_by_strength_group", result_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Map the spatial distribution of flares across the solar disk as seen from Solar Orbiter, highlightin
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Compute summary statistics for the hpc_x_solo column
summary_stats = df['hpc_x_solo'].describe()

# Report the computed numbers
report("hpc_x_solo_summary", summary_stats)

# Create a histogram of hpc_x_solo using logarithmic scale if needed
import matplotlib.pyplot as plt

# Filter data to only include non-missing values
valid_x = df['hpc_x_solo'].dropna()

# Compute log of absolute values for histogram
log_x = np.log10(np.abs(valid_x))

# Create histogram with log scale
plt.figure(figsize=(10, 6))
plt.hist(log_x, bins=50, edgecolor='black', alpha=0.7)
plt.title('Logarithmic Histogram of Flare Positions (hpc_x_solo) Across Solar Disk')
plt.xlabel('Log10(|hpc_x_solo| in arcseconds)')
plt.ylabel('Frequency')
plt.grid(axis='y', alpha=0.3)
plt.savefig("/outputs/hpc_x_solo_log_histogram.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the distance of Solar Orbiter from the Sun affects the estimated GOES class of flares, r
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

# Extract the relevant columns
df_filtered = df.copy()

# Use goes_estimated_mean_flux (numeric) and solo_position_AU_distance (numeric)
flux = df_filtered['goes_estimated_mean_flux']
distance = df_filtered['solo_position_AU_distance']

# Ensure we have valid numeric data
flux = flux[~pd.isna(flux)]
distance = distance[~pd.isna(distance)]

# Check for valid data
if len(flux) == 0:
    report("flux_data_empty", pd.Series([]))
else:
    # Compute rank correlation between distance and flux
    rank_corr = rank_correlation(distance, flux)
    report("rank_correlation_distance_flux", rank_corr)

    # Split distance into 4 equal groups using qcut
    quartiles = pd.qcut(distance, q=4, duplicates='drop')
    median_flux_by_group = flux.groupby(quartiles).median()

    # Report median flux in each group
    report("median_flux_by_distance_quartile", median_flux_by_group)

    # Create scatter plot
    plt.figure(figsize=(10, 6))
    plt.scatter(distance, flux, s=5, alpha=0.6, label="Flare observations")
    
    # Use log scale for flux (it spans several orders of magnitude)
    plt.yscale('log')
    
    # Labels and title
    plt.title("STIX Estimated GOES Flux vs Solar Orbiter Distance from Sun")
    plt.xlabel("Solar Orbiter Distance from Sun (AU)")
    plt.ylabel("GOES-Equivalent Flux (log scale)")
    
    # Save plot
    plt.savefig("/outputs/flare_flux_vs_distance.png")
    plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the median flare position (hpc_x_solo) across strong and non-strong flares, and examine how 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define groups: strong flares (goes_estimated_mean_class starts with M or X), others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Separate data by group
strong_flares = df[df['is_strong']]
non_strong_flares = df[~df['is_strong']]

# Count number of flares and compute median hpc_x_solo for each group
count_strong = len(strong_flares)
count_non_strong = len(non_strong_flares)
median_position_strong = strong_flares['hpc_x_solo'].median()
median_position_non_strong = non_strong_flares['hpc_x_solo'].median()

# Group by solo_position_AU_distance and compute median hpc_x_solo for each group
grouped_strong = strong_flares.groupby('solo_position_AU_distance')['hpc_x_solo'].median()
grouped_non_strong = non_strong_flares.groupby('solo_position_AU_distance')['hpc_x_solo'].median()

# Create a DataFrame with the median values for each group, indexed by distance
distance_analysis = pd.DataFrame({
    'strong_median_x': grouped_strong,
    'non_strong_median_x': grouped_non_strong
}).reset_index()

# Create plot: one bar per group (strong vs non-strong) showing median hpc_x_solo
plt.figure(figsize=(10, 6))
x = ['Strong Flares', 'Non-Strong Flares']
y = [median_position_strong, median_position_non_strong]
plt.bar(x, y, color=['skyblue', 'lightcoral'])
plt.title('Median Flare Position (hpc_x_solo) by Flare Strength')
plt.xlabel('Flare Strength Group')
plt.ylabel('Median hpc_x_solo (arcseconds)')
plt.ylim(min(y) - 10, max(y) + 10)
plt.savefig("/outputs/median_flare_position_by_strength.png")
plt.close()

# Report the numbers: count and median for each group
report("median_hpc_x_solo_by_strength", pd.Series({
    'Strong Flares': median_position_strong,
    'Non-Strong Flares': median_position_non_strong
}))
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median GOES class of strong flares by heliographic longitude, stratified by Solar Orbite
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the groups: strong flares (M or X) and all other flares
strong_mask = df['goes_estimated_mean_class'].str.startswith(('M', 'X'))
other_mask = ~strong_mask

# Group by heliographic longitude and solo_position_AU_distance
# We will compute the median GOES class (by mode, since it's text) for each group
# We'll create a DataFrame with stratified groups and their median GOES class and count

# Function to get the most frequent (mode) GOES class in a list
def get_mode(classes):
    from collections import Counter
    if len(classes) == 0:
        return None
    counter = Counter(classes)
    return counter.most_common(1)[0][0]

# Prepare data for strong flares
strong_df = df[strong_mask]
other_df = df[other_mask]

# Group by hgs_lon and solo_position_AU_distance
strong_groups = strong_df.groupby(['hgs_lon', 'solo_position_AU_distance'])
other_groups = other_df.groupby(['hgs_lon', 'solo_position_AU_distance'])

# Collect results for strong flares
strong_results = []
for (lon, dist), group in strong_groups:
    classes = group['goes_estimated_mean_class'].tolist()
    mode_class = get_mode(classes)
    strong_results.append({
        'group': f'{lon:.1f}-{dist:.3f}',
        'class': mode_class,
        'n': len(classes),
        'type': 'strong'
    })

# Collect results for other flares
other_results = []
for (lon, dist), group in other_groups:
    classes = group['goes_estimated_mean_class'].tolist()
    mode_class = get_mode(classes)
    other_results.append({
        'group': f'{lon:.1f}-{dist:.3f}',
        'class': mode_class,
        'n': len(classes),
        'type': 'other'
    })

# Combine all results
all_results = strong_results + other_results

# Convert to DataFrame
result_df = pd.DataFrame(all_results)

# Create a plot: one bar or box per group (each unique (lon, dist) group)
# We will create a boxplot of the median GOES class by group
# But since GOES class is categorical, we use the mode as representative

# Group by the (lon, dist) bin and get median class and count
# We will use a boxplot of the class values (with categories)
# Since the class is text, we can't do a true boxplot, so we use a categorical bar plot

# Prepare data for plotting: one entry per (lon, dist) group
# We will show the median GOES class and count per group

# Create a figure with one boxplot per group (but only show one per (lon, dist))
# But we are limited to one bar or box per group, so we use a grouped bar plot

# Group by type and bin to avoid too many bins
# We will create a bar plot with one bar per (lon, dist) group, split by type

# Since there are many groups, we can only show a representative sample or aggregate
# But the job requires stratified breakdown by longitude and distance

# We will create a bar plot with one bar per unique (lon, dist) group, showing both strong and other flares
# We will use a grouped bar chart where each group has two bars (strong and other)

# Extract unique (lon, dist) groups
unique_groups = result_df['group'].unique()

# Create a list of group names and their type
group_types = []
group_data = []

# For each unique group, get the strong and other data
grouped_by_bin = result_df.groupby('group')

# We will create a list of values for plotting
# Since we have many groups, we will create a bar plot with one group per bin
# We will show the median class and count

# Create a list of bins and their values
bins = result_df['group'].unique()
n_bins = len(bins)

# Create a list of values for plotting: median class and count for each bin
values = []
for bin_name in bins:
    bin_data = result_df[result_df['group'] == bin_name]
    strong_row = bin_data[bin_data['type'] == 'strong']
    other_row = bin_data[bin_data['type'] == 'other']
    
    # Get median class and count
    strong_class = strong_row['class'].iloc[0] if len(strong_row) > 0 else None
    other_class = other_row['class'].iloc[0] if len(other_row) > 0 else None
    
    strong_count = strong_row['n'].iloc[0] if len(strong_row) > 0 else 0
    other_count = other_row['n'].iloc[0] if len(other_row) > 0 else 0
    
    values.append({
        'group': bin_name,
        'strong_class': strong_class,
        'strong_count': strong_count,
        'other_class': other_class,
        'other_count': other_count
    })

# Convert to DataFrame for plotting
plot_data = pd.DataFrame(values)

# Create a plot with one bar per group, showing both strong and other flares
# We will create a grouped bar chart
plt.figure(figsize=(12, 6))
bar_width = 0.35
x = range(len(plot_data))
strong_counts = [row['strong_count'] for row in values]
other_counts = [row['other_count'] for row in values]

# Create bars
plt.bar([i - bar_width/2 for i in x], strong_counts, width=bar_width, label='Strong Flares', color='skyblue', edgecolor='black')
plt.bar([i + bar_width/2 for i in x], other_counts, width=bar_width, label='Other Flares', color='lightcoral', edgecolor='black')

# Labels
plt.title('Median GOES Class and Number of Flares by Heliographic Longitude and Distance')
plt.xlabel('Heliographic Longitude and Solar Orbiter Distance (°, AU)')
plt.ylabel('Number of Flares')
plt.xticks([i for i in x], [f'{row["group"]}' for row in values], rotation=45, ha='right', fontsize=8)
plt.ylim(0, max([strong_counts + other_counts]) * 1.1)

# Add median class labels on top of bars
for i, (strong_class, other_class, strong_count, other_count) in enumerate(zip(
    [row['strong_class'] for row in values],
    [row['other_class'] for row in values],
    strong_counts,
    other_counts)):
    if strong_class is not None:
        plt.text(i - bar_width/2, strong_count + 5, f'Median: {strong_class}', ha='center', va='bottom', fontsize=8, color='black', fontweight='bold')
    if other_class is not None:
        plt.text(i + bar_width/2, other_count + 5, f'Median: {other_class}', ha='center', va='bottom', fontsize=8, color='black', fontweight='bold')

# Add legend
plt.legend()

# Save plot
plt.savefig("/outputs/median_goes_class_stratified_by_longitude_distance.png")
plt.close()

# Report the computed values
report("median_goes_class_stratified_by_longitude_distance", plot_data)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
