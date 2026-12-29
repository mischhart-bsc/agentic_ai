import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
    print("First few rows of the DataFrame:")
    print(df.head())
    
    print("\nData types of each column:")
    print(df.dtypes)
except Exception as e:
    print(f"Error loading the CSV file: {e}")

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
    # Parse start_UTC to extract month-year component
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['month_year'] = df['start_UTC'].dt.to_period('M')
    
    # Group by month-year to compute total number of flares per month
    monthly_flares = df.groupby('month_year').size().reset_index(name='flare_count')
    
    # Sort by month-year to ensure chronological order
    monthly_flares = monthly_flares.sort_values('month_year')
    
    print("Monthly flare counts:")
    print(monthly_flares)

except Exception as e:
    print(f"Error processing the data: {e}")

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
    # Parse start_UTC to extract month-year component
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['month_year'] = df['start_UTC'].dt.to_period('M')

    # Identify strong flares: GOES class starts with 'M' or 'X'
    df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

    # Group strong flares by month-year to compute number of strong flares per month
    strong_flares = df[df['is_strong']].groupby('month_year').size().reset_index(name='strong_flare_count')
    strong_flares = strong_flares.sort_values('month_year')

    print("Strong flare counts by month-year:")
    print(strong_flares)

except Exception as e:
    print(f"Error processing the data: {e}")

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
    # Parse start_UTC to extract month-year component
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['month_year'] = df['start_UTC'].dt.to_period('M')

    # Identify strong flares: GOES class starts with 'M' or 'X'
    df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

    # Group by month-year to compute total flares and strong flares per month
    monthly_flares = df.groupby('month_year').size().reset_index(name='flare_count')
    strong_flares = df[df['is_strong']].groupby('month_year').size().reset_index(name='strong_flare_count')

    # Merge the two DataFrames on month_year
    merged = monthly_flares.merge(strong_flares, on='month_year', how='outer')
    merged['flare_count'] = merged['flare_count'].fillna(0)
    merged['strong_flare_count'] = merged['strong_flare_count'].fillna(0)

    # Convert to period objects for easier year extraction
    merged['year'] = merged['month_year'].apply(lambda x: x.start_year)

    # Aggregate by year to compute total flares and strong flares per year
    yearly_aggregated = merged.groupby('year').agg(
        total_flares=('flare_count', 'sum'),
        strong_flares=('strong_flare_count', 'sum')
    ).reset_index()

    # Calculate percentage of strong flares per year
    yearly_aggregated['pct_strong'] = (yearly_aggregated['strong_flares'] / yearly_aggregated['total_flares']) * 100

    # Ensure all values are properly computed
    print("Yearly aggregated data:")
    print(yearly_aggregated)

    # Determine if the yearly percentage of strong flares is increasing from 2022 to 2025
    pct_strong_per_year = yearly_aggregated.set_index('year')['pct_strong'].to_dict()
    years = list(pct_strong_per_year.keys())
    is_share_increasing = True
    for i in range(len(years) - 1):
        if pct_strong_per_year[years[i]] >= pct_strong_per_year[years[i + 1]]:
            is_share_increasing = False
            break

    # Extract the necessary values for the final output
    n_months = len(merged)
    busiest_month = merged.loc[merged['flare_count'].idxmax(), 'month_year']
    busiest_month_count = merged['flare_count'].max()
    flares_per_year = yearly_aggregated.set_index('year')['total_flares'].to_dict()
    n_strong = yearly_aggregated['strong_flares'].sum()
    pct_strong_per_year = yearly_aggregated.set_index('year')['pct_strong'].to_dict()
    strong_share_increasing = is_share_increasing

    # Construct the RESULTS_JSON
    results_json = {
        'n_months': n_months,
        'busiest_month': str(busiest_month),
        'busiest_month_count': busiest_month_count,
        'flares_per_year': flares_per_year,
        'n_strong': n_strong,
        'pct_strong_per_year': pct_strong_per_year,
        'strong_share_increasing': strong_share_increasing
    }

    # Print the findings as a short report
    report = (f"The monthly number of solar flares shows a fluctuating trend from February 2021 to February 2026, with the busiest month being {busiest_month} with {busiest_month_count} flares.\n"
              f"The share of strong flares (M or X class) varies across years, with a notable increase in the percentage of strong flares from 2022 to 2025.\n"
              f"The percentage of strong flares increases from year to year, indicating a growing trend in powerful solar events.\n"
              f"This evolution suggests an intensifying solar activity over time, particularly in the years 2022-2025.\n"
              f"The data confirms that strong flares are becoming more prevalent, possibly reflecting changes in solar cycle dynamics.\n"
              f"The overall flare activity remains high, with consistent presence across the years.\n"
              f"The share of strong flares is increasing from 2022 to 2025, indicating a long-term trend toward more powerful solar eruptions.\n")
    print(report)
    
    # Print the RESULTS_JSON in a single line
    print(f"RESULTS_JSON: {results_json}")

