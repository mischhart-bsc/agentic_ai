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
# Extract the start_UTC column and extract the month from it
df['start_UTC_month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flares_per_month = df['start_UTC_month'].value_counts().to_dict()

# Convert to dictionary with YYYY-MM keys
flares_per_month = dict(flares_per_month)

# Number of unique months
n_months = len(flares_per_month)

# Find the busiest month
busiest_month = max(flares_per_month, key=flares_per_month.get)
busiest_month_count = flares_per_month[busiest_month]

# Store in results
results["flares_per_month"] = flares_per_month
results["n_months"] = n_months
results["busiest_month"] = busiest_month
results["busiest_month_count"] = busiest_month_count

# Report the values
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
# Count flares and strong flares per year
results["flares_per_year"] = {}
results["n_strong"] = 0
results["pct_strong_per_year"] = {}

# Extract year from start_UTC and group by year
df_yearly = df.groupby(df['start_UTC'].dt.year)

for year in df_yearly.groups.keys():
    year_data = df_yearly.get_group(year)
    total_flares = len(year_data)
    results["flares_per_year"][year] = total_flares
    
    # Filter strong flares (goes_estimated_mean_class starts with 'M' or 'X')
    strong_flares = year_data[year_data['goes_estimated_mean_class'].str.startswith('M') | year_data['goes_estimated_mean_class'].str.startswith('X')]
    strong_count = len(strong_flares)
    results["n_strong"] += strong_count
    results["pct_strong_per_year"][year] = (strong_count / total_flares) * 100 if total_flares > 0 else 0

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
plt.figure(figsize=(12, 6))
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', color='blue')
plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45, fontsize=10)
plt.tight_layout()
plt.savefig("/outputs/monthly_flares_trend.png")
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
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the distribution of flare strength (by GOES class) correlates with the 4-10 keV X-ray count
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import pandas as pd
import matplotlib.pyplot as plt

# Define the two groups: strong flares (starts with 'M' or 'X') and others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Select the numeric column 4-10 keV (which is the general measure of flare size)
xray_counts = df['4-10 keV']

# Group by is_strong and compute the count and median of 4-10 keV counts
grouped = df.groupby('is_strong')['4-10 keV']

# Count number of flares in each group
flare_counts = grouped.size()

# Median of 4-10 keV for each group
median_xray = grouped.median()

# Create a Series with group names as index: 'strong' and 'non-strong'
group_names = ['strong', 'non-strong']
count_series = pd.Series(flare_counts.values, index=group_names)
median_series = pd.Series(median_xray.values, index=group_names)

# Report the computed numbers
report("flare_count_by_group", count_series)
report("median_4_10_kev_by_group", median_series)

# Create the plot
plt.figure(figsize=(10, 6))
bar_width = 0.4
index = range(len(group_names))

# Bar plot for counts
plt.bar(index, count_series, width=bar_width, label='Number of Flares', color=['red', 'blue'])

# Bar plot for median 4-10 keV
plt.bar([i + bar_width for i in index], median_series, width=bar_width, label='Median 4-10 keV (counts)', color=['orange', 'green'])

