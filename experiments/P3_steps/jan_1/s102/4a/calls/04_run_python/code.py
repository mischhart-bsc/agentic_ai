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