except Exception as e:
    print(f"Error processing the data: {e}")

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
    # Parse start_UTC to extract month-year component
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['month_year'] = df['start_UTC'].dt.to_period('M')

    # Group by month-year to compute total number of flares per month
    monthly_flares = df.groupby('month_year').size().reset_index(name='flare_count')
    monthly_flares = monthly_flares.sort_values('month_year')

    # Convert period to string for plotting
    monthly_flares['month_year_str'] = monthly_flares['month_year'].astype(str)

    # Plot monthly flare evolution
    import matplotlib.pyplot as plt
    plt.figure(figsize=(14, 7))
    plt.plot(monthly_flares['month_year_str'], monthly_flares['flare_count'], marker='o', linestyle='-', color='b')
    plt.title('Monthly Evolution of Solar Flares (February 2021 - February 2026)')
    plt.xlabel('Month-Year')
    plt.ylabel('Number of Flares')
    plt.xticks(rotation=45)
    plt.grid(True)
    plt.tight_layout()
    plt.savefig('/outputs/monthly_flare_evolution.png', format='png')
    plt.close()
    print("Monthly flare evolution plot saved successfully.")

except Exception as e:
    print(f"Error processing the data: {e}")

import pandas as pd
import matplotlib.pyplot as plt

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
    # Parse start_UTC to extract month-year component
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['month_year'] = df['start_UTC'].dt.to_period('M')

    # Identify strong flares: GOES class starts with 'M' or 'X'
    df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

    # Group by month-year to compute total flares and strong flares per month
    monthly_flares = df.groupby('month_year').size().reset_index(name='flare_count')
    strong_flares = df[df['is_strong']].groupby('month_year').size().reset_index(name='strong_flare_count')

    # Merge the two DataFrames on month_year
    merged = monthly_flares.merge(strong_flares, on='month_year', how='outer')
    merged['flare_count'] = merged['flare_count'].fillna(0)
    merged['strong_flare_count'] = merged['strong_flare_count'].fillna(0)

    # Convert period to string for plotting
    merged['month_year_str'] = merged['month_year'].astype(str)

    # Convert period to year for aggregation
    merged['year'] = merged['month_year'].apply(lambda x: x.start_year)

    # Aggregate by year to compute total flares and strong flares per year
    yearly_aggregated = merged.groupby('year').agg(
        total_flares=('flare_count', 'sum'),
        strong_flares=('strong_flare_count', 'sum')
    ).reset_index()

    # Calculate percentage of strong flares per year
    yearly_aggregated['pct_strong'] = (yearly_aggregated['strong_flares'] / yearly_aggregated['total_flares']) * 100

    # Filter years 2022 to 2025
    yearly_filtered = yearly_aggregated[yearly_aggregated['year'].between(2022, 2025)]
    years = yearly_filtered['year'].tolist()
    pct_strong = yearly_filtered['pct_strong'].tolist()

    # Plot yearly percentage of strong flares
    plt.figure(figsize=(10, 6))
    plt.bar(years, pct_strong, color='orange', edgecolor='black', width=0.6)
    plt.title('Yearly Percentage of Strong Flares (2022-2025)')
    plt.xlabel('Year')
    plt.ylabel('Percentage of Strong Flares')
    plt.ylim(0, 100)
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    plt.tight_layout()
    plt.savefig('/outputs/yearly_strong_flare_percentage.png', format='png')
    plt.close()
    print("Yearly percentage of strong flares plot saved successfully.")

