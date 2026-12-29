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
results["flares_per_month"] = df.groupby(df["start_UTC"].dt.to_period("M"))["start_UTC"].count().to_dict()
results["n_months"] = len(results["flares_per_month"])
monthly_counts = list(results["flares_per_month"].values())
max_count = max(monthly_counts)
busiest_month_key = next(k for k, v in results["flares_per_month"].items() if v == max_count)
results["busiest_month"] = busiest_month_key
results["busiest_month_count"] = max_count
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Count all flares and the strong flares per calendar year, for every year in the data.
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
results["flares_per_year"] = df.groupby(df["start_UTC"].dt.year)["start_UTC"].count().to_dict()
total_flares = len(df)
strong_flares = df[df["goes_estimated_mean_class"].str.startswith("M") | df["goes_estimated_mean_class"].str.startswith("X")].shape[0]
results["n_strong"] = strong_flares

yearly_strong_counts = df.groupby(df["start_UTC"].dt.year)["goes_estimated_mean_class"].apply(
    lambda x: (x.str.startswith("M") | x.str.startswith("X")).sum()
).to_dict()
results["pct_strong_per_year"] = {
    year: (strong_counts / year_flares) * 100 
    for year, year_flares in results["flares_per_year"].items()
    if year_flares > 0
    for strong_counts in [yearly_strong_counts.get(year, 0)]
}
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Decide from results["pct_strong_per_year"] whether the share of strong flares rises from each year t
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
strong_share_increasing = True
shares = list(results["pct_strong_per_year"].values())
for i in range(1, len(shares)):
    if shares[i] <= shares[i-1]:
        strong_share_increasing = False
        break
results["strong_share_increasing"] = strong_share_increasing
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Draw a line plot of the Series `monthly` (index: month as text, values: number of flares) with a tic
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
monthly = pd.Series(results['flares_per_month'])
monthly.index = pd.to_datetime(monthly.index)
plt.figure(figsize=(12, 6))
plt.plot(monthly.index, monthly.values, marker='o', linewidth=2, markersize=4)
plt.title("Monthly Number of Solar Flares (February 2021 – February 2026)")
plt.xlabel("Month")
plt.ylabel("Number of Flares")
plt.xticks(rotation=45, ha='right')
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
plt.figure(figsize=(10, 6))
plt.bar(share.index, share.values, color='skyblue', edgecolor='navy', linewidth=1.2)
plt.title("Share of Strong Flares by Year")
plt.xlabel("Year")
plt.ylabel("Percentage of Strong Flares")
plt.ylim(0, 10)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/share_of_strong_flares_by_year.png")
plt.close()
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Examine the relationship between the 4-10 keV and 10-15 keV X-ray counts to understand how energy ba
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
log_4_10_kev = np.log10(df["4-10 keV"])
log_10_15_kev = np.log10(df["10-15 keV"])

log_data = pd.DataFrame({
    "log_4_10_kev": log_4_10_kev,
    "log_10_15_kev": log_10_15_kev
})

plt.figure(figsize=(10, 6))
plt.hist(log_data["log_4_10_kev"], bins=50, alpha=0.7, label="log(4-10 keV)", color="skyblue", edgecolor='black')
plt.hist(log_data["log_10_15_kev"], bins=50, alpha=0.7, label="log(10-15 keV)", color="lightcoral", edgecolor='black')
plt.title("Distribution of Logarithm of 4-10 keV and 10-15 keV X-Ray Counts")
plt.xlabel("Logarithm (base 10) of X-Ray Counts")
plt.ylabel("Frequency")
plt.legend()
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/log_energy_bands_distribution.png")
plt.close()

report("log_4_10_kev_distribution", log_data["log_4_10_kev"].describe())
report("log_10_15_kev_distribution", log_data["log_10_15_kev"].describe())
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Determine whether the distance of the Solar Orbiter from the Sun influences the strength or frequenc
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
flux = df["goes_estimated_mean_flux"]
distance = df["solo_position_AU_distance"]

# Create four quartiles of distance
distance_groups = pd.qcut(distance, q=4, labels=False, duplicates='drop')

# Median of flux in each distance group
median_flux_by_group = distance_groups.to_frame(name='distance_group').join(
    df.groupby(distance_groups)['goes_estimated_mean_flux'].median().rename('median_flux')
).reset_index()

# Compute rank correlation between flux and distance
rank_corr = rank_correlation(flux, distance)

