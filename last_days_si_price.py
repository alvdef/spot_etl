import argparse
import concurrent.futures
import csv
import boto3
import data_collection as dc


def spot_prices(region, hour) -> list:
    ec2_reg = dc.EC2RegionClient(region)
    price = ec2_reg.spot_prices(hour)
    return price


def main(days):
    # regions = [region['RegionName'] for region in boto3.client('ec2').describe_regions()['Regions']]
    regions = ['us-east-1']
    prices = []
    with concurrent.futures.ThreadPoolExecutor() as executor:
        futures = []
        for hour in range(1, days*24+1):
            for region in regions:
                futures.append(executor.submit(spot_prices, region, hour))
            print(f"Retrieving spot prices for {hour} hours ago")
        
        

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("days", type=int, help="number of days to retrieve spot prices for")
    args = parser.parse_args()
    main(args.days)
