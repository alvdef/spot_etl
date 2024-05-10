import argparse
from datetime import datetime, timezone
import os
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import matplotlib.dates as mdates

from database import Psycopg2DatabaseManager, SyncSpotStorage
from scripts.script_utils import handle_dates


COLORS = ["b", "g", "r", "c", "m", "y"]  # Different colors for different lines


def build_line_graph(prices, it, region):
    fig, ax = plt.subplots(figsize=(8, 6))
    fig.suptitle(f"{region} - {it}")

    for i, (label, line_data) in enumerate(prices.items()):
        x = [entry[0] for entry in line_data]  # dates
        y = [entry[1] for entry in line_data]  # prices
        ax.plot(x, y, label=label, color=COLORS[i])

    ax.set_ylabel("Price")
    ax.legend()

    interval = max(1, len(prices["a"]) // 400)
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=interval))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b %Y"))
    ax.xaxis.set_minor_locator(mdates.DayLocator())
    ax.xaxis.set_tick_params(rotation=45)

    return ax


def region_prices(region: str, start_time: datetime, end_time: datetime):
    storage = SyncSpotStorage()
    pass
    # TODO: TEST GETTERS
    av_zones = storage.get_av_zones(region)
    instance_types = storage.get_instance_types(spot=True, region=region)
    folder_name = "pdfs"
    if not os.path.exists(folder_name):
        os.makedirs(folder_name)
    filename = f"{folder_name}/{region}_{start_time.strftime('%Y-%m-%d')}_{end_time.strftime('%Y-%m-%d')}.pdf"

    print(f"{region} -- {len(av_zones)} az -- {len(instance_types)} it -- {filename}")
    with PdfPages(filename) as pdf:
        for it in instance_types:
            prices_on_azs = {az: [] for az in av_zones}
            for az in av_zones:
                prices = storage.get_spot_prices(
                    regions=[region],
                    av_zones=[az],
                    product_descriptions=["Linux/UNIX"],
                    instance_types=[it],
                    retrieval_timestamp=(start_time, end_time),
                )
                prices.sort(key=lambda x: (x[7], x[6]))
                prices_on_azs[az] += (
                    [(price[7], price[5]) for price in prices] if prices else []
                )

            if not [prices_on_azs[az] for az in av_zones if prices_on_azs[az]]:
                continue

            graph = build_line_graph(prices_on_azs, it, region)
            plt.subplots_adjust(bottom=0.2, top=0.9)
            pdf.savefig(graph.figure)
            plt.close(graph.figure)


def main(start_time: datetime, end_time: datetime) -> bool:
    print(f"Starting at {datetime.now(tz=timezone.utc)}")
    start_time, end_time = handle_dates(start_time, end_time)

    if start_time >= end_time:
        print("Start time is greater than end time")
        return False

    try:
        Psycopg2DatabaseManager.initialize()

        storage = SyncSpotStorage()
        regions = storage.get_regions(spot=True)
        regions = [
            "ap-northeast-1",
            "ap-northeast-2",
            "ap-northeast-3",
            "ap-south-1",
            "ap-southeast-1",
            "ap-southeast-2",
            "ca-central-1",
            "eu-central-1",
            "eu-north-1",
            "eu-west-1",
            "eu-west-2",
            "eu-west-3",
            "sa-east-1",
            "us-east-1",
            "us-east-2",
            "us-west-1",
            "us-west-2",
        ]
        print(f"Regions: {regions}")
        for region in regions:
            region_prices(region, start_time, end_time)

        return True

    except Exception as e:
        print(f"Error on main: {e}")
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "-s",
        "--start",
        type=str,
        help="start time in format YYYY-MM-DD-HH. Required if -e",
    )
    parser.add_argument(
        "-e", "--end", type=str, help="end time in format YYYY-MM-DD-HH"
    )
    args = parser.parse_args()

    if not args.start and args.end:
        exit(1)

    start_time, end_time = False, False
    if args.start:
        if not args.end:
            end_time = datetime.now(tz=timezone.utc)
        else:
            end_time = datetime.strptime(args.end, "%Y-%m-%d-%H")

        start_time = datetime.strptime(args.start, "%Y-%m-%d-%H")
    else:
        exit(1)

    if not main(start_time, end_time):
        # main returned False -> something went wrong
        exit(1)

    # everything went well
    exit(0)
