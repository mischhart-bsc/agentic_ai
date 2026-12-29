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
# Extract the month from start_UTC and count flares per month
df['month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flare_counts = df['month'].value_counts().to_dict()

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
results["flares_per_year"] = {}
results["n_strong"] = 0
results["pct_strong_per_year"] = {}

years = df["start_UTC"].dt.year.unique()
for year in years:
    year_mask = df["start_UTC"].dt.year == year
    total_flares = len(df[year_mask])
    results["flares_per_year"][year] = total_flares
    
    # Filter strong flares: goes_estimated_mean_class starts with 'M' or 'X'
    strong_mask = (df["goes_estimated_mean_class"].str.startswith('M')) | (df["goes_estimated_mean_class"].str.startswith('X'))
    strong_in_year = df[year_mask & strong_mask]
    strong_count = len(strong_in_year)
    results["n_strong"] += strong_count
    results["pct_strong_per_year"][year] = (strong_count / total_flares) * 100 if total_flares > 0 else 0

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
plt.figure(figsize=(12, 6))
plt.plot(monthly.index, monthly.values, marker='o', linestyle='-', color='blue')
plt.title('Monthly Number of Solar Flares (February 2021 to February 2026)')
plt.xlabel('Month')
plt.ylabel('Number of Flares')
plt.xticks(rotation=45, fontsize=10)
plt.grid(True, alpha=0.3)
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
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Plot the distribution of flare strength (GOES class) against the 4-10 keV count rate to show how the
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Extract the numeric column 'goes_estimated_mean_flux' and the 4-10 keV count rate
flux = df['goes_estimated_mean_flux']
four_to_ten_kev = df['4-10 keV']

# Compute rank correlation between the two columns
rank_corr = rank_correlation(flux, four_to_ten_kev)

# Divide the flux data into four equal quantile groups
flux_quantiles = pd.qcut(flux, q=4, labels=False)

# Compute median of 4-10 keV in each group
median_four_to_ten = four_to_ten_kev.groupby(flux_quantiles).median()

# Create scatter plot with log scale on the 4-10 keV axis
plt.figure(figsize=(10, 6))
plt.scatter(flux, four_to_ten_kev, s=1, alpha=0.6, label='Flares')
plt.yscale('log')
plt.title('Distribution of Flare Strength vs 4-10 keV Count Rate')
plt.xlabel('GOES Estimated Mean Flux')
plt.ylabel('4-10 keV Count Rate (log scale)')
plt.grid(True, which="both", ls="--", alpha=0.3)

# Annotate the median 4-10 keV in each quartile group
for i in range(4):
    med = median_four_to_ten.iloc[i]
    plt.text(flux.quantile(0.25) + (i * 0.25), med, f'Q{i+1} median: {med:.1f}', 
             fontsize=8, color='blue', ha='left', va='bottom')

# Add rank correlation value as text
plt.text(0.02, 0.98, f"Rank Correlation: {rank_corr:.3f}", 
         transform=plt.gca().transAxes, fontsize=10, 
         bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.8))

# Save the plot
plt.savefig("/outputs/flare_strength_vs_intensity.png")
plt.close()

# Report computed values
report("rank_correlation", rank_corr)
report("median_4to10_kev_by_quartile", median_four_to_ten)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the flare positions (X-axis) at different solar orbital distances to see if the distance fro
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define the columns for solar orbital distance and flare position (X-axis)
solo_position_AU_distance = 'solo_position_AU_distance'
hpc_x_solo = 'hpc_x_solo'

# Create a scatter plot with logarithmic y-axis for hpc_x_solo (flare position)
plt.figure(figsize=(10, 6))
plt.scatter(df[solo_position_AU_distance], df[hpc_x_solo], s=1, alpha=0.6)

# Set logarithmic y-axis to handle large variations in flare positions
plt.yscale('log')

# Add labels and title
plt.title('Flare Position (hpc_x_solo) vs Solar Orbiter Distance from Sun (AU)')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('Flare Position (arcseconds) [log scale]')

# Add rank correlation between the two variables
corr_rank = rank_correlation(df[solo_position_AU_distance], df[hpc_x_solo])
report("rank_correlation_hpc_x_solo_vs_solo_distance", corr_rank)

# Split the data into four equally sized groups based on solo_position_AU_distance
quartiles = pd.qcut(df[solo_position_AU_distance], q=4, duplicates='drop')
median_by_quartile = df[hpc_x_solo].groupby(quartiles).median()

# Report the median flare positions in each quartile
report("median_hpc_x_solo_by_quartile_of_distance", median_by_quartile)

