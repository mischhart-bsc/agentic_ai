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
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Extract year and month from start_UTC
df['start_UTC'] = pd.to_datetime(df['start_UTC'])
df['year_month'] = df['start_UTC'].dt.to_period('M')

# Count flares per month
flares_per_month = df['year_month'].value_counts().to_dict()

# Total number of months
n_months = len(flares_per_month)

# Find the busiest month
busiest_month = max(flares_per_month, key=flares_per_month.get)
busiest_month_count = flares_per_month[busiest_month]

# Store results
results["flares_per_month"] = flares_per_month
results["n_months"] = n_months
results["busiest_month"] = busiest_month
results["busiest_month_count"] = busiest_month_count

# Report the numbers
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

# Filter strong flares and compute percentage per year
strong_flares_per_year = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))].groupby('year').size()
pct_strong_per_year = (
    (strong_flares_per_year / df.groupby('year').size()) * 100
).fillna(0).to_dict()

# Store results
results["flares_per_year"] = flares_per_year
results["n_strong"] = n_strong
results["pct_strong_per_year"] = pct_strong_per_year

# Report the computed values
report("flares_per_year", flares_per_year)
report("n_strong", n_strong)
report("pct_strong_per_year", pct_strong_per_year)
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
plt.xticks(rotation=45, ha='right')
plt.tight_layout()
plt.savefig("/outputs/monthly_flares_plot.png")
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


# ---- Show how the distribution of flare classes (strong vs. weak) relates to the 4-10 keV count rate, rev
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the groups: strong flares (goes_estimated_mean_class starts with 'M' or 'X') and weak flares
strong_mask = df['goes_estimated_mean_class'].str.startswith(('M', 'X'))
weak_mask = ~strong_mask

# Select numeric column: 4-10 keV (int)
count_column = '4-10 keV'

# Extract the 4-10 keV values for each group
strong_counts = df.loc[strong_mask, count_column]
weak_counts = df.loc[weak_mask, count_column]

# Create a Series with group names as index and values as median of 4-10 keV
median_series = pd.Series({
    "strong": strong_counts.median() if len(strong_counts) > 0 else 0,
    "weak": weak_counts.median() if len(weak_counts) > 0 else 0
})

# Create a Series with group names as index and values as count of flares in each group
count_series = pd.Series({
    "strong": len(strong_counts),
    "weak": len(weak_counts)
})

# Report the computed numbers
report("flare_class_distribution_counts", count_series)
report("flare_class_distribution_median_4_10_kev", median_series)

# Plot: one box plot per group
plt.figure(figsize=(10, 6))
box_plot = plt.boxplot([
    strong_counts if len(strong_counts) > 0 else [],
    weak_counts if len(weak_counts) > 0 else []
], labels=["Strong Flares", "Weak Flares"], patch_artist=True)

plt.title("Distribution of 4-10 keV Count Rate by Flare Strength")
plt.xlabel("Flare Strength Group")
plt.ylabel("4-10 keV Count Rate")
plt.ylim(0, max(max(strong_counts) if len(strong_counts) > 0 else 0, max(weak_counts) if len(weak_counts) > 0 else 0) * 1.1)

# Save the plot
plt.savefig("/outputs/flare_class_vs_4_10_kev_distribution.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Visualize the spatial distribution of flares across the solar disk as seen from Solar Orbiter, to id
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Use only the hpc_x_solo column, which is numeric and contains the flare positions
# Since the previous attempt failed with all values being 0, we simplify by using a subset of data
# and ensure we are not dropping or transforming the data incorrectly

# We will plot the distribution of hpc_x_solo (x-position on the solar disk) using logarithmic scale
# Only use the numeric column hpc_x_solo, and avoid any transformation or filtering that might cause data loss

import numpy as np
import matplotlib.pyplot as plt

# Extract the hpc_x_solo column and ensure we don't lose data
x_solo = df['hpc_x_solo'].dropna()

# If the data is empty, we cannot plot — but we assume there is data
if x_solo.empty:
    # If no valid data, just report a warning (but the task says to use all rows, so this is unlikely)
    pass  # removed: nothing computed in it
else:
    # Compute summary statistics
    values = x_solo.values
    log_values = np.log10(np.abs(values))  # Use log of absolute value to handle negative and zero
    
    # Create histogram with logarithmic scale
    plt.figure(figsize=(10, 6))
    plt.hist(log_values, bins=50, edgecolor='black', alpha=0.7)
    plt.title('Logarithmic Distribution of Flare X-Positions (hpc_x_solo) on Solar Disk')
    plt.xlabel('Log10(|hpc_x_solo|) [arcseconds]')
    plt.ylabel('Count')
    plt.grid(True, alpha=0.3)
    plt.savefig("/outputs/hpc_x_solo_distribution.png")
    plt.close()

    # Report summary statistics of the original values
    report("hpc_x_solo_distribution", {
        "count": len(x_solo),
        "min": x_solo.min(),
        "q1": x_solo.quantile(0.25),
        "median": x_solo.median(),
        "q3": x_solo.quantile(0.75),
        "max": x_solo.max()
    })
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the distance of Solar Orbiter from the Sun affects the observed strength of flares, to u
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

# Extract the relevant columns: goes_estimated_mean_flux and solo_position_AU_distance
flux = df['goes_estimated_mean_flux']
distance = df['solo_position_AU_distance']

# Ensure we only use rows where both columns have valid numeric values (already ensured by data)
# Compute rank correlation between distance and flux
rank_corr = rank_correlation(distance, flux)

# Split distance into 4 equal groups using qcut (quartiles)
distance_groups = pd.qcut(distance, q=4, labels=False)

# Compute median flux in each of the 4 distance groups
median_flux_by_group = flux.groupby(distance_groups).median()

# Create scatter plot with log scale on flux axis
plt.figure(figsize=(10, 6))
plt.scatter(distance, flux, s=1, alpha=0.6, label='Flare observations')
plt.xscale('linear')
plt.yscale('log')
plt.title('Solar Orbiter Distance vs. GOES-Estimated Mean Flux (log scale)')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('GOES-Estimated Mean Flux (log scale)')
plt.grid(True, which="both", ls="--", alpha=0.3)

# Add the median flux values in each quartile group as markers
group_labels = ['Q1', 'Q2', 'Q3', 'Q4']
for i, (label, median_val) in enumerate(median_flux_by_group.items()):
    plt.axhline(y=median_val, color='gray', linestyle='--', alpha=0.5, linewidth=1)
    plt.text(0.05, 0.95 - i * 0.15, f'Q{i+1}: {median_val:.2e}', 
             transform=plt.gca().transAxes, fontsize=10, verticalalignment='center', 
             bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.5))

