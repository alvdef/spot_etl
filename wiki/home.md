# Introduction to the problem
Amazon EC2 provides scalable compute capacity in the cloud. Spot Instances in EC2 represent unused AWS capacity offered at lower prices. However, AWS can reclaim these instances with short notice when demand rises, a process known as eviction.

Spot Instance pricing is influenced by several factors beyond basic supply and demand. First, the available capacity in a given Availability Zone plays a big role—if an instance type has low demand in a region but high availability, prices might drop. Second, AWS optimizes prices using its internal algorithms, which account for factors like how much capacity they need to reserve for On-Demand instances. Instance types with higher demand or less available capacity will see higher spot prices, while surplus capacity can lead to lower prices. Lastly, AWS might factor in specific regional constraints or workload patterns, making price prediction tricky.


# Aim of the project 
This repository addresses the challenge of managing Spot Instance volatility by retrieving historical pricing data from the AWS API for analysis. The goal is to develop provisioning strategies that account for factors such as eviction rates, spot price fluctuations, and other relevant variables, allowing for more informed resource allocation.

In collaboration with organizations using Spot Instances, we are collecting data on successful and failed fleet requests, as well as instance lifecycles, to assess the availability of Spot capacity across AWS regions, Availability Zones, and instance types.


# High level elements

## Scripts
can be runned as a script on ec2 with flags to specify time, also lambda handler that also posts metrics on cloudwatch. apart from that, always saves metadata on db too.
all these require internet connection and database connection, so must be deployed on nat gateway subnet.
- spot retriever: cron job retrieves spot prices from api hourly
- on demand retriever: cron job retrieves ondemand prices
- eviction rates: gets daily eviction risk from semi official aws source
- instance details: if new spot instance is retrieved gets its details (arch, cpus, etc)
* each one has metrics getting data on the gotten and inserted elements, as well as regions gotten

## Forecasting model
- script that uploads weekly datasets to s3
- model that forecasts future prices for instances


## API
rest api to query:
- historical prices
- future prices
- provision plans
- other relevant information

necesary to log in, atm admin must activate account when signup
jwt token process (refresh etc)
tried login with google, didnt make sense (interface for users, not servers) & complicated the situation
aarch:
api gateway -> lambda -> mangum + fastapi

# Implementation elements
- database: postgres 16 db
- scripts described above
- ec2 events script: deployed in collaborator environment to get details of launched spot pools & description of ec2 lifecycle
- other scripts for: graph generation on pdf, experiments for study of eviction rates and other aspects of spot instances lifecycle (bootup time, rebalance recommendation)

- deployment scrips to deploy scripts on lambda using docker images.
- api using fastapi prepared to run on aws lambda environment
* on future update cloudformation template to deploy whole system. now its using rds instance for db, lambda on vpc with nat gateway to retrieve data from the internet, bastion host to access db from outside network, s3 buckets for: dataset hosting, spot/ec2 events, 


(it=instance type, az= availability zone, pd=product description)

## schemas
- instance combo is a (region, availability zone, instance type, product description) pair. spot prices can vary depending on av zone, different from on demand prices that have the same one on every av zone for the region. id'd in the db by id_instance
- each instance combo has associated also info on num of vcpus, ram, aarch... also extracts info from instance type name (modifiers, size...)
- spot price: (id, id_instance, spot_price, price_timestamp) each inserted price has an individual id, a fk with the instance combo, and info for the price and timestamp
* as spot price is the core info of the system, even though on demand prices are one per (region, instance type, product description), varying depending on pre installed sfw, each instance combo has a on demand price associated (not important info maybe)


## spot retriever
if not specified date, gets latest insertion on db and performs query from that point on. always gets two hours at least.
each region is queried on a different thread. history available for the last 90 days


deployed system: 
- eventbridge to run a lamdba each hour
- gets prices from two hours (prices dont update inmediatly, so if its 3, it gets the first prices of 2 and the prices left from 1).
- posts metrics on cloudwatch
- iam permits:
    - describe_spot_price_history
    - describe_availability_zones
    - describe_regions
    - put_metric_data


## on demand retriever
gets csv with pricing for instances. the csv contains prices for reservations, pre installed sfw and others. we select prices with:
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
- eventbridge to run lambda once each week
- gets on demand pricing list, upserts all prices found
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
not historic data, savings rate updated twice a day, eviction rate updated once per day. (TODO: repetir experimento para sacar a que hora cambia cada una)

deployed system:
- eventbridge to run lambda once per day
- gets json, stores in dict and inserts the risk for each combo
- posts metrics
- iam permits: (none)


## insert instance details
queries db for instance types with no details, if no instances does nothing. else gets details from amazon. 
now we get vcpus, ram, archs, manufacturer, but can get all the details that aws offers on the describe_instance_types (poner link a doc), must add cols on postgres table.

deployed system:
- lambda that runs when spot retriever finishes on success
- queries db, then queries aws api, then inserts on db
- posts metrics
- iam permits:
    - describe_instance_types


## ec2 + fleet event catcher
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
- pushes info to s3
- iam permits:
    - put_object
    - describe_instances
    - describe_availability_zones
    - describe_fleets
    - describe_fleet_instances

## create dataset
script that queries the database to get weekly data of the prices (id_instance, spot_price, price_timestamp) as well as relevant information for the instance_type.
creates files with instance type info by id to be joined on training using pandas or whatever. one file per region.
creates multiple files, one per week per region with price data


## benchmarks
queries api from sparecores and gets data for benchmarks. inserts the stress_ng benchmark data for single and multicore to the instance_details for each instance.
https://sparecores.com/article/cloud-compute-performance-benchmarks

queries benchmarks for null values in the db, then inserts for single and multi

deployed system:
- runs (daily/weekly)
- gets info from internet
- accesses db
- needs nat gateway 
- iam permits:


# database
entity relation & relational schema
schemas
api
system

logs

indexes (brin on timestamps)
partitions
views & mat views
cronjobs & partman

python interfaces: (not best code, lerned how to do it while dev so not best practices)
async/sync
singleton for db connections