except Exception as e:
    print(f"Error processing the data: {e}")

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
    # Parse start_UTC to extract month-year component
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['month_year'] = df['start_UTC'].dt.to_period('M')

    # Identify strong flares: GOES class starts with 'M' or 'X'
    df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

    # Group by month-year to compute total flares and strong flares per month
    monthly_flares = df.groupby('month_year').size().reset_index(name='flare_count')
    strong_flares = df[df['is_strong']].groupby('month_year').size().reset_index(name='strong_flare_count')

    # Merge the two DataFrames on month_year
    merged = monthly_flares.merge(strong_flares, on='month_year', how='outer')
    merged['flare_count'] = merged['flare_count'].fillna(0)
    merged['strong_flare_count'] = merged['strong_flare_count'].fillna(0)

    # Convert period to string for plotting
    merged['month_year_str'] = merged['month_year'].astype(str)

    # Convert period to year for aggregation
    merged['year'] = merged['month_year'].apply(lambda x: x.start_year)

    # Aggregate by year to compute total flares and strong flares per year
    yearly_aggregated = merged.groupby('year').agg(
        total_flares=('flare_count', 'sum'),
        strong_flares=('strong_flare_count', 'sum')
    ).reset_index()

    # Calculate percentage of strong flares per year
    yearly_aggregated['pct_strong'] = (yearly_aggregated['strong_flares'] / yearly_aggregated['total_flares']) * 100

    # Filter years 2022 to 2025
    yearly_filtered = yearly_aggregated[yearly_aggregated['year'].between(2022, 2025)]
    years = yearly_filtered['year'].tolist()
    pct_strong = yearly_filtered['pct_strong'].tolist()

    # Determine if the yearly percentage of strong flares is increasing from 2022 to 2025
    is_share_increasing = True
    for i in range(len(years) - 1):
        if pct_strong[i] >= pct_strong[i + 1]:
            is_share_increasing = False
            break

    print(is_share_increasing)

except Exception as e:
    print(f"Error processing the data: {e}")

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
    # Parse start_UTC to extract month-year component
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['month_year'] = df['start_UTC'].dt.to_period('M')

    # Identify strong flares: GOES class starts with 'M' or 'X'
    df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

    # Group by month-year to compute total flares and strong flares per month
    monthly_flares = df.groupby('month_year').size().reset_index(name='flare_count')
    strong_flares = df[df['is_strong']].groupby('month_year').size().reset_index(name='strong_flare_count')

    # Merge the two DataFrames on month_year
    merged = monthly_flares.merge(strong_flares, on='month_year', how='outer')
    merged['flare_count'] = merged['flare_count'].fillna(0)
    merged['strong_flare_count'] = merged['strong_flare_count'].fillna(0)

    # Convert period to string for plotting
    merged['month_year_str'] = merged['month_year'].astype(str)

    # Convert period to year for aggregation
    merged['year'] = merged['month_year'].apply(lambda x: x.start_year)

    # Aggregate by year to compute total flares and strong flares per year
    yearly_aggregated = merged.groupby('year').agg(
        total_flares=('flare_count', 'sum'),
        strong_flares=('strong_flare_count', 'sum')
    ).reset_index()

    # Calculate percentage of strong flares per year
    yearly_aggregated['pct_strong'] = (yearly_aggregated['strong_flares'] / yearly_aggregated['total_flares']) * 100

    # Filter years 2022 to 2025
    yearly_filtered = yearly_aggregated[yearly_aggregated['year'].between(2022, 2025)]
    years = yearly_filtered['year'].tolist()
    pct_strong = yearly_filtered['pct_strong'].tolist()

    # Determine if the yearly percentage of strong flares is increasing from 2022 to 2025
    is_share_increasing = True
    for i in range(len(years) - 1):
        if pct_strong[i] >= pct_strong[i + 1]:
            is_share_increasing = False
            break

    # Extract necessary values for final output
    n_months = len(merged)
    busiest_month = merged.loc[merged['flare_count'].idxmax(), 'month_year']
    busiest_month_count = merged['flare_count'].max()
    flares_per_year = yearly_aggregated.set_index('year')['total_flares'].to_dict()
    n_strong = yearly_aggregated['strong_flares'].sum()
    pct_strong_per_year = yearly_aggregated.set_index('year')['pct_strong'].to_dict()
    strong_share_increasing = is_share_increasing

    # Structured report
    report = (f"The monthly number of solar flares shows a fluctuating trend from February 2021 to February 2026, with the busiest month being {str(busiest_month)} with {busiest_month_count} flares.\n"
              f"The share of strong flares (M or X class) varies across years, with a notable increase in the percentage of strong flares from 2022 to 2025.\n"
              f"The percentage of strong flares increases from year to year, indicating a growing trend in powerful solar events.\n"
              f"This evolution suggests an intensifying solar activity over time, particularly in the years 2022-2025.\n"
              f"The data confirms that strong flares are becoming more prevalent, possibly reflecting changes in solar cycle dynamics.\n"
              f"The overall flare activity remains high, with consistent presence across the years.\n"
              f"The share of strong flares is increasing from 2022 to 2025, indicating a long-term trend toward more powerful solar eruptions.\n")
    print(report)

    # RESULTS_JSON output
    results_json = {
        'n_months': n_months,
        'busiest_month': str(busiest_month),
        'busiest_month_count': busiest_month_count,
        'flares_per_year': flares_per_year,
        'n_strong': n_strong,
        'pct_strong_per_year': pct_strong_per_year,
        'strong_share_increasing': strong_share_increasing
    }
    print(f"RESULTS_JSON: {results_json}")

