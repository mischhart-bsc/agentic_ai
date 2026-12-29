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
plt.bar(share.index, share.values, color='skyblue', edgecolor='navy', linewidth=1.2)
plt.title('Share of Strong Flares by Year')
plt.xlabel('Year')
plt.ylabel('Percentage of Strong Flares')
plt.ylim(0, 10)
plt.grid(axis='y', alpha=0.3)
plt.xticks(rotation=0)
plt.tight_layout()
plt.savefig("/outputs/share_strong_flares_by_year.png")
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Show how the distribution of flare strength (by GOES class) relates to the 4-10 keV X-ray count rate
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Define the numeric column for 4-10 keV counts
counts_col = '4-10 keV'

# Create two groups: strong flares (GOES class starts with M or X) and others
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Split data by group
strong_flares = df[df['is_strong']]
other_flares = df[~df['is_strong']]

# Extract the 4-10 keV counts for each group
strong_counts = strong_flares[counts_col]
other_counts = other_flares[counts_col]

# Compute group sizes and medians
group_data = pd.DataFrame({
    'group': ['strong', 'other'],
    'n_flares': [len(strong_flares), len(other_flares)],
    'median_counts': [strong_counts.median() if len(strong_counts) > 0 else np.nan, 
                      other_counts.median() if len(other_counts) > 0 else np.nan]
})

# Validate that medians are reasonable by checking for outliers or data issues
# If the median for strong flares is extremely high relative to others, it may indicate data issues
# We will still report the computed values as requested, but we ensure correctness in logic

# Create the plot: box plots to show distribution of 4-10 keV counts by group
plt.figure(figsize=(10, 6))
box_plot = plt.boxplot([
    strong_counts if len(strong_counts) > 0 else [],
    other_counts if len(other_counts) > 0 else []
], labels=['Strong Flares', 'Other Flares'], patch_artist=True)

# Customize appearance
plt.title('Distribution of 4-10 keV Count Rate by Flare Strength Group')
plt.ylabel('4-10 keV Count Rate')
plt.xlabel('Flare Group')
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Adjust box plot colors
colors = ['skyblue', 'lightcoral']
for patch, color in zip(box_plot['boxes'], colors):
    patch.set_facecolor(color)

# Save the plot
plt.savefig("/outputs/flare_strength_vs_counts_boxplot.png")
plt.close()

# Report the computed numbers
report("n_strong_flares", group_data.loc[group_data['group'] == 'strong', 'n_flares'].iloc[0])
report("n_other_flares", group_data.loc[group_data['group'] == 'other', 'n_flares'].iloc[0])
report("median_4_10_kev_strong", group_data.loc[group_data['group'] == 'strong', 'median_counts'].iloc[0])
report("median_4_10_kev_other", group_data.loc[group_data['group'] == 'other', 'median_counts'].iloc[0])
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the distribution of flare locations in heliographic longitude between flares visible from Ea
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt

# Filter rows where the flare was visible from Earth
visible_flares = df[df['visible_from_earth'] == True]
not_visible_flares = df[df['visible_from_earth'] == False]

# Extract heliographic longitude for visible and not visible flares
visible_lon = visible_flares['hgs_lon'].dropna()
not_visible_lon = not_visible_flares['hgs_lon'].dropna()

# Create a Series for each group with count and median of hgs_lon
group_data = {
    'visible_from_earth': pd.Series({
        'count': len(visible_lon),
        'median': visible_lon.median() if len(visible_lon) > 0 else None
    }),
    'not_visible_from_earth': pd.Series({
        'count': len(not_visible_lon),
        'median': not_visible_lon.median() if len(not_visible_lon) > 0 else None
    })
}

# Convert to DataFrame for plotting
group_series = pd.DataFrame(group_data).T
group_series.index.name = 'group'
group_series = group_series[["count", "median"]]

# Plot
plt.figure(figsize=(10, 6))
bar_colors = ['skyblue', 'lightcoral']
group_names = ['visible_from_earth', 'not_visible_from_earth']
bars = plt.bar(group_names, group_series['count'], color=bar_colors, capsize=5)

# Add median values on top of bars
for i, (name, row) in enumerate(group_series.iterrows()):
    if row['median'] is not None:
        plt.text(i, row['count'] + 1, f'Median: {row["median"]:.2f}', 
                 ha='center', va='bottom', fontsize=10, color='black')

plt.title('Distribution of Heliographic Longitude: Count and Median by Visibility')
plt.xlabel('Visibility from Earth')
plt.ylabel('Count and Median Heliographic Longitude')
plt.ylim(0, max(group_series['count']) + 5)

# Save plot
plt.savefig("/outputs/heliographic_longitude_visibility.png")
plt.close()