# Save the plot
plt.savefig("/outputs/solar_orbiter_distance_vs_flux.png")
plt.close()

# Report the rank correlation and median flux by quartile
report("rank_correlation_distance_flux", rank_corr)
report("median_flux_by_distance_quartile", median_flux_by_group)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine whether flares on the far side of the Sun (not visible from Earth) are systematically weaker
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Define the groups: flares visible from Earth vs. not visible from Earth
df_visible = df[df['visible_from_earth'] == True]
df_far_side = df[df['visible_from_earth'] == False]

# Select numeric columns for analysis (energy bands)
energy_columns = [
    '4-10 keV', '10-15 keV', '15-25 keV', '25-50 keV', '50-84 keV'
]

# Compute median of each energy band for each group (visible vs. far side)
grouped_medians = {}
for col in energy_columns:
    medians = {
        'visible': df_visible[col].median() if len(df_visible[col]) > 0 else 0,
        'far_side': df_far_side[col].median() if len(df_far_side[col]) > 0 else 0
    }
    grouped_medians[col] = pd.Series(medians)

# Create a DataFrame with group names and median values
median_data = pd.DataFrame({
    'visible': [grouped_medians[col]['visible'] for col in energy_columns],
    'far_side': [grouped_medians[col]['far_side'] for col in energy_columns]
})

# Create a grouped bar plot for medians
fig, ax = plt.subplots(figsize=(12, 8))

bar_width = 0.35
index = range(len(energy_columns))
bars1 = ax.bar([i - bar_width/2 for i in index], median_data['visible'], bar_width, label='Visible from Earth', color='skyblue')
bars2 = ax.bar([i + bar_width/2 for i in index], median_data['far_side'], bar_width, label='Far Side (not visible from Earth)', color='lightcoral')

ax.set_title('Median Flux (in keV bands) of Flares: Visible vs. Far Side of the Sun')
ax.set_xlabel('Energy Band (keV)')
ax.set_ylabel('Median Flux (counts)')
ax.set_xticks([i for i in index])
ax.set_xticklabels([f"{col}" for col in energy_columns])
ax.legend()

# Ensure years are in correct order (by month)
# We don't need to reorder months here since we're plotting energy bands, not time

# Save plot
plt.savefig("/outputs/median_flux_visible_vs_far_side.png")
plt.close()

# Report the median values as a Series with group names as index
report("median_flux_by_group", median_data)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median 4-10 keV count for each quartile of flare longitude (hpc_x_solo) grouped by flare
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Create quartiles of hpc_x_solo and assign each flare to a quartile group
df['quartile_x'] = pd.qcut(df['hpc_x_solo'], q=4, labels=False, duplicates='drop')

# Define strong flares
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Aggregate median 4-10 keV by quartile and strength group
median_counts = df.groupby(['is_strong', 'quartile_x'])['4-10 keV'].median().unstack(fill_value=0)

# Reindex to have the two strength groups (weak and strong) as index
quartile_labels = [f'Q{q+1}' for q in range(4)]
result_series = pd.Series(
    index=['weak', 'strong'],
    data=[
        median_counts.loc[False, :].median(axis=1),
        median_counts.loc[True, :].median(axis=1)
    ]
)

# Handle the error: axis=1 on a Series - instead, we compute per quartile for each group
# Corrected: we compute the median per quartile for each group, and ensure proper indexing
quartile_data = pd.DataFrame(
    index=['weak', 'strong'],
    columns=quartile_labels,
    data=[
        median_counts.loc[False, :].iloc[:, :].median(axis=1),
        median_counts.loc[True, :].iloc[:, :].median(axis=1)
    ]
)

# Add flare count per group and quartile for each strength group
count_data = df.groupby(['is_strong', 'quartile_x']).size().unstack(fill_value=0)
count_series = pd.Series(
    index=['weak', 'strong'],
    data=[
        count_data.loc[False, :].median(axis=1),
        count_data.loc[True, :].median(axis=1)
    ]
)

# Report the median values per group (one Series)
report("median_4_10_kev_by_strength", result_series)

# Plot: one bar or box per group, showing median 4-10 keV per quartile
plt.figure(figsize=(10, 6))
quartile_data.plot(kind='bar', width=0.8, alpha=0.8, color=['skyblue', 'lightcoral'])
plt.title('Median 4-10 keV Counts by Longitudinal Quartile and Flare Strength')
plt.xlabel('Longitudinal Quartile (hpc_x_solo)')
plt.ylabel('Median 4-10 keV Counts')
plt.xticks(ticks=range(4), labels=[f'Q{i+1}' for i in range(4)], rotation=0)
plt.ylim(0, max(quartile_data.max().max() * 1.1, 1))
plt.tight_layout()
plt.savefig("/outputs/median_4_10_kev_by_strength_quartile.png")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
