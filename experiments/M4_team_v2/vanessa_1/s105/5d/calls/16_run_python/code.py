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
df['year'] = df['start_UTC'].dt.year

# Total flares per year
yearly_flares = df.groupby('year').size()
results["flares_per_year"] = yearly_flares.to_dict()

# Count strong flares (where goes_estimated_mean_class starts with 'M' or 'X')
strong_mask = df['goes_estimated_mean_class'].str.startswith(('M', 'X'))
strong_flares = strong_mask.sum()
results["n_strong"] = strong_flares

# Share of strong flares per year
yearly_flares_series = df.groupby('year').size()
strong_by_year = df.loc[strong_mask, 'year'].value_counts().reindex(yearly_flares_series.index, fill_value=0)
results["pct_strong_per_year"] = {
    year: (strong_count / total_count) * 100 
    for year, strong_count in strong_by_year.items() 
    for total_count in [yearly_flares.get(year, 0)]
    if total_count > 0
}

# Correctly compute percentage per year
pct_per_year = {}
for year in yearly_flares.index:
    year_count = yearly_flares.get(year, 0)
    strong_in_year = strong_mask & (df['year'] == year).fillna(False)
    strong_count = strong_in_year.sum()
    if year_count > 0:
        pct_per_year[year] = (strong_count / year_count) * 100
results["pct_strong_per_year"] = pct_per_year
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
plt.tight_layout()
plt.savefig("/outputs/monthly_flares_ticked.png")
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
import matplotlib.pyplot as plt

# Define the groups: strong flares (starts with M or X) and all others
df_strong = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
df_other = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Extract the 4-10 keV counts for each group
strong_counts = df_strong['4-10 keV']
other_counts = df_other['4-10 keV']

# Create a Series with group names as index and values as median of 4-10 keV
median_strong = strong_counts.median()
median_other = other_counts.median()

# Create a Series with group names and median values
median_series = pd.Series({
    'strong': median_strong,
    'other': median_other
})

# Create a Series with group names and count of flares
count_series = pd.Series({
    'strong': len(strong_counts),
    'other': len(other_counts)
})

# Report the computed numbers
report("median_4_10_kev_by_group", median_series)
report("count_by_group", count_series)

# Create the plot
plt.figure(figsize=(10, 6))
bar_colors = ['skyblue', 'lightcoral']
bars = plt.bar(['strong', 'other'], [median_strong, median_other], color=bar_colors, edgecolor='black', linewidth=1)

# Add value labels on top of bars
for i, v in enumerate([median_strong, median_other]):
    plt.text(i, v + 100, f'{v}', ha='center', va='bottom', fontsize=12, fontweight='bold')

plt.title('Median 4-10 keV X-ray Count by Flare Strength Group')
plt.xlabel('Flare Strength Group')
plt.ylabel('Median 4-10 keV X-ray Count')
plt.ylim(0, max(median_strong, median_other) + 1000)

