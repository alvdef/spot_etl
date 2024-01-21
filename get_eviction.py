import boto3
from datetime import datetime

if __name__ == "__main__":
    main()


def get_ec2_spot_interruption(instances=[], os=None, region=None):
    import requests
    import json

    url_interruptions = (
        "https://spot-bid-advisor.s3.amazonaws.com/spot-advisor-data.json"
    )
    try:
        response = requests.get(url=url_interruptions)
        spot_advisor = json.loads(response.text)["spot_advisor"]
    except requests.exceptions.ConnectionError:
        return

    return spot_advisor


def lambda_handler(event, context):
    bucket_name = "eviction-rates"

    current_date = datetime.now()
    file_name = current_date.strftime("%Y-%m-%d-%H")  # formats date as 'YYYY-MM-DD'

    file_content = get_ec2_spot_interruption()

    s3 = boto3.client("s3")
    s3.put_object(Body=file_content, Bucket=bucket_name, Key=file_name)
    return {"statusCode": 200, "body": "File uploaded successfully."}