plt.figure(figsize=(10, 6))
plt.scatter(distance, flux, s=1, alpha=0.5, c='blue', label='Flares')
plt.xscale('log')
plt.yscale('log')
plt.title("GOES Estimated Flux vs. Solar Orbiter Distance from Sun")
plt.xlabel("Solar Orbiter Distance (AU) - Log Scale")
plt.ylabel("GOES Estimated Flux (W/m²) - Log Scale")
plt.grid(True, which="both", ls="--", alpha=0.3)
plt.tight_layout()
plt.savefig("/outputs/flux_vs_distance.png")
plt.close()

report("rank_correlation_flux_distance", rank_corr)
report("median_flux_by_distance_group", median_flux_by_group)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Determine whether flares occurring on the Earth-facing side of the Sun are systematically stronger (
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter data to remove missing values
df_filtered = df.dropna(subset=["goes_estimated_mean_flux", "visible_from_earth"])

# Separate flares by visibility
earth_facing_flux = df_filtered[df_filtered["visible_from_earth"] == True]["goes_estimated_mean_flux"]
far_side_flux = df_filtered[df_filtered["visible_from_earth"] == False]["goes_estimated_mean_flux"]

# Log scale for flux
log_flux = np.log10(df_filtered["goes_estimated_mean_flux"])

# Compute median flux for Earth-facing and far-side flares
median_earth_facing = earth_facing_flux.median()
median_far_side = far_side_flux.median()

# Compare distributions using median values
report("median_flux_earth_facing", median_earth_facing)
report("median_flux_far_side", median_far_side)

# Create scatter plot with log scale
plt.figure(figsize=(10, 6))
plt.scatter(df_filtered["goes_estimated_mean_flux"], df_filtered["visible_from_earth"].map({True: 1, False: 0}), s=1, alpha=0.5, c='blue', label='Flares')
plt.xscale('log')
plt.yscale('log')
plt.title("GOES Estimated Flux vs. Visibility from Earth")
plt.xlabel("GOES Estimated Flux (W/m²) - Log Scale")
plt.ylabel("Visibility from Earth (0 = Far side, 1 = Earth-facing)")
plt.grid(True, which="both", ls="--", alpha=0.3)
plt.tight_layout()
plt.savefig("/outputs/flux_vs_visibility.png")
plt.close()

# Compute rank correlation between log flux and visibility (binary)
rank_corr = rank_correlation(log_flux, df_filtered["visible_from_earth"].map({True: 1, False: 0}))
report("rank_correlation_flux_visibility", rank_corr)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


# ---- Compare the distribution of GOES-estimated flux for flares visible from Earth versus those on the fa
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Filter data to remove missing values
df_filtered = df.dropna(subset=["goes_estimated_mean_flux", "visible_from_earth"])

# Separate flares by visibility
earth_facing_flux = df_filtered[df_filtered["visible_from_earth"] == True]["goes_estimated_mean_flux"]
far_side_flux = df_filtered[df_filtered["visible_from_earth"] == False]["goes_estimated_mean_flux"]

# Compute median flux for each group
median_earth_facing = earth_facing_flux.median()
median_far_side = far_side_flux.median()

# Count number of flares in each visibility group
count_earth_facing = len(earth_facing_flux)
count_far_side = len(far_side_flux)

# Create a Series with group names and metrics
flux_distribution = pd.Series({
    "Earth-facing": {"count": count_earth_facing, "median_flux": median_earth_facing},
    "Far-side": {"count": count_far_side, "median_flux": median_far_side}
})

# Plot bar chart of distribution using the numeric values
plt.figure(figsize=(10, 6))
bar_data = pd.DataFrame({
    "count": [count_earth_facing, count_far_side],
    "median_flux": [median_earth_facing, median_far_side]
}, index=["Earth-facing", "Far-side"])
bar_data.plot(kind='bar', ax=plt.gca(), color=['skyblue', 'lightcoral'], edgecolor='black', linewidth=1.2)
plt.title("Distribution of GOES-Estimated Flux by Visibility Side")
plt.xlabel("Visibility Side")
plt.ylabel("Median GOES-Estimated Flux (W/m²)")
plt.ylim(0, 1.5e-6)
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.tight_layout()
plt.savefig("/outputs/flux_distribution_by_visibility.png")
plt.close()

report("flux_distribution_by_visibility", flux_distribution)
results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))
results = dict(results)


print("@@RESULTS@@" + json.dumps(results))