# Save the plot
plt.savefig("/outputs/flare_position_vs_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the distribution of strong flares (M/X class) across different Solar Orbiter distances from 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter strong flares (M or X class)
strong_flares = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]
other_flares = df[~(df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X'))]

# Extract solo_position_AU_distance for both groups
strong_distances = strong_flares['solo_position_AU_distance']
other_distances = other_flares['solo_position_AU_distance']

# Compute median distance for each group
median_strong = strong_distances.median()
median_other = other_distances.median()

# Create a Series with group names as index
distribution = pd.Series({
    'strong': median_strong,
    'other': median_other
})

# Report the median values
report("median_solo_position_AU_distance_by_group", distribution)

# Plot: one bar per group (median distance)
plt.figure(figsize=(8, 6))
ax = plt.bar(['strong', 'other'], [median_strong, median_other], color=['skyblue', 'lightcoral'])
plt.title('Median Solar Orbiter Distance from Sun for Strong vs Other Flares')
plt.xlabel('Flare Group')
plt.ylabel('Median Distance (AU)')
plt.ylim(0, 1.1)
plt.tight_layout()
plt.savefig("/outputs/median_solo_position_AU_distance_by_group.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the distribution of flare positions (hpc_x_solo) for flares with and without imaging errors,
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define groups: strong flares (goes_estimated_mean_class starts with 'M' or 'X') and non-strong
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Filter for valid imaging data: only consider flares where error_with_imaging is False (no error)
# We'll create two groups: strong and non-strong, each with and without imaging errors
groups = {
    'strong': df[df['is_strong']],
    'non_strong': df[~df['is_strong']]
}

# Create a DataFrame with the distribution of hpc_x_solo for each group, stratified by imaging error
grouped_data = {}
for group_name in ['strong', 'non_strong']:
    # Filter by imaging error status
    with_imaging_error = groups[group_name][groups[group_name]['error_with_imaging']]
    without_imaging_error = groups[group_name][~groups[group_name]['error_with_imaging']]
    
    # Remove any rows with missing values in hpc_x_solo before computing median
    with_imaging_error = with_imaging_error.dropna(subset=['hpc_x_solo'])
    without_imaging_error = without_imaging_error.dropna(subset=['hpc_x_solo'])
    
    # Store the median of hpc_x_solo for each subset
    grouped_data[group_name] = {
        'n': len(with_imaging_error),
        'median_hpc_x': with_imaging_error['hpc_x_solo'].median() if len(with_imaging_error) > 0 else None
    }

# Create a Series with group names and median values
median_series = pd.Series(
    [
        grouped_data['strong']['median_hpc_x'],
        grouped_data['non_strong']['median_hpc_x']
    ],
    index=['strong', 'non_strong']
)

# Replace None values with 0 to avoid TypeError in plotting
median_series = median_series.fillna(0)

# Create a bar plot for median hpc_x_solo
plt.figure(figsize=(10, 6))
plt.bar(median_series.index, median_series.values, color=['skyblue', 'lightcoral'])
plt.title('Median Flare Position (hpc_x_solo) by Flare Strength and Imaging Error Status')
plt.xlabel('Flare Group (Strength)')
plt.ylabel('Median hpc_x_solo (arcseconds)')
plt.ylim(bottom=0)
plt.grid(axis='y', alpha=0.3)

# Save the plot
plt.savefig("/outputs/median_hpc_x_solo_by_strength.png")
plt.close()

# Report the numbers
report("n_flares_strong_with_error", grouped_data['strong']['n'])
report("n_flares_non_strong_with_error", grouped_data['non_strong']['n'])
report("median_hpc_x_solo_strong", median_series['strong'])
report("median_hpc_x_solo_non_strong", median_series['non_strong'])
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median flare position (in arcseconds from disk center) by strength class (M or X), and p
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter data: strong flares (goes_estimated_mean_class starts with 'M' or 'X')
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
other_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Extract positions for each group
strong_positions_x = strong_flares['hpc_x_solo']
strong_positions_y = strong_flares['hpc_y_solo']

other_positions_x = other_flares['hpc_x_solo']
other_positions_y = other_flares['hpc_y_solo']

# Compute median positions for each group
median_strong_x = strong_positions_x.median()
median_strong_y = strong_positions_y.median()
median_other_x = other_positions_x.median()
median_other_y = other_positions_y.median()

# Count number of flares in each group
n_strong = len(strong_flares)
n_other = len(other_flares)

# Create a Series with group names as index
positions_median = pd.Series({
    'strong': pd.Series([median_strong_x, median_strong_y]),
    'other': pd.Series([median_other_x, median_other_y])
})

# Create a DataFrame with the counts and medians
result_df = pd.DataFrame({
    'n_flares': [n_strong, n_other],
    'median_x': [median_strong_x, median_other_x],
    'median_y': [median_strong_y, median_other_y]
}, index=['strong', 'other'])

# Plot: box plots for x and y positions by group
fig, ax = plt.subplots(1, 2, figsize=(14, 6))

# Box plot for hpc_x_solo
box_x = ax[0].boxplot([
    strong_positions_x,
    other_positions_x
], labels=['Strong', 'Other'], patch_artist=True)
ax[0].set_title('Distribution of Flare Positions (hpc_x_solo)')
ax[0].set_xlabel('Flare Strength Class')
ax[0].set_ylabel('Position (arcseconds from disk center)')
ax[0].set_xticklabels(['Strong', 'Other'])

# Box plot for hpc_y_solo
box_y = ax[1].boxplot([
    strong_positions_y,
    other_positions_y
], labels=['Strong', 'Other'], patch_artist=True)
ax[1].set_title('Distribution of Flare Positions (hpc_y_solo)')
ax[1].set_xlabel('Flare Strength Class')
ax[1].set_ylabel('Position (arcseconds from disk center)')
ax[1].set_xticklabels(['Strong', 'Other'])

# Adjust layout
plt.tight_layout()

# Save plot
plt.savefig("/outputs/flare_position_distribution.png")

# Report the computed values
report("median_position_by_strength_class", result_df)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
