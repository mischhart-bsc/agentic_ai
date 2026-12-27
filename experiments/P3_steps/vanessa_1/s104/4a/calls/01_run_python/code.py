import pandas as pd

# Load the CSV file into a DataFrame
file_path = '/data/stix_flarelist.csv'
try:
    df = pd.read_csv(file_path)
    print("Data loaded successfully.")
    # Display the first few rows and data types to understand structure
    print("\nFirst few rows:")
    print(df.head())
    
    print("\nData types:")
    print(df.dtypes)
    
    # Identify relevant columns for temporal analysis and flare classification
    relevant_columns = {
        'temporal': ['start_UTC', 'end_UTC', 'peak_UTC'],  # For time-based analysis
        'flare_classification': ['goes_estimated_mean_class'],  # To identify strong flares
        'additional': ['flare_id']  # For unique identification
    }
    
    print("\nRelevant columns identified:")
    for category, cols in relevant_columns.items():
        print(f'{category}: {cols}')
    
except Exception as e:
    print(f"Error loading data: {e}")