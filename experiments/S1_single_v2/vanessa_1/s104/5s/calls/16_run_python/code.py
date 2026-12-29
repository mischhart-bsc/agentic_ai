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
# Extract the year-month from start_UTC and count flares per month
df['month'] = df['start_UTC'].dt.to_period('M')
flares_per_month = df['month'].value_counts().to_dict()

# Total number of months
n_months = len(flares_per_month)

# Find the busiest month
busiest_month = max(flares_per_month, key=flares_per_month.get)
busiest_month_count = flares_per_month[busiest_month]

# Store results in the results dictionary
results["flares_per_month"] = flares_per_month
results["n_months"] = n_months
results["busiest_month"] = busiest_month
results["busiest_month_count"] = busiest_month_count
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Count all flares and the strong flares per calendar year, for every year in the data.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract year from start_UTC and count flares per year
df['year'] = df['start_UTC'].dt.year

# Count total flares and strong flares per year
flares_per_year = df['year'].value_counts().to_dict()
total_flares = df.shape[0]

# Identify strong flares (goes_estimated_mean_class starts with 'M' or 'X')
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Count strong flares per year
strong_flares_per_year = df[df['is_strong']]['year'].value_counts().to_dict()

# Calculate percentage of strong flares per year
pct_strong_per_year = {}
for year in flares_per_year:
    total = flares_per_year[year]
    strong = strong_flares_per_year.get(year, 0)
    pct_strong_per_year[year] = strong / total * 100 if total > 0 else 0

# Store results
results["flares_per_year"] = flares_per_year
results["n_strong"] = sum(strong_flares_per_year.values())
results["pct_strong_per_year"] = pct_strong_per_year
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Decide from results["pct_strong_per_year"] whether the share of strong flares rises from each year t
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Check if the share of strong flares increases from year to year (2022 to 2025 inclusive)
pct_strong_list = list(results["pct_strong_per_year"].values())
years = list(results["pct_strong_per_year"].keys())

# Extract percentages from 2022 to 2025 (inclusive)
pct_2022_2025 = [results["pct_strong_per_year"][year] for year in years if year in ["2022", "2023", "2024", "2025"]]

# Check if each subsequent year has a higher percentage than the previous
strong_share_increasing = True
for i in range(1, len(pct_2022_2025)):
    if pct_2022_2025[i] <= pct_2022_2025[i-1]:
        strong_share_increasing = False
        break

results["strong_share_increasing"] = strong_share_increasing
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
share = pd.Series(results['pct_strong_per_year'])
# Draw a bar plot of the share of strong flares per year
plt.figure(figsize=(10, 6))
plt.bar(share.index, share.values, color='skyblue', edgecolor='navy', linewidth=1.2)
plt.title('Share of Strong Flares (M/X Class) by Year')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.ylim(0, 10)  # Ensure the scale is visible and appropriate

# Save the plot
plt.savefig("/outputs/share_of_strong_flares_by_year.png", dpi=300, bbox_inches='tight')
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine the relationship between the 4-10 keV and 10-15 keV X-ray counts to understand how lower and
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Compute summary statistics for 4-10 keV and 10-15 keV columns
stats_4to10 = df['4-10 keV'].agg(['count', 'min', 'median', 'mean', 'max'])
stats_10to15 = df['10-15 keV'].agg(['count', 'min', 'median', 'mean', 'max'])

# Report the summary statistics
report("Summary Statistics: 4-10 keV", stats_4to10)
report("Summary Statistics: 10-15 keV", stats_10to15)

# Create a histogram of the logarithm of 4-10 keV and 10-15 keV counts
plt.figure(figsize=(14, 7))
plt.subplot(1, 2, 1)
plt.hist(np.log10(df['4-10 keV']), bins=50, color='skyblue', edgecolor='black')
plt.title('Logarithmic Distribution of 4-10 keV Counts')
plt.xlabel('Log₁₀(4-10 keV Counts)')
plt.ylabel('Frequency')

plt.subplot(1, 2, 2)
plt.hist(np.log10(df['10-15 keV']), bins=50, color='lightcoral', edgecolor='black')
plt.title('Logarithmic Distribution of 10-15 keV Counts')
plt.xlabel('Log₁₀(10-15 keV Counts)')
plt.ylabel('Frequency')

plt.tight_layout()
plt.savefig("/outputs/energy_band_log_histogram.png", dpi=300, bbox_inches='tight')
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Explore whether the distance of Solar Orbiter from the Sun influences the observed GOES class of fla
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Compute the rank correlation between goes_estimated_mean_flux and solo_position_AU_distance
rank_corr = rank_correlation(df['goes_estimated_mean_flux'], df['solo_position_AU_distance'])
report("Rank Correlation between goes_estimated_mean_flux and solo_position_AU_distance", rank_corr)

# Divide the data into four equal groups based on solo_position_AU_distance using qcut
groups = pd.qcut(df['solo_position_AU_distance'], q=4, duplicates='drop')

# Compute median goes_estimated_mean_flux for each group
median_flux_by_group = df.groupby(groups)['goes_estimated_mean_flux'].median()

# Report the medians
report("Median goes_estimated_mean_flux by quartile of solo_position_AU_distance", median_flux_by_group)

