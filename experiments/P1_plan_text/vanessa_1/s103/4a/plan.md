1. Load the CSV file `/data/stix_flarelist.csv` into a DataFrame using pandas, specifying that the file has 33076 rows and 40 columns. This step reads all data and initializes the dataset for analysis.

2. Parse the `start_UTC` column (string format "YYYY-MM-DDTHH:MM:SS.SSS") into a datetime object to extract the month and year for each flare. This enables grouping by month and year to analyze temporal trends.

3. Create a new column `year_month` by combining the year and month from the parsed datetime, which will be used to group flares by month to compute the monthly count of flares.

4. Group the data by `year_month` to calculate the total number of flares per month, then aggregate to compute the monthly counts across years from 2021 to 2026.

5. Identify the busiest month (most flares) by finding the maximum count in the monthly groupings and recording its corresponding date string (e.g., "2022-03").

6. Extract the `goes_estimated_mean_class` column to determine which flares are "strong" (i.e., those with values starting with "M" or "X"), and create a boolean mask to identify strong flares.

7. Aggregate the strong flare counts by year to compute the total number of strong flares per year (2021–2026), and calculate the percentage of strong flares per year relative to total flares in that year.

8. Check whether the percentage of strong flares increases from year to year (2021→2022→2023→2024→2025) by comparing the yearly percentages sequentially. This determines the boolean value `strong_share_increasing`.

9. Generate a line plot showing the monthly flare count from February 2021 to February 2026, saving it as a PNG file in `/outputs/`. This visualizes the evolution of flare frequency over time.

10. Generate a bar plot showing the percentage of strong flares per year (2021–2025), saving it as a PNG file in `/outputs/`. This illustrates how the share of strong flares changed over time.

11. Compile a short report in stdout summarizing the key findings: total flare count evolution, peak month, and trend in strong flares.

12. Construct a JSON object with the required fields: number of months, busiest month and count, flares per year, number of strong flares, percentage of strong flares per year, and whether the share increased annually, ensuring all values are plain Python types (int, float, str, bool).

13. Output the JSON object as a single line starting with "RESULTS_JSON:" to fulfill the final requirement.