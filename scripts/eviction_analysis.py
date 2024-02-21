import argparse
from datetime import datetime, timezone
from datetime import datetime
import os
import json
import csv
import boto3

BUCKET_NAME = 'eviction-rates'
OUTPUT_FILE = 'eviction_analysis_r.csv'


"""
x cada region, inst type, pd
comparar entrada ahora con la anterior
- registro ultima modificacion en un dict
- dict con lo antiguo cargado
- parsear json y cargar en dict lo nuevo

comparar las entradas, si diferentes meter en changes con campos:
-reg, it, pd
-r y s para antes y despues (4 datos)
-fecha ult modificacion y la del archivo

cambiar fecha ult modificacion
al final de la ejecucion no hacer nada

carga ficheros: hacer ls en s3, fecha start como arg (para poder partir de otro momento que no sea el inicial)
ordenar y descartar ficheros hasta q la fecha coincida
primera carga con el [0]


{
    region: {
        product_description: {
            instance_type: {
                "s": int,
                "r": int
            }
        }
    }
}
"""


def process_data(old_data: dict, new_data: dict, last_modificated: dict, date: datetime) -> list[dict]:
    changes = []
    
    for region, region_data in new_data.items():
        for product_description, product_description_data in region_data.items():
            for instance_type, instance_type_data in product_description_data.items():
                # Check if instance type exists in old data
                if instance_type in old_data.get(region, {}).get(product_description, {}):
                    old_value = old_data[region][product_description][instance_type]
                    new_value = instance_type_data

                    # If values are different, add change to list
                    if old_value["r"] != new_value["r"]:
                        change = {
                            "region": region,
                            "product_description": "Linux/UNIX" if product_description == "Linux" else "Windows",
                            "instance_type": instance_type,
                            "old_s": old_value["s"],
                            "old_r": old_value["r"],
                            "new_s": new_value["s"],
                            "new_r": new_value["r"],
                            "date": date,
                            "last_change": last_modificated.get(region, {}).get(product_description, {}).get(instance_type, date)
                        }
                        # print(change)
                        changes.append(change)
                        last_modificated.setdefault(region, {}).setdefault(product_description, {})[instance_type] = date
                        
                else:
                    last_modificated.setdefault(region, {}).setdefault(product_description, {})[instance_type] = date
                    
    print(f"{len(changes)} changes")
    return changes


def write_to_csv(changes: list[dict]):
    with open(OUTPUT_FILE, 'a') as csvfile:
        fieldnames = ['region', 'product_description', 'instance_type', 'old_s', 'old_r', 'new_s', 'new_r', 'date', 'last_change']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        
        if not os.path.exists(OUTPUT_FILE):
            writer.writeheader()    
        
        for change in changes:
            writer.writerow(change)



def load_file(file_name: str) -> dict:
    s3 = boto3.client('s3')
    temp_file_name = '/tmp/temp_file.json'  # Temporary file to store the downloaded JSON
    
    try:
        s3.download_file(BUCKET_NAME, file_name, temp_file_name)
        with open(temp_file_name, 'r') as file:
            data = json.load(file)
        return data
    
    except Exception as e:
        print(f"Error in load_file: {e}")
        return None


def list_files() -> list[str]:
    try:
        s3 = boto3.client('s3')
        response = s3.list_objects_v2(Bucket=BUCKET_NAME)
        files = [obj['Key'] for obj in response.get('Contents', [])]
        files.sort()
        return files
    
    except Exception as e:
        print(f"An error occurred while listing files: {e}")
        return []
    
def filter_files(files: list[str], start_time: datetime, end_time: datetime) -> list[str]:
    return [file 
            for file in files 
            if start_time <= datetime.strptime(file.split('.')[0], "%Y-%m-%d-%H").astimezone(timezone.utc) <= end_time
            ]


def main(start_time: datetime, end_time: datetime):
    
    all_files = list_files()
    if not all_files: return False
    
    files = filter_files(all_files, start_time, end_time)
    if not files: return False
    
    old_data = load_file(files[0])
    last_modificated = {}
    
    for file in files[1:]:
        print(f"Processing {file}")
        date = datetime.strptime(file.split('.')[0], "%Y-%m-%d-%H")
        new_data = load_file(file)
        changes = process_data(old_data, new_data, last_modificated, date)
        write_to_csv(changes) if changes else None
        old_data = new_data    
    
    return True


if __name__ == "__main__":
    print(f"Starting execution at {datetime.now(tz=timezone.utc)}")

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
    parser.add_argument(
        "-l", "--local", type=str, help="check local storage instead of database"
    )
    parser.add_argument(
        "-od",
        "--ondemand",
        type=bool,
        default=False,
        help="retreives on demand prices instead",
    )
    args = parser.parse_args()

    if not args.start and args.end:
        print("Start time must be provided if end time is provided")
        exit(1)

    start_time, end_time = False, False
    if args.start:
        if not args.end:
            end_time = datetime.now(tz=timezone.utc)
        else:
            end_time = datetime.strptime(args.end, "%Y-%m-%d-%H").astimezone(timezone.utc)

        start_time = datetime.strptime(args.start, "%Y-%m-%d-%H").astimezone(timezone.utc)

    if not main(start_time, end_time):
        # main returned False -> something went wrong
        exit(1)

    # everything went well
    exit(0)