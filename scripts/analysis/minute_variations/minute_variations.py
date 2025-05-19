import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

from scripts.analysis.analysis_utils import execute_query


def fetch_variation_data(region=None) -> pd.DataFrame:
    """
    Fetch variation data for a given region.
    """
    query = """
    WITH time_differences AS (
        SELECT
            id_instance,
            price_timestamp,
            spot_price,
            EXTRACT(EPOCH FROM (price_timestamp - LAG(price_timestamp)
            OVER (PARTITION BY id_instance ORDER BY price_timestamp))) / 60.0 as minutes_difference
        FROM spot_prices sp
        {where_clause}
        ORDER BY id_instance, price_timestamp
    )
    SELECT
        id_instance,
        minutes_difference
    FROM time_differences
    WHERE minutes_difference IS NOT NULL
    AND minutes_difference > 0  -- Filter negative values
    AND minutes_difference < 2000;  -- Filter values more than 24 hours;
    """
    where_clause = (
        f"JOIN instance_locations il ON il.id = sp.id_instance WHERE region = '{region}'"
        if region
        else ""
    )
    query = query.format(where_clause=where_clause)
    print(f"Executing query: {query}")

    df = execute_query(query, (region,))
    if not df.empty:
        df.columns = ["id_instance", "minutes_difference"]
        df["minutes_difference"] = df["minutes_difference"].astype(float)
        print(f"Dataframe has {len(df)} records")
    return df


def plot_variation_distribution(df: pd.DataFrame, region=None, bins=30):
    """
    Create distribution plots for price update intervals.
    """
    print("Plotting price update intervals distribution")
    plt.figure(figsize=(12, 6))

    # Create subplot for the histogram
    plt.subplot(1, 2, 1)
    sns.histplot(data=df, x="minutes_difference", bins=bins)
    plt.title("Distribution of Price Update Intervals")
    plt.xlabel("Time Between Updates (minutes)")
    plt.ylabel("Count")

    # Create subplot for the box plot
    plt.subplot(1, 2, 2)
    sns.boxplot(y=df["minutes_difference"])
    plt.title("Box Plot of Update Intervals")
    plt.ylabel("Time Between Updates (minutes)")

    # Add summary statistics as text
    stats = f"""
    Summary Statistics (minutes):
    Mean: {df['minutes_difference'].mean():.2f}
    Median: {df['minutes_difference'].median():.2f}
    Std Dev: {df['minutes_difference'].std():.2f}
    Min: {df['minutes_difference'].min():.2f}
    Max: {df['minutes_difference'].max():.2f}
    """

    plt.figtext(1.02, 0.5, stats, fontsize=10, va="center")

    title = (
        f"Price Update Intervals Distribution - Instance {region}"
        if region
        else "Price Update Intervals Distribution - All Instances"
    )
    plt.suptitle(title)
    plt.tight_layout()

    return plt


def analyze_variations(region=None):
    """
    Analyze price update intervals for a given region.
    """
    df = fetch_variation_data(region)
    if df.empty:
        raise Exception("Failed to fetch variation data")

    plot = plot_variation_distribution(df, region)
    print("\nSummary Statistics:")
    print(df["minutes_difference"].describe())

    return plot


# Example usage:
if __name__ == "__main__":
    try:
        # Analyze all instances
        # plot = analyze_variations()
        plot = analyze_variations("us-east-1")
        plot.show()

    except Exception as e:
        print(f"Failed to analyze price variations: {e}")
        exit(1)