# Create a scatter plot with logarithmic y-axis (goes_estimated_mean_flux)
plt.figure(figsize=(10, 6))
plt.scatter(df['solo_position_AU_distance'], np.log10(df['goes_estimated_mean_flux']), s=1, alpha=0.6, color='blue')
plt.title('Scatter Plot of Solar Orbiter Distance vs. Log₁₀(goestimated_mean_flux)')
plt.xlabel('Solar Orbiter Distance (AU)')
plt.ylabel('Log₁₀(GOES Estimated Mean Flux)')
plt.grid(True, alpha=0.3)
plt.xlim(0.29, 1.02)
plt.xscale('linear')
plt.yscale('log')
plt.savefig("/outputs/solo_distance_vs_flux_log.png", dpi=300, bbox_inches='tight')
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Explore whether flares occurring at specific heliographic longitudes (e.g., near active regions) are
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Identify strong and non-strong flares based on goes_estimated_mean_class
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by heliographic longitude (hgs_lon) and classify flares
df['hgs_lon_group'] = pd.cut(df['hgs_lon'], bins=10, labels=False, include_lowest=True)

# Compute number of flares and median 4-10 keV counts for each group
strong_flares = df[df['is_strong']]
non_strong_flares = df[~df['is_strong']]

# Count flares and median 4-10 keV counts per hgs_lon_group
strong_counts = strong_flares.groupby('hgs_lon_group').size()
strong_median_4to10 = strong_flares.groupby('hgs_lon_group')['4-10 keV'].median()

non_strong_counts = non_strong_flares.groupby('hgs_lon_group').size()
non_strong_median_4to10 = non_strong_flares.groupby('hgs_lon_group')['4-10 keV'].median()

# Combine into a single Series for the counts and medians
report("Number of strong flares per hgs_lon_group", strong_counts)
report("Median 4-10 keV for strong flares per hgs_lon_group", strong_median_4to10)
report("Number of non-strong flares per hgs_lon_group", non_strong_counts)
report("Median 4-10 keV for non-strong flares per hgs_lon_group", non_strong_median_4to10)

# Create a side-by-side bar plot for flare counts per group
plt.figure(figsize=(14, 8))
x = range(10)
width = 0.4

plt.bar([i - width/2 for i in x], strong_counts, width, label='Strong Flares', color='skyblue', edgecolor='black')
plt.bar([i + width/2 for i in x], non_strong_counts, width, label='Non-Strong Flares', color='lightcoral', edgecolor='black')

plt.xlabel('Heliographic Longitude Group (0–10)')
plt.ylabel('Number of Flares')
plt.title('Number of Strong and Non-Strong Flares by Heliographic Longitude Group')
plt.xticks(x, [f'Group {i}' for i in range(10)])
plt.legend()
plt.grid(axis='y', alpha=0.3)
plt.savefig("/outputs/flare_count_by_lon_group.png", dpi=300, bbox_inches='tight')
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine whether strong flares are more likely to occur at high heliographic longitudes (e.g., near a
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Identify strong flares and group by heliographic longitude
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Create groups based on hgs_lon using quartiles
df['hgs_lon_group'] = pd.qcut(df['hgs_lon'], q=4, duplicates='drop')

# Compute median 4-10 keV and 10-15 keV for strong flares in each group
strong_flares = df[df['is_strong']]
strong_median_4to10 = strong_flares.groupby('hgs_lon_group')['4-10 keV'].median()
strong_median_10to15 = strong_flares.groupby('hgs_lon_group')['10-15 keV'].median()

# Report median values
report("Median 4-10 keV for strong flares per hgs_lon_group", strong_median_4to10)
report("Median 10-15 keV for strong flares per hgs_lon_group", strong_median_10to15)

# Compute rank correlation between 4-10 keV and 10-15 keV for strong flares only
rank_corr_energy = rank_correlation(strong_flares['4-10 keV'], strong_flares['10-15 keV'])

# Report correlation
report("Rank correlation between 4-10 keV and 10-15 keV for strong flares", rank_corr_energy)

# Create a scatter plot with logarithmic y-axis for 10-15 keV counts
plt.figure(figsize=(10, 6))
plt.scatter(strong_flares['hgs_lon'], np.log10(strong_flares['10-15 keV']), s=1, alpha=0.6, color='blue')
plt.title('Strong Flares: Heliographic Longitude vs. Log₁₀(10-15 keV Counts)')
plt.xlabel('Heliographic Longitude (degrees)')
plt.ylabel('Log₁₀(10-15 keV Counts)')
plt.grid(True, alpha=0.3)
plt.xlim(-180, 180)
plt.ylim(0, 10)
plt.savefig("/outputs/strong_flares_lon_vs_log_10_15keV.png", dpi=300, bbox_inches='tight')
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Investigate whether the strength of flares varies with solar latitude and whether the observed flux 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Compute rank correlation between goes_estimated_mean_flux and hgs_lat
rank_corr_flux_lat = rank_correlation(df['goes_estimated_mean_flux'], df['hgs_lat'])

# Divide the data into four equal groups based on hgs_lat using qcut
hgs_lat_groups = pd.qcut(df['hgs_lat'], q=4, duplicates='drop')

# Compute median goes_estimated_mean_flux for each group
median_flux_by_group = df.groupby(hgs_lat_groups)['goes_estimated_mean_flux'].median()

# Report the median values and correlation
report("Rank correlation between goes_estimated_mean_flux and hgs_lat", rank_corr_flux_lat)
report("Median goes_estimated_mean_flux by quartile of hgs_lat", median_flux_by_group)

# Create a scatter plot with logarithmic y-axis for goes_estimated_mean_flux
plt.figure(figsize=(10, 6))
plt.scatter(df['hgs_lat'], np.log10(df['goes_estimated_mean_flux']), s=1, alpha=0.6, color='blue')
plt.title('Solar Latitude vs. Log₁₀(GOES Estimated Mean Flux)')
plt.xlabel('Heliographic Latitude (degrees)')
plt.ylabel('Log₁₀(GOES Estimated Mean Flux)')
plt.grid(True, alpha=0.3)
plt.ylim(0, 10)
plt.xlim(-89.34, 89.34)
plt.savefig("/outputs/solar_latitude_vs_log_flux.png", dpi=300, bbox_inches='tight')
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
