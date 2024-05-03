import glob
import json
import os
import tempfile
from typing import Tuple
import pandas as pd
import numpy as np

from aws import AWSActionExecutor

BUCKET_NAME = "spots-experiment"


def get_event_timestamp(df, event_name):
    event_df = df[df["Event"] == event_name]
    return event_df["Timestamp"].iat[0] if not event_df.empty else None


def stats(key: str, lst: list) -> dict:
    if not lst or np.isnan(lst).all():
        return {
            f"{key}{measure}": None
            for measure in ["Mean", "Median", "Quartiles", "Min", "Max"]
        }

    measures = {
        "Mean": np.mean,
        "Median": np.median,
        "Quartiles": lambda x: np.quantile(x, [0.25, 0.5, 0.75]),
        "Min": np.min,
        "Max": np.max,
    }

    return {f"{key}{measure}": func(lst) for measure, func in measures.items()}


def load_dataframes() -> Tuple[pd.DataFrame, pd.DataFrame]:
    aws_executor = AWSActionExecutor(region="us-east-1")
    fleetLaunchDF = pd.DataFrame()
    ec2EventsDF = pd.DataFrame()
    dir = tempfile.mkdtemp(dir="data")
    try:
        # Download all files from the bucket
        # downloaded_files = aws_executor.download_all_objects(BUCKET_NAME, dir)
        downloaded_files = glob.glob("/home/ubuntu/spot/data/tmpuf67gf5t/*/*")
        print(f"Downloaded {len(downloaded_files)} files. Loading in dataframes...")

        for file in downloaded_files:
            try:
                with open(file, "r") as f:
                    data = json.load(f)
                    if "FleetId" in data:
                        fleetLaunchDF = pd.concat(
                            [fleetLaunchDF, pd.json_normalize(data)], ignore_index=True
                        )
                    else:
                        ec2EventsDF = pd.concat(
                            [ec2EventsDF, pd.json_normalize(data)], ignore_index=True
                        )

            except Exception as e:
                print(f"Error loading file {file}: {str(e)}")

    except Exception as e:
        print(f"Error downloading files: {str(e)}")

    fleetLaunchDF["Timestamp"] = pd.to_datetime(fleetLaunchDF["Timestamp"])
    ec2EventsDF["Timestamp"] = pd.to_datetime(ec2EventsDF["Timestamp"])
    print(
        f"Loaded {len(fleetLaunchDF)} fleet launch events and {len(ec2EventsDF)} EC2 events"
    )
    return fleetLaunchDF, ec2EventsDF


def get_instance_metrics(instance_events: pd.DataFrame) -> dict:
    if len(instance_events) < 2:
        raise ValueError(
            f"Instance {instance_events['InstanceId'].iat[0]} has less than 2 events"
        )

    instance_id = instance_events["InstanceId"].iat[0]
    fleet_launch = instance_events["FleetLaunch"].iat[0]

    timestamps = {
        "start": get_event_timestamp(instance_events, "instanceStarted"),
        "end": get_event_timestamp(instance_events, "instanceTerminated"),
        "rebalance": get_event_timestamp(instance_events, "rebalanceRecommendation"),
        "eviction": get_event_timestamp(instance_events, "spotInterruption"),
    }
    if timestamps["start"] is None or timestamps["end"] is None:
        raise ValueError(f"Missing start or end event for instance {instance_id}")

    return {
        "InstanceId": instance_id,
        "Evicted": timestamps["eviction"] is not None,
        "Rebalance": timestamps["rebalance"] is not None,
        "BootupTime": (timestamps["start"] - fleet_launch).total_seconds(),
        "RunningTime": (timestamps["end"] - timestamps["start"]).total_seconds(),
        "EvictedTime": (
            (timestamps["eviction"] - timestamps["start"]).total_seconds()
            if timestamps["eviction"]
            else None
        ),
        "EvictedTerminationTime": (
            (timestamps["end"] - timestamps["eviction"]).total_seconds()
            if timestamps["eviction"]
            else None
        ),
        "RebalanceEvictionTime": (
            (timestamps["eviction"] - timestamps["rebalance"]).total_seconds()
            if timestamps["rebalance"] and timestamps["eviction"]
            else None
        ),
    }


def analyze(experimentDF: pd.DataFrame, instance_ids: list) -> dict:
    try:
        res = []
        for instance_id in instance_ids:
            instanceDF = experimentDF[experimentDF["InstanceId"] == instance_id]
            if instanceDF.empty:
                continue
            try:
                res.append(get_instance_metrics(instanceDF))

            except Exception as e:
                print(f"Error in analyze, appending to res: {e}")
                continue

        bootup_times = [instance["BootupTime"] for instance in res]
        running_times = [instance["RunningTime"] for instance in res]
        evicted_times = [
            instance["EvictedTime"] for instance in res if instance["Evicted"]
        ]
        evicted_termination_times = [
            instance["EvictedTerminationTime"]
            for instance in res
            if instance["Evicted"]
        ]
        rebalance_eviction_times = [
            instance["RebalanceEvictionTime"]
            for instance in res
            if instance["Rebalance"] and instance["Evicted"]
        ]

        return {
            "NumInstances": len(res),
            "NumEvicted": len(evicted_times),
            "NumRebalance": len(rebalance_eviction_times),
            "EvictedPercentage": len(evicted_times) / len(res) * 100,
            **stats("Bootup", bootup_times),
            **stats("Running", running_times),
            **stats("Evicted", evicted_times),
            "EvictedTerminationMean": (
                np.mean(evicted_termination_times)
                if evicted_termination_times
                else None
            ),
        }
    except Exception as e:
        print(f"Error in analyze: {e}")
        return


def main():
    fleetLaunchDF, ec2EventsDF = load_dataframes()
    fleetLaunchDF.sort_values(by="Timestamp", inplace=True)

    num = 1
    filename = f"eviction_time_analysis_{num}.csv"
    while os.path.exists(filename):
        num += 1
        filename = f"eviction_time_analysis_{num}.csv"

    with open(filename, "a") as f:
        for fleet in fleetLaunchDF.iterrows():
            instance_ids = fleet[1]["InstanceIds"]
            instance_type = fleet[1]["InstanceType"]
            availability_zone = fleet[1]["AvailabilityZone"]
            fleet_launch = fleet[1]["Timestamp"]
            vcpus = fleet[1]["NumVCpus"]

            experimentDF = ec2EventsDF[ec2EventsDF["InstanceId"].isin(instance_ids)]
            experimentDF.insert(0, "FleetLaunch", fleet_launch)

            print(
                f"Analyzing {len(instance_ids)} instances in ({availability_zone} - {instance_type}). FleetId: {fleet[1]['FleetId']}"
            )

            try:
                res = analyze(experimentDF, instance_ids)
                if not res:
                    continue

                results_df = pd.DataFrame([res])
                results_df.insert(0, "AvailabilityZone", availability_zone)
                results_df.insert(1, "InstanceType", instance_type)
                results_df.insert(2, "Timestamp", fleet_launch)
                results_df.insert(2, "NumVCpus", vcpus)

                results_df.to_csv(f, header=f.tell() == 0, index=False)

            except Exception as e:
                print(f"Error analyzing instances: {e}")
                return

    print(f"Results saved to {filename}")

    # aws_executor = AWSActionExecutor(region="us-east-1")
    # for obj in object_keys:
    #     aws_executor.move_file(BUCKET_NAME, obj, f"{BUCKET_NAME}_processed")
    # print("Files moved to processed folder")
    return filename


if __name__ == "__main__":
    main()