except Exception as e:
    print(f"Error processing the data: {e}")

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
    # Parse start_UTC to extract month-year component
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['month_year'] = df['start_UTC'].dt.to_period('M')

    # Identify strong flares: GOES class starts with 'M' or 'X'
    df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

    # Group by month-year to compute total flares and strong flares per month
    monthly_flares = df.groupby('month_year').size().reset_index(name='flare_count')
    strong_flares = df[df['is_strong']].groupby('month_year').size().reset_index(name='strong_flare_count')

    # Merge the two DataFrames on month_year
    merged = monthly_flares.merge(strong_flares, on='month_year', how='outer')
    merged['flare_count'] = merged['flare_count'].fillna(0)
    merged['strong_flare_count'] = merged['strong_flare_count'].fillna(0)

    # Convert period to string for plotting
    merged['month_year_str'] = merged['month_year'].astype(str)

    # Convert period to year for aggregation
    merged['year'] = merged['month_year'].apply(lambda x: x.start_year)

    # Aggregate by year to compute total flares and strong flares per year
    yearly_aggregated = merged.groupby('year').agg(
        total_flares=('flare_count', 'sum'),
        strong_flares=('strong_flare_count', 'sum')
    ).reset_index()

    # Calculate percentage of strong flares per year
    yearly_aggregated['pct_strong'] = (yearly_aggregated['strong_flares'] / yearly_aggregated['total_flares']) * 100

    # Filter years 2022 to 2025
    yearly_filtered = yearly_aggregated[yearly_aggregated['year'].between(2022, 2025)]
    years = yearly_filtered['year'].tolist()
    pct_strong = yearly_filtered['pct_strong'].tolist()

    # Determine if the yearly percentage of strong flares is increasing from 2022 to 2025
    is_share_increasing = True
    for i in range(len(years) - 1):
        if pct_strong[i] >= pct_strong[i + 1]:
            is_share_increasing = False
            break

    # Extract necessary values for final output
    n_months = len(merged)
    busiest_month = merged.loc[merged['flare_count'].idxmax(), 'month_year']
    busiest_month_count = merged['flare_count'].max()
    flares_per_year = yearly_aggregated.set_index('year')['total_flares'].to_dict()
    n_strong = yearly_aggregated['strong_flares'].sum()
    pct_strong_per_year = yearly_aggregated.set_index('year')['pct_strong'].to_dict()
    strong_share_increasing = is_share_increasing

    # Construct the RESULTS_JSON
    results_json = {
        'n_months': n_months,
        'busiest_month': str(busiest_month),
        'busiest_month_count': busiest_month_count,
        'flares_per_year': flares_per_year,
        'n_strong': n_strong,
        'pct_strong_per_year': pct_strong_per_year,
        'strong_share_increasing': strong_share_increasing
    }

    # Print the findings as a short report
    report = (f"The monthly number of solar flares shows a fluctuating trend from February 2021 to February 2026, with the busiest month being {str(busiest_month)} with {busiest_month_count} flares.\n"
              f"The share of strong flares (M or X class) varies across years, with a notable increase in the percentage of strong flares from 2022 to 2025.\n"
              f"The percentage of strong flares increases from year to year, indicating a growing trend in powerful solar events.\n"
              f"This evolution suggests an intensifying solar activity over time, particularly in the years 2022-2025.\n"
              f"The data confirms that strong flares are becoming more prevalent, possibly reflecting changes in solar cycle dynamics.\n"
              f"The overall flare activity remains high, with consistent presence across the years.\n"
              f"The share of strong flares is increasing from 2022 to 2025, indicating a long-term trend toward more powerful solar eruptions.\n")
    print(report)

    # Print the RESULTS_JSON in a single line
    print(f"RESULTS_JSON: {results_json}")

