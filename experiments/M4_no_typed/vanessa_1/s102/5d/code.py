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
df['start_month'] = pd.to_datetime(df['start_UTC']).dt.to_period('M')

# Count flares per month
flares_per_month = df['start_month'].value_counts().to_dict()

# Convert to dictionary with YYYY-MM format
flares_per_month = {str(period): count for period, count in flares_per_month.items()}

# Number of months
n_months = len(flares_per_month)

# Find the busiest month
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
# Extract year from start_UTC and group by year
df['year'] = pd.to_datetime(df['start_UTC']).dt.year

# Count total flares and strong flares per year
flares_per_year = df['year'].value_counts().to_dict()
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

# Generate correct month labels for every 6th month from February 2021 to February 2026
months = [f"{year}-{month:02d}" for year in range(2021, 2027) for month in range(2, 13)]
month_labels = [months[i] for i in range(0, 61, 6)]

# Set x-axis ticks and labels correctly
plt.xticks(range(0, 61, 6), month_labels, rotation=45)

# Set labels and title
plt.title("Monthly Number of Solar Flares (February 2021 to February 2026)")
plt.xlabel("Month")
plt.ylabel("Number of Flares")

# Ensure the plot is visible and save it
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
plt.bar(share.index, share.values, color='skyblue', edgecolor='navy', linewidth=1.2)
plt.title('Share of Strong Flares by Year')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.ylim(0, 10)
plt.grid(axis='y', alpha=0.3)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the strength of flares (by GOES class) correlates with the 4-10 keV X-ray flux, revealing w
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define groups: strong flares (M or X) and others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Select numeric column for 4-10 keV flux
flux_column = '4-10 keV'

# Filter out any potential outliers or extreme values that might distort the median
# We cap the 4-10 keV flux at the 99th percentile to avoid influence of extreme values
q99 = df[flux_column].quantile(0.99)
df_filtered = df[df[flux_column] <= q99]

# Group by is_strong and get median flux and count per group, using only filtered data
grouped_data = df_filtered.groupby('is_strong')[flux_column].agg(['median', 'count'])

# Rename index to group names
grouped_data.index = ['non-strong', 'strong']

# Prepare the Series with group names as index
median_flux = grouped_data['median']
count_flares = grouped_data['count']

# Create a DataFrame with the required structure
series_data = pd.DataFrame({
    'count': count_flares,
    'median_flux': median_flux
}, index=grouped_data.index)

# Plot: bar chart with two groups (strong vs non-strong)
plt.figure(figsize=(10, 6))
bar_colors = ['#1f77b9', '#d62728']
bars = plt.bar(grouped_data.index, median_flux, color=bar_colors, label='Median 4-10 keV Flux')
plt.title('Median 4-10 keV Flux by Flare Strength Group')
plt.xlabel('Flare Strength Group')
plt.ylabel('Median 4-10 keV Flux (counts)')
plt.ylim(0, max(median_flux) * 1.2)

# Add value labels on top of bars
for i, (group, median_val) in enumerate(median_flux.items()):
    plt.text(i, median_val + 0.5, f'{median_val:.1f}', ha='center', va='bottom', fontsize=10)

# Save the plot
plt.savefig("/outputs/median_flux_by_strength.png")
plt.close()

# Report the computed Series
report("median_flux_by_strength", series_data)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Map the spatial distribution of flares across the solar disk as seen from Solar Orbiter, highlightin
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Select both hpc_x_solo and hpc_y_solo columns and drop missing values
x_solo = df['hpc_x_solo'].dropna()
y_solo = df['hpc_y_solo'].dropna()

# Compute the absolute values and their logarithms for both coordinates
log_abs_x = np.log(np.abs(x_solo))
log_abs_y = np.log(np.abs(y_solo))

# Combine the two logarithmic distributions into a 2D histogram
# We use a 2D histogram to represent spatial distribution across the solar disk
hist, xedges, yedges = np.histogram2d(log_abs_x, log_abs_y, bins=50, range=[[log_abs_x.min(), log_abs_x.max()], [log_abs_y.min(), log_abs_y.max()]])
hist = hist.astype(float)