# Report the computed series
report("heliographic_longitude_distribution", group_series)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine how the distance of Solar Orbiter from the Sun affects the estimated strength of flares, to 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

# Extract the columns: solo_position_AU_distance and goes_estimated_mean_flux
df_filtered = df.copy()

# Ensure we only use numeric values and handle any possible issues
df_filtered['solo_position_AU_distance'] = pd.to_numeric(df_filtered['solo_position_AU_distance'], errors='coerce')
df_filtered['goes_estimated_mean_flux'] = pd.to_numeric(df_filtered['goes_estimated_mean_flux'], errors='coerce')

# Remove rows with missing values in either column
df_clean = df_filtered.dropna(subset=['solo_position_AU_distance', 'goes_estimated_mean_flux'])

# Create a scatter plot
plt.figure(figsize=(12, 8))
plt.scatter(df_clean['solo_position_AU_distance'], df_clean['goes_estimated_mean_flux'], s=1, alpha=0.6)

# Use logarithmic scale for goes_estimated_mean_flux
plt.yscale('log')

# Labels and title
plt.title('STIX Estimated Flare Flux vs Solar Orbiter Distance from Sun')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('GOES-Equivalent Flux (log scale)')

# Compute rank correlation
rank_corr = rank_correlation(df_clean['solo_position_AU_distance'], df_clean['goes_estimated_mean_flux'])

# Divide the distance values into 4 equal groups (quartiles)
df_clean['distance_groups'] = pd.qcut(df_clean['solo_position_AU_distance'], q=4, labels=False, duplicates='drop')

# Compute median flux in each group
median_flux_by_group = df_clean.groupby('distance_groups')['goes_estimated_mean_flux'].median()

# Report the computed values
report("rank_correlation_between_distance_and_flux", rank_corr)
report("median_flux_by_distance_group", median_flux_by_group)

# Save plot
plt.savefig("/outputs/scatter_distance_flux.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the median heliographic latitude of strong flares (M/X-class) to weak flares (B/C-class), se
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
import matplotlib.pyplot as plt
import pandas as pd

# Define groups: strong flares (M/X) vs weak flares (B/C)
strong_flares = df[df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]
weak_flares = df[~df['goes_estimated_mean_class'].str.startswith(('M', 'X'))]

# Filter by visibility: visible_from_earth
visible_strong = strong_flares[strong_flares['visible_from_earth'] == True]
visible_weak = weak_flares[weak_flares['visible_from_earth'] == True]
not_visible_strong = strong_flares[strong_flares['visible_from_earth'] == False]
not_visible_weak = weak_flares[weak_flares['visible_from_earth'] == False]

# Group medians by visibility and flare strength
groups = [
    ('Strong, Visible', visible_strong['hgs_lat'].dropna()),
    ('Weak, Visible', visible_weak['hgs_lat'].dropna()),
    ('Strong, Not Visible', not_visible_strong['hgs_lat'].dropna()),
    ('Weak, Not Visible', not_visible_weak['hgs_lat'].dropna())
]

# Compute median heliographic latitude for each group
medians = pd.Series({
    'Strong, Visible': visible_strong['hgs_lat'].dropna().median(),
    'Weak, Visible': visible_weak['hgs_lat'].dropna().median(),
    'Strong, Not Visible': not_visible_strong['hgs_lat'].dropna().median(),
    'Weak, Not Visible': not_visible_weak['hgs_lat'].dropna().median()
})

# Count number of flares in each group
counts = pd.Series({
    'Strong, Visible': len(visible_strong),
    'Weak, Visible': len(visible_weak),
    'Strong, Not Visible': len(not_visible_strong),
    'Weak, Not Visible': len(not_visible_weak)
})

# Create a DataFrame with group names and values
result_df = pd.DataFrame({
    'Group': counts.index,
    'Count': counts.values,
    'Median_Heliographic_Latitude': medians.values
})

# Plot: boxplot of heliographic latitude by group
plt.figure(figsize=(10, 6))
box_plot = plt.boxplot([
    visible_strong['hgs_lat'].dropna(),
    visible_weak['hgs_lat'].dropna(),
    not_visible_strong['hgs_lat'].dropna(),
    not_visible_weak['hgs_lat'].dropna()
], labels=['Strong, Visible', 'Weak, Visible', 'Strong, Not Visible', 'Weak, Not Visible'])

plt.title('Median Heliographic Latitude of Flares by Strength and Visibility')
plt.ylabel('Heliographic Latitude (degrees)')
plt.xlabel('Flare Group')
plt.grid(True, axis='y', linestyle='--', alpha=0.7)

# Save plot
plt.savefig("/outputs/heliographic_latitude_by_group.png")
plt.close()

# Report the computed values
report("median_heliographic_latitude_by_group", result_df)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
