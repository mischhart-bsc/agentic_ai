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

# Define groups: strong flares (M or X) and others (B, C)
df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

# Group by distance and classification group
grouped = df.groupby(['solo_position_AU_distance', 'is_strong', 'goes_estimated_mean_class'])

# Count flares per (distance, group, class) combination
count_per_group_class = grouped.size().unstack(fill_value=0)

# Reindex to have proper structure: index is solo_position_AU_distance, columns are is_strong (strong/other) and class (B, C, M, X)
# First, we create a pivot with distance as index and (is_strong, class) as columns
class_groups = ['B', 'C', 'M', 'X']
# Build a DataFrame with distance as index and class groups as columns
distance_index = count_per_group_class.index.get_level_values('solo_position_AU_distance').unique()
distance_levels = sorted(distance_index)

# Create a DataFrame for each distance group, with one row per distance and columns for each class and group
# We will create a clean DataFrame: index = distance, columns = (is_strong, class)
# Then, we aggregate by distance and group by class
data_for_plot = {}
for dist in distance_levels:
    # Filter rows at this distance
    dist_data = df[df['solo_position_AU_distance'] == dist]
    # Group by is_strong and goes_estimated_mean_class
    dist_grouped = dist_data.groupby(['is_strong', 'goes_estimated_mean_class']).size().unstack(fill_value=0)
    # Ensure all classes are present
    dist_grouped.columns = [cls for cls in class_groups if cls in dist_grouped.columns]
    # Convert to proper structure: strong and other as separate groups
    dist_grouped = dist_grouped.reindex(columns=class_groups, fill_value=0)
    data_for_plot[dist] = dist_grouped

# Create a DataFrame with distance as index and columns for each class (B, C, M, X) and is_strong group
# We will create a long-form DataFrame for plotting
all_data = []
for dist in distance_levels:
    dist_df = data_for_plot[dist]
    for is_strong in ['strong', 'other']:
        for class_val in class_groups:
            count = dist_df.loc[dist_df.index.get_level_values('is_strong') == (is_strong == 'strong'), class_val].values[0]
            all_data.append({
                'distance': dist,
                'is_strong': is_strong,
                'class': class_val,
                'count': count
            })

# Create a DataFrame for plotting
plot_data = pd.DataFrame(all_data)

# Now, we aggregate the share of each class (as a percentage) per distance and group
# Share = count / total flares in that distance and group
plot_data['total_count'] = plot_data.groupby(['distance', 'is_strong'])['count'].transform('sum')
plot_data['share'] = plot_data['count'] / plot_data['total_count']

# Group by distance and is_strong to get one row per distance and group
share_per_distance_group = plot_data.groupby(['distance', 'is_strong']).apply(
    lambda x: x[['class', 'share']].set_index('class')['share'].to_dict()
).to_dict()

# Create a list of distance values (sorted)
distances = sorted(distance_index)

# Prepare data for plotting: one bar per (distance, group), showing share of each class
# We will create a grouped bar plot: one group per (distance, is_strong), and classes as sub-bars
# Each distance will have two groups: strong and other, each with 4 bars (B, C, M, X)

# We will plot share of each class (B, C, M, X) for each distance and group
x = [f"{dist} (str)" for dist in distances] + [f"{dist} (oth)" for dist in distances]
classes = ['B', 'C', 'M', 'X']
bar_width = 0.2

# Prepare the data for plotting: share of each class per distance group
shares_data = {}
for dist in distances:
    for is_strong in ['strong', 'other']:
        group_key = f"{dist} ({is_strong})"
        group_shares = {}
        for cls in classes:
            # Find the share in this group and distance
            total = plot_data[(plot_data['distance'] == dist) & (plot_data['is_strong'] == is_strong)]['total_count'].sum()
            count = plot_data[(plot_data['distance'] == dist) & (plot_data['is_strong'] == is_strong) & (plot_data['class'] == cls)]['count'].sum()
            if total > 0:
                group_shares[cls] = count / total
            else:
                group_shares[cls] = 0
        shares_data[group_key] = group_shares

# Now, create a bar plot for each distance group and class
plt.figure(figsize=(14, 8))
colors = ['skyblue', 'lightcoral', 'lightgreen', 'gold']
bar_positions = []
for i, dist in enumerate(distances):
    for is_strong in ['strong', 'other']:
        pos = i * 2 + (0 if is_strong == 'strong' else 1)
        bar_positions.append(pos)

# Create the bar positions for plotting
x_positions = [i * 2 + (0 if is_strong == 'strong' else 1) for i, dist in enumerate(distances) for is_strong in ['strong', 'other']]

# Plot bars for each class
for i, dist in enumerate(distances):
    for is_strong in ['strong', 'other']:
        pos = i * 2 + (0 if is_strong == 'strong' else 1)
        for j, cls in enumerate(classes):
            group_key = f"{dist} ({is_strong})"
            share = shares_data[group_key].get(cls, 0)
            plt.bar(pos + j * bar_width, share, width=bar_width, label=f'{cls}' if i == 0 else "", color=colors[j], edgecolor='black')

# Set labels and title
plt.title('Share of GOES Classes (B, C, M, X) by Distance and Flare Group (Strong vs. Others)')
plt.xlabel('Solar Orbiter Distance from Sun (AU)')
plt.ylabel('Share of Flares in GOES Class')
plt.xticks(x_positions, [f"{dist} ({is_strong})" for dist in distances for is_strong in ['strong', 'other']], rotation=45)
plt.legend(title='GOES Class', bbox_to_anchor=(1.05, 1), loc='upper left')
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Save the plot
plt.savefig("/outputs/share_of_goes_classes_by_distance.png")
plt.close()

# Report the computed values
report("share_of_goes_classes_by_distance", pd.DataFrame(shares_data).T)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