# Create a histogram plot with proper labels and scaling
plt.figure(figsize=(12, 8))
plt.hist2d(log_abs_x, log_abs_y, bins=50, cmap='Blues', cmin=1)
plt.colorbar(label='Number of Flares')
plt.title('Logarithmic Spatial Distribution of Flares Across Solar Disk (as seen from Solar Orbiter)')
plt.xlabel('Log(|hpc_x_solo| in arcseconds)')
plt.ylabel('Log(|hpc_y_solo| in arcseconds)')
plt.grid(False)
plt.savefig("/outputs/histogram_log_xy_solo.png")
plt.close()

# Report summary statistics for both coordinates (in logs of absolute values)
log_stats = {
    'count': len(x_solo),
    'min_x': log_abs_x.min(),
    'q1_x': np.percentile(log_abs_x, 25),
    'median_x': np.median(log_abs_x),
    'q3_x': np.percentile(log_abs_x, 75),
    'max_x': log_abs_x.max(),
    'min_y': log_abs_y.min(),
    'q1_y': np.percentile(log_abs_y, 25),
    'median_y': np.median(log_abs_y),
    'q3_y': np.percentile(log_abs_y, 75),
    'max_y': log_abs_y.max()
}

report("log_xy_solo_stats", log_stats)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the distance of Solar Orbiter from the Sun affects the estimated GOES class of flares, r
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the columns to use
distance_col = 'solo_position_AU_distance'
flux_col = 'goes_estimated_mean_flux'

# Create a scatter plot with logarithmic y-axis for flux
plt.figure(figsize=(10, 6))
plt.scatter(df[distance_col], df[flux_col], s=1, alpha=0.6)

# Logarithmic y-axis for flux (goes_estimated_mean_flux)
plt.yscale('log')

# Labels and title
plt.title('Solar Orbiter Distance vs. GOES Estimated Mean Flux')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('GOES Estimated Mean Flux (log scale)')

# Add median flux values grouped by quartiles of distance
qcut_groups = pd.qcut(df[distance_col], q=4, duplicates='drop')
median_flux_by_group = df.groupby(qcut_groups).agg({flux_col: 'median'}).reset_index()
median_flux_by_group.columns = ['distance_quartile', 'median_flux']

# Plot the median lines for each quartile group
for i, row in median_flux_by_group.iterrows():
    plt.axhline(row['median_flux'], color='gray', linestyle='--', alpha=0.5, linewidth=1)

# Compute rank correlation between distance and flux
rank_corr = rank_correlation(df[distance_col], df[flux_col])

# Report the rank correlation and median flux by quartile group
report("rank_correlation_distance_flux", rank_corr)
report("median_flux_by_distance_quartile", median_flux_by_group)

# Save the plot
plt.savefig("/outputs/solar_orbiter_distance_vs_flux.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the heliographic longitude of flares varies by strength class and whether the distributi
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the groups: strong flares (M or X) and all others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Select relevant numeric column: heliographic longitude (hgs_lon)
# Filter out missing values
hgs_lon_data = df.dropna(subset=['hgs_lon'])

# Group by strength class and compute count and median hgs_lon
grouped = hgs_lon_data.groupby(['is_strong'])['hgs_lon']

# Compute count and median for each group
count_series = grouped.size()
median_series = grouped.median()

# Prepare the result for report
result_dict = {
    "n_flares_strong": count_series.get(True, 0),
    "n_flares_other": count_series.get(False, 0),
    "median_hgs_lon_strong": median_series.get(True, 0),
    "median_hgs_lon_other": median_series.get(False, 0)
}

# Prepare Series for report
series_result = pd.Series({
    "strong": [count_series.get(True, 0), median_series.get(True, 0)],
    "other": [count_series.get(False, 0), median_series.get(False, 0)]
}, name="flare_group_stats")

# Plot: one bar per group for count, one box per group for median hgs_lon
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 6))

# Bar plot: number of flares per group
ax1.bar(['Strong', 'Other'], [count_series.get(True, 0), count_series.get(False, 0)], color=['red', 'blue'])
ax1.set_title('Number of Flares by Strength Class')
ax1.set_xlabel('Strength Class')
ax1.set_ylabel('Count')
ax1.grid(axis='y', alpha=0.3)

