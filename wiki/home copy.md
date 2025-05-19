## Scripts
all run on lambda and perform ETL operations on the database or on s3. also post metrics on cloudwatch for debugging.
- spot retriever: retrieves spot prices from aws api
- on demand retriever: retrieves on demand prices from aws api
- eviction rates: gets daily eviction risk from semi official aws source
- instance details: if new spot instance is retrieved gets its details (arch, cpus, etc)
- create dataset: updates s3 bucket with new prices daily


### spot retriever
if not specified date, gets latest insertion on db and performs query from that point on. always gets two hours at least.
each region is queried on a different thread. price history available for the last 90 days.

deployed system: 
- eventbridge rule "retrieval-trigger" triggers lambda function "retrieval-docker" every hour at the 10s (00:10, 01:10...)
- uses nat gateway to connect to aws api
- gets prices from two hours (prices dont update inmediatly, so if its 3am, it gets the first prices of 2am and the prices left from 1am).
- inserts new data on postgres db
- posts metrics on cloudwatch
- iam permits:
    - describe_spot_price_history
    - describe_availability_zones
    - describe_regions
    - put_metric_data


### on demand retriever
gets csv with pricing for instances. prices dont change often so it isnt neccessary to update constantly. the csv contains prices for reservations, pre installed sfw and others. 
we select prices with:
if row["TermType"] == "OnDemand"
and row["Product Family"]
in ["Compute Instance", "Compute Instance (bare metal)"]
and row["Operating System"] != "NA"
and row["CapacityStatus"] == "Used"
and row["License Model"] == "No License required"
and row["Pre Installed S/W"] == "NA"
and row["Tenancy"] == "Shared"
and float(row["PricePerUnit"]) > 0

deployed system:
- eventbridge rule "ondemand-weekly" triggers lambda function "ondemand-docker" at 00:00 on sundays
- connects to aws api via nat gateway
- gets on demand pricing list, upserts all prices found on database
- posts metrics on cloudwatch
- iam permits:
    - describe_availability_zones
    - describe_regions
    - put_metric_data
    - list_price_lists
    - get_price_list_file_url


## insert eviction
gets json with info for savings rate + risk for each instance. structured per region, then it, then it.
inserts eviction risk for each (region, it, pd), as for ondemand, not differentiation on az. this would be really important data to gather as the difference seen for instance combos on different azs is very big.
not historic data, savings rate updated twice a day, eviction rate updated once per day.

deployed system:
- eventbridge rule "eviction-daily" triggers lambda function "eviction-docker" at 1am every day
- connects to internet via nat gateway. doenst use the aws api
- gets json, stores in dict and inserts the risk for each combo on database
- posts metrics
- iam permits: (none)


### insert instance details
queries db for instance types with no details, if no instances does nothing. else gets details from amazon. 
now we get vcpus, ram, archs, manufacturer, but can get all the details that aws offers on the [describe_instance_types operation](https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/ec2/client/describe_instance_types.html) (poner link a doc), must add cols on postgres table.

deployed system:
- lambda function "instancedetails-docker" is triggered on successful execution of "retrieval-docker"
- queries db, then queries aws api, then inserts on db
- posts metrics
- iam permits:
    - describe_instance_types


### create dataset
script that queries the database to get weekly data of the prices (id_instance, spot_price, price_timestamp) as well as relevant information for the instance_type.
creates files with instance type info by id to be joined on training using pandas or whatever. one file per region.
creates multiple files, one per week per region with price data. also one with all the prices for all the regions for the day

deployed system:
- eventbridge rule "dataset-daily" triggers lambda function "createdataset-docker" every day at 2am
- queries db, then creates files and posts them in s3 bucket "spot-datasets"
- iam permits: (none)


### ec2 + fleet event catcher
deployed on external account that launches spot fleets. objective is to gather info on:
- failed & successful spot fleet launches
- lifecycle of ec2 instances (creation, bootup, termination)
- spot interruption warnings
- spot rebalance recommendation

analysis on:
- capacity available for different instance combos
- bootup startup time
- eviction rates on different lifespans
- correlation between rebalance recc & interruptions


lambda function triggered on ec2 events:
- EC2 Fleet State Change
- EC2 fleet information
- ec2 fleet error
- ec2 instance state change notification
- ec2 spot instance interruption warning
- ec2 spot instance rebalance reccomendation
* maybe could be done better if capture ec2 fleet spot (simplifies code) done because of existing codebase (previously didnt capture ec2 fleet events)

on each execution, curates the event information. includes different info depending on event. on high level:
- fleet information ()
- instance info ()
- fleet instances ()

then uploads json to s3. uses prefixes to classify the event on fleet/instance & stateChange/fleetInfo/fleetError/spotInterruption/rebalanceRecommendation

deployed system:
- eventbridge rule that captures events described before and triggers lambda
- gets info from aws api and lambda event
- pushes info to s3 bucket "urv-spot-events" (name can be modified on template)
- iam permits:
    - put_object
    - describe_instances
    - describe_availability_zones
    - describe_fleets
    - describe_fleet_instances