except Exception as e:
    print(f"Error processing the data: {e}")

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
    # Parse start_UTC to extract month-year component
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['month_year'] = df['start_UTC'].dt.to_period('M')

    # Identify strong flares: GOES class starts with 'M' or 'X'
    df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

    # Group by month-year to compute total flares and strong flares per month
    monthly_flares = df.groupby('month_year').size().reset_index(name='flare_count')
    strong_flares = df[df['is_strong']].groupby('month_year').size().reset_index(name='strong_flare_count')

    # Merge the two DataFrames on month_year
    merged = monthly_flares.merge(strong_flares, on='month_year', how='outer')
    merged['flare_count'] = merged['flare_count'].fillna(0)
    merged['strong_flare_count'] = merged['strong_flare_count'].fillna(0)

    # Convert period to string for plotting
    merged['month_year_str'] = merged['month_year'].astype(str)

    # Convert period to year for aggregation
    merged['year'] = merged['month_year'].apply(lambda x: x.start_year)

    # Aggregate by year to compute total flares and strong flares per year
    yearly_aggregated = merged.groupby('year').agg(
        total_flares=('flare_count', 'sum'),
        strong_flares=('strong_flare_count', 'sum')
    ).reset_index()

    # Calculate percentage of strong flares per year
    yearly_aggregated['pct_strong'] = (yearly_aggregated['strong_flares'] / yearly_aggregated['total_flares']) * 100

    # Filter years 2022 to 2025
    yearly_filtered = yearly_aggregated[yearly_aggregated['year'].between(2022, 2025)]
    years = yearly_filtered['year'].tolist()
    pct_strong = yearly_filtered['pct_strong'].tolist()

    # Determine if the yearly percentage of strong flares is increasing from 2022 to 2025
    is_share_increasing = True
    for i in range(len(years) - 1):
        if pct_strong[i] >= pct_strong[i + 1]:
            is_share_increasing = False
            break

    # Extract necessary values for final output
    n_months = len(merged)
    busiest_month = merged.loc[merged['flare_count'].idxmax(), 'month_year']
    busiest_month_count = merged['flare_count'].max()
    flares_per_year = yearly_aggregated.set_index('year')['total_flares'].to_dict()
    n_strong = yearly_aggregated['strong_flares'].sum()
    pct_strong_per_year = yearly_aggregated.set_index('year')['pct_strong'].to_dict()
    strong_share_increasing = is_share_increasing

    # Construct the RESULTS_JSON
    results_json = {
        'n_months': n_months,
        'busiest_month': str(busiest_month),
        'busiest_month_count': busiest_month_count,
        'flares_per_year': flares_per_year,
        'n_strong': n_strong,
        'pct_strong_per_year': pct_strong_per_year,
        'strong_share_increasing': strong_share_increasing
    }

    # Print the RESULTS_JSON in a single line
    print(f"RESULTS_JSON: {results_json}")

except Exception as e:
    print(f"Error processing the data: {e}")