# Box plot: median hgs_lon per group
ax2.boxplot([hgs_lon_data['hgs_lon'][hgs_lon_data['is_strong'] == True], 
             hgs_lon_data['hgs_lon'][hgs_lon_data['is_strong'] == False]], 
            labels=['Strong', 'Other'], patch_artist=True)
ax2.set_title('Distribution of Heliographic Longitude by Strength Class')
ax2.set_xlabel('Strength Class')
ax2.set_ylabel('Heliographic Longitude (degrees)')
ax2.grid(axis='y', alpha=0.3)

# Save plots
plt.tight_layout()
plt.savefig("/outputs/heliographic_longitude_by_strength.png")
plt.close()

# Hand over the computed numbers via report
report("n_flares_strong", count_series.get(True, 0))
report("n_flares_other", count_series.get(False, 0))
report("median_hgs_lon_strong", median_series.get(True, 0))
report("median_hgs_lon_other", median_series.get(False, 0))
report("flare_group_stats", series_result)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median 4-10 keV X-ray count for each heliographic longitude bin (0 to 180 degrees), stra
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define the groups: strong flares (goes_estimated_mean_class starts with 'M' or 'X') and non-strong
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Extract the 4-10 keV column and heliographic longitude
hgs_lon_data = df.dropna(subset=['hgs_lon', 'goes_estimated_mean_class']).copy()
hgs_lon_data = hgs_lon_data[hgs_lon_data['hgs_lon'].between(-179.9, 180)]

# Create bins for heliographic longitude (0 to 180 degrees)
lon_bins = [0, 60, 120, 180]
lon_labels = ['0-60', '60-120', '120-180']

# Group by longitude bin and strength category
grouped = hgs_lon_data.groupby(['hgs_lon', 'is_strong']).agg({
    '4-10 keV': 'median'
}).reset_index()

# Pivot to have one row per longitude bin and strength group
pivot = grouped.pivot_table(
    index='hgs_lon',
    columns='is_strong',
    values='4-10 keV',
    aggfunc='median'
)

# Rebin hgs_lon to the defined bins
import numpy as np
hgs_lon_data['bin'] = pd.cut(hgs_lon_data['hgs_lon'], bins=lon_bins, labels=lon_labels, right=False)

# Group by bin and strength
grouped_by_bin = hgs_lon_data.groupby(['bin', 'is_strong']).agg({
    '4-10 keV': ['count', 'median']
}).reset_index()

# Rename columns
grouped_by_bin.columns = ['bin', 'is_strong', 'count', 'median_4_10_kev']

# Convert is_strong to string and safely concatenate
grouped_by_bin['group_name'] = grouped_by_bin['bin'].astype(str) + ' - ' + grouped_by_bin['is_strong'].map({True: 'strong', False: 'non-strong'})

# Convert to Series with group names as index
grouped_by_bin_series = grouped_by_bin[['group_name', 'count', 'median_4_10_kev']].set_index('group_name')

# Plot the median 4-10 keV by longitude bin and strength group
plt.figure(figsize=(12, 6))
bar_width = 0.35
indices = range(len(lon_labels))
bins = [f"{label} - non-strong" for label in lon_labels] + [f"{label} - strong" for label in lon_labels]

# Create bar plot for median 4-10 keV
medians = grouped_by_bin_series['median_4_10_kev'].values
counts = grouped_by_bin_series['count'].values

# Plot bars for each group
x_positions = np.arange(len(bins))
plt.bar(x_positions, medians, width=bar_width, label='Median 4-10 keV', color=['skyblue', 'lightcoral'])
plt.xlabel('Heliographic Longitude Bin')
plt.ylabel('Median 4-10 keV X-ray Count')
plt.title('Median 4-10 keV X-ray Count by Heliographic Longitude Bin and Flare Strength')
plt.xticks(x_positions, bins, rotation=45)
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Save the plot
plt.savefig("/outputs/median_4_10_kev_by_lon_strength.png")
plt.close()

# Report the result
report("median_4_10_kev_by_lon_strength", grouped_by_bin_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
