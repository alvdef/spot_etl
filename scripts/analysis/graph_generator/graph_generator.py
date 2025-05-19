from typing import List, Dict, Tuple, Union
import os
import concurrent.futures
from datetime import datetime, timezone
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import matplotlib.dates as mdates
from collections import defaultdict
from datetime import timedelta

from database import Psycopg2DatabaseManager, SyncSpotStorage
from scripts.script_utils import handle_dates, sort_instance_types

PD = "Linux/UNIX"
COLORS = ["b", "g", "r", "c", "m", "y"]  # Different colors for different lines
FOLDER_NAME = "pdfs"
# Define your color mapping for risk levels
color_map = {
    0: "lightgreen",  # Light green for the lowest risk
    1: "lightblue",  # Light blue as a step up from the lowest risk
    2: "lightyellow",  # Light yellow for mid-range risk
    3: "peachpuff",  # Peachpuff (light orange) for higher risk
    4: "lightsalmon",  # Light salmon (red) for the highest risk
}


def round_time(dt):
    return dt.replace(second=0, microsecond=0, minute=0, hour=dt.hour)


def build_line_graph(
    region: str,
    it: str,
    spot_prices: Dict[str, Dict[datetime, float]],
    on_demand_prices: Union[float, None],
    eviction_risk: List[Tuple[int, datetime]],
    pdf: PdfPages,
):
    fig, ax = plt.subplots(figsize=(8, 6))
    fig.suptitle(f"{region} - {it}")

    for i, (label, line_data) in enumerate(sorted(spot_prices.items())):
        x = list(line_data.keys())  # dates
        y = list(line_data.values())  # prices
        ax.plot(x, y, label=label, color=COLORS[i % len(COLORS)])

    ax.set_ylabel("Price")
    ax.legend()

    if on_demand_prices is not None:
        ax.set_ylim(top=on_demand_prices)

    # Calculate the number of days between the first and last timestamp
    all_timestamps = sorted(
        timestamp
        for line_data in spot_prices.values()
        for timestamp in line_data.keys()
    )
    num_days = (all_timestamps[-1] - all_timestamps[0]).days

    # Set the major ticks to Mondays and minor ticks to every day
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    ax.xaxis.set_minor_locator(mdates.DayLocator())

    # Set the major tick formatter to show the day of the month
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))

    ax.xaxis.set_tick_params(rotation=70, labelsize=8)

    # Add background coloring based on eviction risk
    for risk_level, date in eviction_risk:
        start_date = date.replace(hour=0, minute=0, second=0)
        end_date = date + timedelta(
            days=1
        )  # Assuming risk level applies for the whole day
        ax.axvspan(
            start_date, end_date, color=color_map.get(risk_level, "grey"), alpha=0.5
        )

    plt.subplots_adjust(bottom=0.2, top=0.9)
    pdf.savefig(fig)
    plt.close(fig)


def region_prices(region: str, start_time: datetime, end_time: datetime):
    filename = f"{FOLDER_NAME}/{region}_{start_time.strftime('%Y-%m-%d')}_{end_time.strftime('%Y-%m-%d')}.pdf"
    storage = SyncSpotStorage()
    instance_types = sorted(storage.get_instance_types(region), key=sort_instance_types)
    instance_types = [it for it in instance_types if it.startswith("c")]

    print(f"{region} -- {len(instance_types)} it -- {filename}")
    with PdfPages(filename) as pdf:
        for it in instance_types:
            prices = storage.get_spot_prices(
                region=region,
                instance_type=it,
                product_description=PD,
                price_timestamp=(start_time, end_time),
            )
            if not prices:
                continue

            on_demand = storage.get_on_demand_price(
                region=region,
                instance_type=it,
                product_description=PD,
            )

            eviction_risk = storage.get_all_eviction_risk(
                region=region,
                instance_type=it,
                product_description=PD,
            )

            # Step 1: Create a dictionary with av_zone as key and value as list
            averaged_prices = defaultdict(lambda: defaultdict(list))
            for price in prices:
                av_zone, time, price_value = price[1], price[5], price[4]
                rounded_time = round_time(time)
                averaged_prices[av_zone][rounded_time].append(price_value)

            # Average the prices for each av_zone and hour
            for av_zone in averaged_prices:
                for hour in averaged_prices[av_zone]:
                    averaged_prices[av_zone][hour] = sum(
                        averaged_prices[av_zone][hour]
                    ) / len(averaged_prices[av_zone][hour])

            # Step 2: Sort the values per date
            for av_zone in averaged_prices:
                averaged_prices[av_zone] = dict(
                    sorted(averaged_prices[av_zone].items())
                )

            build_line_graph(region, it, averaged_prices, on_demand, eviction_risk, pdf)


def main(start_time: datetime, end_time: datetime) -> bool:
    print(f"Starting at {datetime.now(tz=timezone.utc)}")
    start_time, end_time = handle_dates(start_time, end_time)

    if start_time >= end_time:
        print("Start time is greater than end time")
        return False

    if not os.path.exists(FOLDER_NAME):
        os.makedirs(FOLDER_NAME)

    try:
        Psycopg2DatabaseManager.initialize()

        storage = SyncSpotStorage()
        regions = storage.get_regions(spot=True)
        regions = ["us-east-1"]
        # print(f"Regions: {regions}")

        with concurrent.futures.ThreadPoolExecutor() as executor:
            futures = {
                executor.submit(region_prices, region, start_time, end_time)
                for region in regions
            }

        for future in concurrent.futures.as_completed(futures):
            try:
                future.result()
            except Exception as e:
                print(f"Error generating graph for region: {e}")

        return True

    except Exception as e:
        print(f"Error on main: {e}")
        return False


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "-s",
        "--start",
        type=str,
        help="start time in format YYYY-MM-DD-HH. Required if -e (--end) is used.",
    )
    parser.add_argument(
        "-e", "--end", type=str, help="end time in format YYYY-MM-DD-HH"
    )
    args = parser.parse_args()

    if not args.start:
        print("Start date neccessary")
        exit(1)

    start_time, end_time = False, False
    if args.start:
        if not args.end:
            end_time = datetime.now(tz=timezone.utc)
        else:
            end_time = datetime.strptime(args.end, "%Y-%m-%d-%H").astimezone(
                timezone.utc
            )

        start_time = datetime.strptime(args.start, "%Y-%m-%d-%H").astimezone(
            timezone.utc
        )

    if not main(start_time, end_time):
        # main returned False -> something went wrong
        exit(1)

    # everything went well
    exit(0)