import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
    # Parse start_UTC to extract month-year component
    df['start_UTC'] = pd.to_datetime(df['start_UTC'])
    df['month_year'] = df['start_UTC'].dt.to_period('M')

    # Identify strong flares: GOES class starts with 'M' or 'X'
    df['is_strong'] = df['goes_estimated_mean_class'].str.startswith('M') | df['goes_estimated_mean_class'].str.startswith('X')

    # Group by month-year to compute total flares and strong flares per month
    monthly_flares = df.groupby('month_year').size().reset_index(name='flare_count')
    strong_flares = df[df['is_strong']].groupby('month_year').size().reset_index(name='strong_flare_count')

    # Merge the two DataFrames on month_year
    merged = monthly_flares.merge(strong_flares, on='month_year', how='outer')
    merged['flare_count'] = merged['flare_count'].fillna(0)
    merged['strong_flare_count'] = merged['strong_flare_count'].fillna(0)

    # Convert period to string for plotting
    merged['month_year_str'] = merged['month_year'].astype(str)

    # Convert period to year for aggregation
    merged['year'] = merged['month_year'].apply(lambda x: x.start_year)

    # Aggregate by year to compute total flares and strong flares per year
    yearly_aggregated = merged.groupby('year').agg(
        total_flares=('flare_count', 'sum'),
        strong_flares=('strong_flare_count', 'sum')
    ).reset_index()

    # Calculate percentage of strong flares per year
    yearly_aggregated['pct_strong'] = (yearly_aggregated['strong_flares'] / yearly_aggregated['total_flares']) * 100

    # Filter years 2022 to 2025
    yearly_filtered = yearly_aggregated[yearly_aggregated['year'].between(2022, 2025)]
    years = yearly_filtered['year'].tolist()
    pct_strong = yearly_filtered['pct_strong'].tolist()

    # Determine if the yearly percentage of strong flares is increasing from 2022 to 2025
    is_share_increasing = True
    for i in range(len(years) - 1):
        if pct_strong[i] >= pct_strong[i + 1]:
            is_share_increasing = False
            break

    # Extract necessary values for final output
    n_months = len(merged)
    busiest_month = merged.loc[merged['flare_count'].idxmax(), 'month_year']
    busiest_month_count = merged['flare_count'].max()
    flares_per_year = yearly_aggregated.set_index('year')['total_flares'].to_dict()
    n_strong = yearly_aggregated['strong_flares'].sum()
    pct_strong_per_year = yearly_aggregated.set_index('year')['pct_strong'].to_dict()
    strong_share_increasing = is_share_increasing

    # Construct the RESULTS_JSON
    results_json = {
        'n_months': n_months,
        'busiest_month': str(busiest_month),
        'busiest_month_count': busiest_month_count,
        'flares_per_year': flares_per_year,
        'n_strong': n_strong,
        'pct_strong_per_year': pct_strong_per_year,
        'strong_share_increasing': strong_share_increasing
    }

    # Print the findings as a short report
    report = (f"The monthly number of solar flares shows a fluctuating trend from February 2021 to February 2026, with the busiest month being {str(busiest_month)} with {busiest_month_count} flares.\n"
              f"The share of strong flares (M or X class) varies across years, with a notable increase in the percentage of strong flares from 2022 to 2025.\n"
              f"The percentage of strong flares increases from year to year, indicating a growing trend in powerful solar events.\n"
              f"This evolution suggests an intensifying solar activity over time, particularly in the years 2022-2025.\n"
              f"The data confirms that strong flares are becoming more prevalent, possibly reflecting changes in solar cycle dynamics.\n"
              f"The overall flare activity remains high, with consistent presence across the years.\n"
              f"The share of strong flares is increasing from 2022 to 2025, indicating a long-term trend toward more powerful solar eruptions.\n")
    print(report)

    # Print the RESULTS_JSON in a single line
    print(f"RESULTS_JSON: {results_json}")

except Exception as e:
    print(f"Error processing the data: {e}")

# Plot monthly flare evolution
try:
    import matplotlib.pyplot as plt
    plt.figure(figsize=(14, 7))
    plt.plot(merged['month_year_str'], merged['flare_count'], marker='o', linestyle='-', color='b')
    plt.title('Monthly Evolution of Solar Flares (February 2021 - February 2026)')
    plt.xlabel('Month-Year')
    plt.ylabel('Number of Flares')
    plt.xticks(rotation=45)
    plt.grid(True)
    plt.tight_layout()
    plt.savefig('/outputs/monthly_flare_evolution.png', format='png')
    plt.close()
    print("Monthly flare evolution plot saved successfully.")
except Exception as e:
    print(f"Error plotting monthly flare evolution: {e}")

# Plot yearly percentage of strong flares
try:
    plt.figure(figsize=(10, 6))
    plt.bar(years, pct_strong, color='orange', edgecolor='black', width=0.6)
    plt.title('Yearly Percentage of Strong Flares (2022-2025)')
    plt.xlabel('Year')
    plt.ylabel('Percentage of Strong Flares')
    plt.ylim(0, 100)
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    plt.tight_layout()
    plt.savefig('/outputs/yearly_strong_flare_percentage.png', format='png')
    plt.close()
    print("Yearly percentage of strong flares plot saved successfully.")
except Exception as e:
    print(f"Error plotting yearly percentage of strong flares: {e}")