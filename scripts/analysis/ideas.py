import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
from datetime import datetime, timedelta


def analyze_price_patterns():
    """Framework for analyzing various aspects of AWS spot pricing"""

    # 1. Price Change Magnitude Analysis
    query_price_changes = """
    WITH price_changes AS (
        SELECT 
            id_instance,
            price_timestamp,
            spot_price,
            LAG(spot_price) OVER (PARTITION BY id_instance ORDER BY price_timestamp) as previous_price
        FROM spot_prices
        WHERE region = %s
    )
    SELECT
        id_instance,
        price_timestamp,
        spot_price,
        previous_price,
        ((spot_price - previous_price) / previous_price * 100) as price_change_percent
    FROM price_changes
    WHERE previous_price IS NOT NULL
    AND previous_price > 0
    """

    # 2. Day of Week Analysis
    query_dow_patterns = """
    SELECT 
        EXTRACT(DOW FROM price_timestamp) as day_of_week,
        COUNT(*) as update_count,
        AVG(spot_price) as avg_price,
        STDDEV(spot_price) as price_volatility
    FROM spot_prices
    WHERE region = %s
    GROUP BY day_of_week
    ORDER BY day_of_week
    """

    # 3. Price Stability Periods
    query_stable_periods = """
    WITH price_runs AS (
        SELECT 
            id_instance,
            price_timestamp,
            spot_price,
            SUM(CASE 
                WHEN LAG(spot_price) OVER (PARTITION BY id_instance ORDER BY price_timestamp) != spot_price 
                THEN 1 ELSE 0 
            END) OVER (PARTITION BY id_instance ORDER BY price_timestamp) as price_run_id
        FROM spot_prices
        WHERE region = %s
    )
    SELECT 
        id_instance,
        spot_price,
        MIN(price_timestamp) as period_start,
        MAX(price_timestamp) as period_end,
        COUNT(*) as duration_points,
        EXTRACT(EPOCH FROM (MAX(price_timestamp) - MIN(price_timestamp)))/3600 as duration_hours
    FROM price_runs
    GROUP BY id_instance, spot_price, price_run_id
    HAVING COUNT(*) > 1
    ORDER BY duration_hours DESC
    """

    # 4. Time Between Major Price Changes
    query_major_changes = """
    WITH price_changes AS (
        SELECT 
            id_instance,
            price_timestamp,
            spot_price,
            LAG(spot_price) OVER (PARTITION BY id_instance ORDER BY price_timestamp) as prev_price,
            LAG(price_timestamp) OVER (PARTITION BY id_instance ORDER BY price_timestamp) as prev_timestamp
        FROM spot_prices
        WHERE region = %s
    )
    SELECT 
        id_instance,
        price_timestamp,
        prev_timestamp,
        EXTRACT(EPOCH FROM (price_timestamp - prev_timestamp))/3600 as hours_between_changes,
        ((spot_price - prev_price) / prev_price * 100) as price_change_percent
    FROM price_changes
    WHERE ABS((spot_price - prev_price) / prev_price * 100) > 10  -- Major changes > 10%
    """


def create_visualizations(df_changes, df_dow, df_stable, df_major):
    """Create various visualizations for spot price analysis"""

    # 1. Price Change Distribution
    plt.figure(figsize=(15, 10))

    # Histogram of price changes
    plt.subplot(2, 2, 1)
    sns.histplot(data=df_changes, x="price_change_percent", bins=50)
    plt.title("Distribution of Price Changes")
    plt.xlabel("Price Change (%)")

    # 2. Day of Week Patterns
    plt.subplot(2, 2, 2)
    sns.barplot(data=df_dow, x="day_of_week", y="update_count")
    plt.title("Updates by Day of Week")

    # 3. Price Stability Duration
    plt.subplot(2, 2, 3)
    sns.histplot(data=df_stable, x="duration_hours", bins=30)
    plt.title("Distribution of Price Stability Periods")
    plt.xlabel("Duration (hours)")

    # 4. Major Price Changes
    plt.subplot(2, 2, 4)
    sns.scatterplot(data=df_major, x="hours_between_changes", y="price_change_percent")
    plt.title("Major Price Changes vs Time Between Changes")

    plt.tight_layout()
    return plt


