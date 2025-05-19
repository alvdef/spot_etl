"""
metrics:
 - num_instances
 - num_benchmarks
 - num inserted
"""

from datetime import datetime, timezone
from typing import List, Tuple
import requests

from aws import AWSActionExecutor
from database import Psycopg2DatabaseManager, SyncSpotStorage
from models import CloudwatchKeyValue


def API_URL(instance: str) -> str:
    return f"https://keeper.sparecores.net/server/aws/{instance}/benchmarks"


def get_benchmarks(instances: List[str]) -> List[Tuple[float, float, str]]:
    all_benchmarks: List[Tuple[float, float, str]] = []
    for instance in instances:
        res = requests.get(API_URL(instance)).json()

        single_core = 0.0
        multi_core = 0.0
        for benchmark in res:
            if benchmark.get("benchmark_id") == "stress_ng:cpu_all":
                config = benchmark.get("config", {})
                cores = config.get("cores")
                score: float = benchmark.get("score", 0.0)

                if cores == 1:
                    single_core = score
                else:
                    multi_core = score

        if single_core != 0.0 and multi_core == 0.0:
            multi_core = single_core

        all_benchmarks.append((single_core, multi_core, instance))

    return all_benchmarks


def main() -> Tuple[bool, CloudwatchKeyValue]:
    metrics = {
        "num_instances": 0,
        "num_benchmarks": 0,
        "num_inserted": 0,
    }

    print(f"Starting at {datetime.now(tz=timezone.utc)}")
    try:
        Psycopg2DatabaseManager.initialize()
        storage = SyncSpotStorage()
        instance_types = storage.get_instance_types_for_benchmarks()
        print(f"Got {len(instance_types)} its.")

        benchmarks_instances = get_benchmarks(instance_types)
        print(
            f"Got {len(benchmarks_instances)} benchmarks. {len(instance_types) - len(benchmarks_instances)} not found."
        )
        num_insterted = storage.insert_benchmarks(benchmarks_instances)
        print(f"Inserted {num_insterted} benchmarks.")

        metrics["num_instances"] = len(instance_types)
        metrics["num_benchmarks"] = len(benchmarks_instances)
        metrics["num_inserted"] = num_insterted

        return True, metrics

    except Exception as e:
        print(f"Error on main: {e}")
        return False, metrics
    finally:
        Psycopg2DatabaseManager.close()


def lambda_handler(event, context):
    task_id = event.get("id", "default")

    invoke_time_str = event.get("time", None)
    invoke_time = (
        datetime.strptime(invoke_time_str, "%Y-%m-%dT%H:%M:%SZ")
        if invoke_time_str
        else None
    )

    result, metrics = main()
    exec = AWSActionExecutor()
    uploaded = exec.put_metrics_data(
        "Spot/InsertInstanceDetails", exec.format_metric_data(metrics, {}, invoke_time)
    )
    if not uploaded:
        raise Exception("An error occurred while uploading metrics")

    if result is False:
        raise Exception("An error occurred while processing the task")

    return result


if __name__ == "__main__":
    if not main():
        # main returned False -> something went wrong
        exit(1)

    # everything went well
    exit(0)