# Save the plot
plt.savefig("/outputs/median_4_10_kev_by_group.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the solar orbital distance of Solar Orbiter affects the accuracy or measured position of
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Select relevant columns: solo_position_AU_distance and hpc_x_solo
x_column = 'solo_position_AU_distance'
y_column = 'hpc_x_solo'

# Create scatter plot with logarithmic y-axis
plt.figure(figsize=(10, 6))
scatter = plt.scatter(df[x_column], df[y_column], s=1, alpha=0.6)

# Set logarithmic y-axis
plt.yscale('log')

# Add title and labels
plt.title('Solar Orbiter Distance vs. Flare Position (x-direction)')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('Flare Position (x-direction) in Arcseconds (log scale)')

# Compute rank correlation between the two columns
rank_corr = rank_correlation(df[x_column], df[y_column])

# Divide the data into 4 groups based on quartiles of solo_position_AU_distance
groups = pd.qcut(df[x_column], q=4, labels=False)

# Compute median of hpc_x_solo in each group
median_by_group = df[y_column].groupby(groups).median()

# Report the numbers
report("rank_correlation_solo_distance_x_position", rank_corr)
report("median_hpc_x_solo_by_quartile_solo_distance", median_by_group)

# Save the plot
plt.savefig("/outputs/solo_distance_vs_hpc_x_position.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute and plot the median 4-10 keV count for each GOES class, grouped by Solar Orbiter's distance 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Compute median 4-10 keV count (goes_estimated_mean_flux) grouped by solar orbiter distance (solo_position_AU_distance)
# Use goes_estimated_mean_flux instead of goes_estimated_mean_class as instructed

# Create a scatter plot with all rows, small points
plt.figure(figsize=(10, 6))
plt.scatter(df['solo_position_AU_distance'], df['goes_estimated_mean_flux'], s=1, alpha=0.6)

# Use logarithmic scale for goes_estimated_mean_flux (intensity) since it spans several orders of magnitude
plt.yscale('log')

# Labels and title
plt.title('Median 4-10 keV Count by Solar Orbiter Distance from Sun')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('GOES-Estimated Mean Flux (log scale)')

# Add median values of goes_estimated_mean_flux in 4 equally sized groups of solo_position_AU_distance
qcut_groups = pd.qcut(df['solo_position_AU_distance'], q=4, duplicates='drop')
median_flux_by_group = df.groupby(qcut_groups)['goes_estimated_mean_flux'].median()

# Report the median values in four groups
report("median_flux_by_distance_quartiles", median_flux_by_group)

# Compute rank correlation between solo_position_AU_distance and goes_estimated_mean_flux
rank_corr_value = rank_correlation(df['solo_position_AU_distance'], df['goes_estimated_mean_flux'])
report("rank_correlation", rank_corr_value)

# Save the plot
plt.savefig("/outputs/median_flux_by_distance.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the median flare positions (in arcseconds from disk center) in the hpc_x_solo and hpc_y_solo
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract only the relevant rows where flares are visible from Earth or not
visible_earth = df[df['visible_from_earth'] == True]
not_visible_earth = df[df['visible_from_earth'] == False]

# Filter only the numeric columns hpc_x_solo and hpc_y_solo
x_solo_visible = visible_earth['hpc_x_solo'].dropna()
y_solo_visible = visible_earth['hpc_y_solo'].dropna()
x_solo_not_visible = not_visible_earth['hpc_x_solo'].dropna()
y_solo_not_visible = not_visible_earth['hpc_y_solo'].dropna()

# Compute median positions for each group
median_x_visible = x_solo_visible.median()
median_x_not_visible = x_solo_not_visible.median()
median_y_visible = y_solo_visible.median()
median_y_not_visible = y_solo_not_visible.median()

# Create a Series with group names as index
positions_median = pd.Series({
    'visible_from_earth': [median_x_visible, median_y_visible],
    'not_visible_from_earth': [median_x_not_visible, median_y_not_visible]
})

# Report the computed values
report("median_flare_positions", positions_median)

# Create the plot: one bar per group for x and y positions
plt.figure(figsize=(10, 6))
x_labels = ['visible_from_earth', 'not_visible_from_earth']
x_positions = [0, 1]
y_values_x = [median_x_visible, median_x_not_visible]
y_values_y = [median_y_visible, median_y_not_visible]

# Plot hpc_x_solo
plt.bar(x_positions, y_values_x, label='hpc_x_solo', alpha=0.7)

# Plot hpc_y_solo with offset
plt.bar([pos + 0.2 for pos in x_positions], y_values_y, label='hpc_y_solo', alpha=0.7)

plt.xlabel('Flare Visibility Group')
plt.ylabel('Median Position (arcseconds from disk center)')
plt.title('Median Flare Positions by Visibility Group')
plt.xticks(x_positions, x_labels)
plt.legend()
plt.savefig("/outputs/median_flare_positions.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compute the median 4-10 keV X-ray count for each GOES class, stratified by Solar Orbiter's distance 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

# Extract the numeric column goes_estimated_mean_flux and the distance column solo_position_AU_distance
df_filtered = df[df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')]

# Compute median 4-10 keV X-ray count for each GOES class, stratified by solar distance
median_flux_by_class_distance = df_filtered.groupby([
    df_filtered['goes_estimated_mean_class'].str[0],  # M or X
    pd.qcut(df_filtered['solo_position_AU_distance'], q=4, labels=False)  # 4 groups of equal size
])['goes_estimated_mean_flux'].median().reset_index()

# Rename columns for clarity
median_flux_by_class_distance.columns = ['class', 'distance_group', 'median_flux']

# Create scatter plot with log scale on the y-axis (median flux)
plt.figure(figsize=(10, 6))
scatter = plt.scatter(df['solo_position_AU_distance'], df['goes_estimated_mean_flux'], 
                      s=1, alpha=0.6, c=df['goes_estimated_mean_class'].str[0], 
                      cmap='viridis', label='flares')

# Set logarithmic axis for flux (only for values > 0)
plt.yscale('log')

# Labels and title
plt.title('Median GOES Estimated Flux by GOES Class and Solar Orbiter Distance')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('Median GOES Estimated Flux (log scale)')

# Add rank correlation between distance and flux
rank_corr = rank_correlation(df['solo_position_AU_distance'], df['goes_estimated_mean_flux'])
plt.text(0.05, 0.95, f'Rank correlation: {rank_corr:.3f}', 
         transform=plt.gca().transAxes, fontsize=10, verticalalignment='top', 
         bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.5))

# Add median values by quartile of distance
for i, row in median_flux_by_class_distance.iterrows():
    plt.text(row['distance_group'] * 0.15 + 0.05, 
             row['median_flux'] * 1.1, 
             f'{row["class"]}: {row["median_flux"]:.2e}', 
             fontsize=8, color='red', ha='left', va='bottom')

# Save the plot
plt.savefig("/outputs/median_flux_by_distance_and_class.png")
plt.close()

# Report the median values in a clean format
report("median_flux_by_class_distance", median_flux_by_class_distance)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
