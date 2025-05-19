import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np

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


def fetch_hourly_counts(region=None) -> pd.DataFrame:
    """
    Fetch hourly counts of price records for a given region.
    """
    query = """
    SELECT
        EXTRACT(HOUR FROM price_timestamp) as hour_of_day,
        COUNT(*) as count
    FROM spot_prices sp
    {where_clause}
    GROUP BY hour_of_day
    ORDER BY hour_of_day;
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
        df.columns = ["hour_of_day", "count"]
        # Ensure we have all hours (0-23) in the dataset
        all_hours = pd.DataFrame({"hour_of_day": range(24)})
        df = pd.merge(all_hours, df, on="hour_of_day", how="left")
        df["count"] = df["count"].fillna(0)
        print(f"Distribution across {len(df)} hours:")
        print(df.to_string(index=False))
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


def plot_hourly_distribution(df: pd.DataFrame, region=None):
    """
    Create a circular barplot for hourly price record distribution.
    """
    print("Plotting hourly distribution")

    # Set up the figure
    fig = plt.figure(figsize=(12, 8))
    ax = fig.add_subplot(111, projection="polar")

    # Convert hours to angles in radians
    angles = np.linspace(0, 2 * np.pi, 24, endpoint=False)

    # Width of each bar (in radians)
    width = 2 * np.pi / 24

    # Create the bars
    bars = ax.bar(angles, df["count"], width=width, align="edge")

    # Customize the plot
    ax.set_theta_direction(-1)  # Clockwise
    ax.set_theta_offset(np.pi / 2)  # Start at top (12 o'clock)

    # Set the labels
    ax.set_xticks(angles + width / 2)
    ax.set_xticklabels([f"{hour:02d}:00" for hour in range(24)])

    # Add title and adjust layout
    title = (
        f"Hourly Distribution of Spot Price Records - Region {region}"
        if region
        else "Hourly Distribution of Spot Price Records - All Regions"
    )
    plt.title(title, pad=20)

    # Add summary statistics as text
    total = df["count"].sum()
    stats = f"""
    Summary Statistics:
    Total Records: {total:,.0f}
    Max Records/Hour: {df['count'].max():,.0f}
    Min Records/Hour: {df['count'].min():,.0f}
    Mean Records/Hour: {df['count'].mean():,.1f}
    """
    plt.figtext(1.02, 0.5, stats, fontsize=10, va="center")

    # Color bars based on record count
    norm = plt.Normalize(df["count"].min(), df["count"].max())
    colors = plt.cm.viridis(norm(df["count"]))
    for bar, color in zip(bars, colors):
        bar.set_facecolor(color)

    # Add colorbar
    sm = plt.cm.ScalarMappable(cmap="viridis", norm=norm)
    plt.colorbar(sm, ax=ax, label="Number of Records")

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


def analyze_hourly_distribution(region=None):
    """
    Analyze hourly distribution of price records for a given region.
    """
    df = fetch_hourly_counts(region)
    if df.empty:
        raise Exception("Failed to fetch hourly counts")

    plot = plot_hourly_distribution(df, region)
    print("\nHourly Distribution (sorted by count):")
    print(df.sort_values("count", ascending=False).to_string(index=False))

    return plot


# Example usage:
if __name__ == "__main__":
    try:
        # Analyze all instances
        # plot = analyze_variations()
        # plot = analyze_variations("ap-northeast-3")
        # plot.show()

        plot = analyze_hourly_distribution("us-east-1")
        plot.show()

    except Exception as e:
        print(f"Failed to analyze price variations: {e}")
        exit(1)
