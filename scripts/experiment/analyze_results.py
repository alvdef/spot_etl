import json
import os
import tempfile
from typing import Tuple
import pandas as pd

from aws import AWSActionExecutor

BUCKET_NAME = "spots-experiment"

def load_dataframes() -> Tuple[pd.DataFrame, pd.DataFrame]:
    aws_executor = AWSActionExecutor(region="us-east-1")
    with tempfile.TemporaryDirectory() as tmp_dir:
        try:
            # Download all files from the bucket
            object_keys = [obj["Key"] for obj in aws_executor.list_files(BUCKET_NAME)]
            downloaded_files = aws_executor.download_all_objects(BUCKET_NAME, tmp_dir)
            print(f"Downloaded {len(downloaded_files)} files")

            fleetLaunchDF = pd.DataFrame()
            ec2EventsDF = pd.DataFrame()

            for file in downloaded_files:
                try:
                    with open(file, "r") as f:
                        data = json.load(f)
                        if "FleetId" in data:
                            fleetLaunchDF = fleetLaunchDF.append(data, ignore_index=True)
                        else:
                            ec2EventsDF = ec2EventsDF.append(data, ignore_index=True)
                except Exception as e:
                    print(f"Error loading file {file}: {str(e)}")

        except Exception as e:
            print(f"Error downloading files: {str(e)}")

    return fleetLaunchDF, ec2EventsDF, object_keys

def analyze(experimentDF: pd.DataFrame, instance_ids: list):    
    instance_metrics = []
    for instance_id in instance_ids:
        instance_events = experimentDF[experimentDF["InstanceId"] == instance_id][["Timestamp", "Event"]]
        instance_events["Timestamp"] = pd.to_datetime(instance_events["Timestamp"])
        instance_events["Timestamp"] = pd.to_datetime(instance_events["Timestamp"])
    
        evicted = instance_events["Event"].str.contains("spotInterruption").any()
        rebalance = instance_events["Event"].str.contains("rebalanceRecommendation").any()
        
        start_time = instance_events[instance_events["Event"] == "instanceStarted"]["Timestamp"][0]
        eviction_time = instance_events[instance_events["Event"] == "spotInterruption"]["Timestamp"][0] if evicted else None
        end_time = instance_events[instance_events["Event"] == "instanceTerminated"]["Timestamp"][0]
        
        running_time = end_time - start_time
        evicted_time = end_time - eviction_time if eviction_time else None
        
        instance_metrics.append({
            "InstanceId": instance_id,
            "Evicted": evicted,
            "Rebalance": rebalance,
            "StartTime": start_time,
            "RunningTime": running_time,
            "EvictedTime": evicted_time
        })
    
    evicted_running_time = pd.Series([instance["RunningTime"] for instance in instance_metrics if instance["Evicted"]])
    evicted_evicted_time = pd.Series([instance["EvictedTime"] for instance in instance_metrics if instance["Evicted"]])
    all_running_time = pd.Series([instance["RunningTime"] for instance in instance_metrics])
    
    evicted_count = sum(instance["Evicted"] for instance in instance_metrics)
    rebalance_count = sum(instance["Rebalance"] for instance in instance_metrics)
    
    evicted_percentage = evicted_count / len(instance_metrics) * 100
    rebalance_percentage = rebalance_count / len(instance_metrics) * 100

    results = {
        "DeploymentTime": max(all_running_time) - min(all_running_time),
        "TotalCount": len(instance_metrics),
        "EvictedCount": evicted_count,
        "RebalanceCount": rebalance_count,
        "EvictedPercentage": evicted_percentage,
        "RebalancePercentage": rebalance_percentage,
        "EvictedRunningTimeMean": evicted_running_time.mean(),
        "EvictedRunningTimeMedian": evicted_running_time.median(),
        "EvictedRunningTimeQuartiles": evicted_running_time.quantile([0.25, 0.5, 0.75]),
        "EvictedRunningTimeMin": evicted_running_time.min(),
        "EvictedRunningTimeMax": evicted_running_time.max(),
        "EvictedEvictedTimeMean": evicted_evicted_time.mean(),
        "EvictedEvictedTimeMedian": evicted_evicted_time.median(),
        "EvictedEvictedTimeQuartiles": evicted_evicted_time.quantile([0.25, 0.5, 0.75]),
        "EvictedEvictedTimeMax": evicted_evicted_time.max(),
        "AllRunningTimeMean": all_running_time.mean(),
        "AllRunningTimeMedian": all_running_time.median(),
        "AllRunningTimeQuartiles": all_running_time.quantile([0.25, 0.5, 0.75]),
        "AllRunningTimeMin": all_running_time.min(),
        "AllRunningTimeMax": all_running_time.max()
    }
    return results

def main():
    fleetLaunchDF, ec2EventsDF, object_keys = load_dataframes()

    num = 1
    filename = f"eviction_time_analysis_{num}.csv"
    while os.path.exists(filename):
        num += 1
        filename = f"eviction_time_analysis_{num}.csv"

    with open(filename, 'a') as f:
        for fleet in fleetLaunchDF.iterrows():
            instance_ids = fleet[1]['InstanceId']
            instance_type = fleet[1]['InstanceType']
            availability_zone = fleet[1]['AvailabilityZone']
            
            experimentDF = ec2EventsDF[ec2EventsDF['InstanceId'].isin(instance_ids)]
            res = analyze(experimentDF, instance_ids)
            
            results_df = pd.DataFrame(res, index=[0])
            results_df.insert(0, "AvailabilityZone", availability_zone)
            results_df.insert(1, "InstanceType", instance_type)
            
            results_df.to_csv(f, header=f.tell()==0, index=False)
    
    print(f"Results saved to {filename}")
    
    aws_executor = AWSActionExecutor(region="us-east-1")
    for obj in object_keys:
        aws_executor.move_file(BUCKET_NAME, obj, f"{BUCKET_NAME}_processed")
    print("Files moved to processed folder")
    return filename

if __name__ == "__main__":
    main()
    
    
"""
fleetLaunch/uuid.json:
{
    Timestamp: str,
    Tags: dict,
    FleetId: str,
    InstanceId: List[str],
    InstanceType: str,
    AvailabilityZone: str,
    Lifecycle: str,
}

spotInterruption/uuid.json:
{
    InstanceId: str,
    InstanceAction: str,
    Timestamp: str,
    Event: str,
    InstanceType: str,
    AvailabilityZone: str,
    Tags: dict,
}
rebalanceRecommendation/uuid.json: / instanceStarted/uuid.json / instanceTerminated/uuid.json
{
    InstanceIds: str,
    Timestamp: str,
    Event: str,
    InstanceType: str,
    AvailabilityZone: str,
    Tags: dict,
}
"""