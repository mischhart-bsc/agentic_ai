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


def _plain_result(o):
    return o.to_dict() if isinstance(o, (pd.Series, pd.DataFrame)) else o.tolist() if hasattr(o, "tolist") else str(o)


DATA = load_data("/data/stix_flarelist.csv", typed=True)
results = {}


# ---- Extract the list of unique months from the start_UTC column to determine the total number of months 
print('@@CELL@@')
df = DATA.copy()
plt.close('all')
# Extract unique months from start_UTC column
df['start_UTC'] = pd.to_datetime(df['start_UTC'])
df['start_month'] = df['start_UTC'].dt.to_period('M')
unique_months = df['start_month'].unique()

# Count total number of months
n_months = len(unique_months)

# Store in results
results["n_months"] = n_months

# Print the number of months
print(f"Total number of months from February 2021 to February 2026: {n_months}")
results = json.loads(json.dumps(results, default=_plain_result))


print("@@RESULTS@@" + json.dumps(results))