def additional_analyses():
    """Additional questions and analyses to consider"""

    # 5. Price Cyclicality Analysis
    query_cycles = """
    WITH hourly_stats AS (
        SELECT 
            id_instance,
            DATE_TRUNC('hour', price_timestamp) as hour,
            AVG(spot_price) as avg_price
        FROM spot_prices
        WHERE region = %s
        GROUP BY id_instance, hour
    )
    SELECT 
        id_instance,
        EXTRACT(HOUR FROM hour) as hour_of_day,
        AVG(avg_price) as typical_price,
        STDDEV(avg_price) as price_variability
    FROM hourly_stats
    GROUP BY id_instance, hour_of_day
    """

    # 6. Instance Type Analysis
    query_instance_patterns = """
    SELECT 
        i.instance_type,
        COUNT(DISTINCT sp.id_instance) as instance_count,
        AVG(sp.spot_price) as avg_price,
        STDDEV(sp.spot_price) as price_stddev,
        COUNT(*) / COUNT(DISTINCT sp.id_instance) as updates_per_instance
    FROM spot_prices sp
    JOIN instances i ON sp.id_instance = i.id
    WHERE sp.region = %s
    GROUP BY i.instance_type
    """

    return {
        "Additional Questions": [
            "1. Are there seasonal patterns in price updates (monthly, quarterly)?",
            "2. Is there correlation between on-demand price changes and spot price volatility?",
            "3. Do different AWS regions show different update patterns?",
            "4. Are there patterns in the sequence of instance types being updated?",
            "5. How do major AWS events (re:Invent, new instance launches) affect pricing patterns?",
            "6. Is there a relationship between instance size and update frequency?",
            "7. Do price update patterns differ between newer and older instance generations?",
            "8. Are there correlations between different regions' update times?",
            "9. How do holiday periods affect price update patterns?",
            "10. Is there a relationship between capacity availability and update frequency?",
        ],
        "Suggested Visualizations": [
            "1. Heat map of update frequency by hour and day of week",
            "2. Price volatility comparison across regions",
            "3. Update frequency vs instance age scatter plot",
            "4. Correlation matrix of price changes across related instance types",
            "5. Rolling window analysis of update frequency trends",
            "6. Geographic visualization of update propagation",
            "7. Price stability duration by instance family",
            "8. Update frequency vs instance popularity",
            "9. Seasonal decomposition of price series",
            "10. Network graph of correlated price movements",
        ],
    }


"""
Here are several interesting analyses and visualizations we could create to better understand AWS spot pricing patterns:

1. Time-Based Analysis:

I've created a comprehensive framework for analyzing AWS spot pricing patterns. Here's what's included:

1. Time-Based Analyses:
- Price change magnitude distribution
- Day of week patterns
- Duration of price stability periods
- Time between major price changes
- Hourly and daily cyclicality

2. Instance-Based Analyses:
- Update patterns by instance type
- Regional comparisons
- Instance generation analysis
- Family-based patterns

3. Additional Research Questions:
- Seasonal patterns investigation
- Correlation with on-demand prices
- Regional update propagation
- Event-based impact analysis
- Capacity vs. update frequency

4. Visualization Suggestions:
- Temporal heatmaps
- Regional comparison plots
- Instance age vs. update frequency
- Price stability duration analysis
- Network graphs of price movements

Would you like me to:
1. Implement any specific analysis from this framework?
2. Add additional metrics or visualizations?
3. Focus on a particular aspect of the pricing patterns?

The framework is modular and can be extended to investigate any specific patterns or hypotheses about AWS's spot pricing algorithm.
"""

""" OTHER """
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns


class Visualization:
    def __init__(self, df: pd.DataFrame, region=None):
        self.df = df
        self.region = region

    def setup_plot(self, title: str, xlabel: str = "", ylabel: str = ""):
        plt.figure(figsize=(12, 6))
        plt.title(title)
        plt.xlabel(xlabel)
        plt.ylabel(ylabel)

    def add_summary_statistics(self, stats: dict):
        stats_text = "\n".join([f"{key}: {value}" for key, value in stats.items()])
        plt.figtext(1.02, 0.5, stats_text, fontsize=10, va="center")

    def show_plot(self):
        plt.tight_layout()
        plt.show()

    """
    VISUALIZATION METHODS
    """

    def heatmap_update_frequency(self):
        """
        Heat map of update frequency by hour and day of week.
        """
        self.setup_plot(
            "Heat Map of Update Frequency by Hour and Day of Week",
            "Hour of Day",
            "Day of Week",
        )
        pivot_table = self.df.pivot("day_of_week", "hour_of_day", "update_count")
        sns.heatmap(pivot_table, cmap="YlGnBu", annot=True, fmt="d")
        self.show_plot()

    def price_volatility_comparison(self):
        """
        Price volatility comparison across regions.
        """
        self.setup_plot(
            "Price Volatility Comparison Across Regions", "Region", "Price Volatility"
        )
        sns.barplot(data=self.df, x="region", y="price_volatility")
        self.show_plot()

    def update_frequency_vs_instance_age(self):
        """
        Update frequency vs instance age scatter plot.
        """
        self.setup_plot(
            "Update Frequency vs Instance Age", "Instance Age", "Update Frequency"
        )
        sns.scatterplot(data=self.df, x="instance_age", y="update_frequency")
        self.show_plot()

    def correlation_matrix_price_changes(self):
        """
        Correlation matrix of price changes across related instance types.
        """
        self.setup_plot(
            "Correlation Matrix of Price Changes Across Related Instance Types"
        )
        correlation_matrix = self.df.corr()
        sns.heatmap(correlation_matrix, annot=True, cmap="coolwarm")
        self.show_plot()

    def rolling_window_analysis(self, window_size=30):
        """
        Rolling window analysis of update frequency trends.
        """
        self.setup_plot(
            "Rolling Window Analysis of Update Frequency Trends",
            "Date",
            "Update Frequency",
        )
        rolling_mean = self.df["update_frequency"].rolling(window=window_size).mean()
        plt.plot(self.df["date"], rolling_mean)
        self.show_plot()

    def geographic_visualization_update_propagation(self):
        """
        Geographic visualization of update propagation.
        """
        self.setup_plot("Geographic Visualization of Update Propagation")
        # Assuming the DataFrame has 'latitude', 'longitude', and 'update_count' columns
        plt.scatter(
            self.df["longitude"],
            self.df["latitude"],
            c=self.df["update_count"],
            cmap="viridis",
            s=50,
            alpha=0.7,
        )
        plt.colorbar(label="Update Count")
        self.show_plot()

    def price_stability_duration_by_instance_family(self):
        """
        Price stability duration by instance family.
        """
        self.setup_plot(
            "Price Stability Duration by Instance Family",
            "Instance Family",
            "Stability Duration (hours)",
        )
        sns.barplot(data=self.df, x="instance_family", y="stability_duration")
        self.show_plot()

    def update_frequency_vs_instance_popularity(self):
        """
        Update frequency vs instance popularity.
        """
        self.setup_plot(
            "Update Frequency vs Instance Popularity",
            "Instance Popularity",
            "Update Frequency",
        )
        sns.scatterplot(data=self.df, x="instance_popularity", y="update_frequency")
        self.show_plot()

    # def seasonal_decomposition_price_series(self):
    #     """
    #     Seasonal decomposition of price series.
    #     """
    #     self.setup_plot("Seasonal Decomposition of Price Series")
    #     # Assuming the DataFrame has a 'price' column and a 'date' column
    #     decomposition = seasonal_decompose(self.df.set_index("date")["price"], model="additive", period=365)
    #     decomposition.plot()
    #     self.show_plot()

    # def network_graph_correlated_price_movements(self):
    #     """
    #     Network graph of correlated price movements.
    #     """
    #     self.setup_plot("Network Graph of Correlated Price Movements")
    #     # Assuming the DataFrame has a correlation matrix
    #     correlation_matrix = self.df.corr()
    #     G = nx.from_pandas_adjacency(correlation_matrix)
    #     pos = nx.spring_layout(G)
    #     nx.draw(G, pos, with_labels=True, node_color="skyblue", edge_color="gray", node_size=500, font_size=10)
    #     self.show_plot()