plt.xlabel('Flare Group')
plt.ylabel('Value')
plt.title('Distribution of Flare Strength vs. 4-10 keV X-ray Count')
plt.xticks([i + bar_width/2 for i in index], group_names)
plt.legend()
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Save the plot
plt.savefig("/outputs/flare_strength_vs_4_10_kev.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Map the flare locations on the Sun as seen from Solar Orbiter, showing spatial concentration pattern
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import numpy as np

# Select numeric columns for flare positions (only hpc_x_solo and hpc_y_solo are relevant for spatial location)
x_vals = df['hpc_x_solo'].dropna()
y_vals = df['hpc_y_solo'].dropna()

# Compute statistics for the distribution of flare locations
data = np.log10(np.abs(x_vals))  # Use log10 of absolute value for spread
data = np.concatenate([data, np.log10(np.abs(y_vals))])

# Histogram of log10 values
plt.figure(figsize=(10, 6))
plt.hist(data, bins=50, edgecolor='black', alpha=0.7, log=True)
plt.title('Logarithmic Histogram of Flare Positions (|hpc_x_solo| and |hpc_y_solo|)')
plt.xlabel('Log₁₀(|Position in arcseconds|)')
plt.ylabel('Count (log scale)')
plt.grid(True, alpha=0.3)
plt.savefig("/outputs/histogram_log_position.png")
plt.close()

# Report statistics for the log-transformed data
report("log_position_stats", pd.Series({
    "count": len(data),
    "min": np.min(data),
    "q1": np.percentile(data, 25),
    "median": np.median(data),
    "q3": np.percentile(data, 75),
    "max": np.max(data)
}))
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the distance of Solar Orbiter from the Sun affects the estimated strength of flares, to 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

# Extract the numeric columns: goes_estimated_mean_flux and solo_position_AU_distance
flux = df['goes_estimated_mean_flux']
distance = df['solo_position_AU_distance']

# Compute rank correlation between distance and flux
rank_corr = rank_correlation(distance, flux)

# Split distance into 4 equal groups using qcut
distance_groups = pd.qcut(distance, q=4, labels=False)

# Compute median flux in each group
median_flux_by_group = flux.groupby(distance_groups).median()

# Plot scatter plot with logarithmic y-axis (flux)
plt.figure(figsize=(10, 6))
plt.scatter(distance, flux, s=5, alpha=0.6, label='Flares')
plt.yscale('log')
plt.title('Solar Orbiter Distance vs. GOES Estimated Mean Flux')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('GOES Estimated Mean Flux (log scale)')
plt.grid(True, which="both", ls="--", alpha=0.3)

# Add median flux by distance group as a line or marker
plt.scatter(distance_groups.value_counts().index, median_flux_by_group, 
            s=100, c='red', marker='s', label='Median Flux by Distance Group', edgecolor='black')

# Add legend and save
plt.legend()
plt.savefig("/outputs/solar_orbiter_distance_vs_flux.png")
plt.close()

# Report computed values
report("rank_correlation_distance_flux", rank_corr)
report("median_flux_by_distance_group", median_flux_by_group)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the heliographic longitude of flares varies by GOES class to determine if strong flares 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter flares by GOES class to identify strong flares
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
other_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Extract heliographic longitude for both groups
strong_lon = strong_flares['hgs_lon'].dropna()
other_lon = other_flares['hgs_lon'].dropna()

# Compute median heliographic longitude for each group
median_lon_strong = strong_lon.median() if not strong_lon.empty else None
median_lon_other = other_lon.median() if not other_lon.empty else None

# Create a Series with group names and median values
median_series = pd.Series({
    "strong": median_lon_strong,
    "other": median_lon_other
})

# Create a DataFrame with group names and counts
count_series = pd.Series({
    "strong": len(strong_flares),
    "other": len(other_flares)
})

# Report the computed numbers
report("median_heliographic_longitude_by_group", median_series)
report("flare_count_by_group", count_series)

# Plot: one bar per group for median longitude
plt.figure(figsize=(10, 6))
group_names = ["strong", "other"]
medians = [median_lon_strong, median_lon_other]
bars = plt.bar(group_names, medians, color=['red', 'blue'], alpha=0.7)
plt.title("Median Heliographic Longitude of Flares by GOES Class Group")
plt.xlabel("Flare Group")
plt.ylabel("Median Heliographic Longitude (degrees)")
plt.ylim(-180, 180)
for i, bar in enumerate(bars):
    plt.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5,
             f'{medians[i]:.1f}', ha='center', va='bottom', fontsize=12)

plt.savefig("/outputs/median_heliographic_longitude_by_group.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median 4-10 keV X-ray count for strong flares, grouped by heliographic longitude, and co
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define strong flares (GOES class starts with M or X)
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by heliographic longitude (hgs_lon) and compute median 4-10 keV for strong and non-strong flares
strong_flares = df[df['is_strong']].copy()
non_strong_flares = df[~df['is_strong']].copy()

# Filter out missing hgs_lon values
strong_valid = strong_flares.dropna(subset=['hgs_lon'])
non_strong_valid = non_strong_flares.dropna(subset=['hgs_lon'])

# Compute median 4-10 keV by hgs_lon for both groups
median_strong_by_lon = strong_valid.groupby('hgs_lon')['4-10 keV'].median()
median_non_strong_by_lon = non_strong_valid.groupby('hgs_lon')['4-10 keV'].median()

# Combine into a single DataFrame with group names as index
grouped_medians = pd.DataFrame({
    'strong_median': median_strong_by_lon,
    'non_strong_median': median_non_strong_by_lon
}).fillna(0)

# Create a plot: one bar per group (strong vs non-strong), showing median values
plt.figure(figsize=(12, 6))
bar_width = 0.35
index = range(len(grouped_medians))

# Plot medians for strong and non-strong flares
plt.bar([i - bar_width/2 for i in index], grouped_medians['strong_median'], width=bar_width, label='Strong Flares', align='center')
plt.bar([i + bar_width/2 for i in index], grouped_medians['non_strong_median'], width=bar_width, label='Non-Strong Flares', align='center')

plt.title('Median 4-10 keV X-ray Count by Heliographic Longitude')
plt.xlabel('Heliographic Longitude (degrees)')
plt.ylabel('Median 4-10 keV Count')
plt.xticks(index, [f'{i:.1f}' for i in index], rotation=45)
plt.ylim(0, max(grouped_medians['strong_median'].max(), grouped_medians['non_strong_median'].max()) * 1.1)
plt.legend()

# Save the plot
plt.savefig("/outputs/median_4_10_kev_by_lon.png")
plt.close()

# Report the series with group names and median values
report("median_4_10_kev_by_lon", grouped_medians)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
