# AWS ETL Infrastructure Documentation

## System Overview
The infrastructure consists of multiple ETL (Extract, Transform, Load) processes deployed on AWS Lambda, designed to collect and process pricing and instance data. The system maintains a PostgreSQL database and S3 storage for data persistence. All components implement CloudWatch metrics for operational monitoring.

## Core Components

### 1. Spot Price Retriever
**Purpose**: Automated collection of AWS spot instance pricing data.

**Implementation Details**:
- **Trigger**: EventBridge rule "retrieval-trigger" executes Lambda function "retrieval-docker" hourly at :10 minutes
- **Data Collection Window**: Minimum two-hour retrieval window to ensure complete data capture
- **Architecture**: Multi-threaded implementation with region-specific collectors
- **Data Retention**: 90-day price history maintenance
- **Network**: Utilizes NAT Gateway for AWS API connectivity

**IAM Permissions**:
- describe_spot_price_history
- describe_availability_zones
- describe_regions
- put_metric_data

### 2. On-Demand Price Retriever
**Purpose**: Collection and processing of AWS on-demand instance pricing.

**Implementation Details**:
- **Trigger**: EventBridge rule "ondemand-weekly" executes Lambda function "ondemand-docker" at 00:00 on Sundays
- **Data Processing**: Filters pricing data based on specific criteria:
  - Term Type: OnDemand
  - Product Families: Compute Instance, Compute Instance (bare metal)
  - Operating System: Non-NA values
  - Capacity Status: Used
  - License Model: No License required
  - Pre-installed Software: NA
  - Tenancy: Shared
  - Price: > 0

**IAM Permissions**:
- describe_availability_zones
- describe_regions
- put_metric_data
- list_price_lists
- get_price_list_file_url

### 3. Eviction Rate Processor
**Purpose**: Collection and analysis of instance savings rates and eviction risks.

**Implementation Details**:
- **Trigger**: EventBridge rule "eviction-daily" executes Lambda function "eviction-docker" at 01:00 daily
- **Data Structure**: Region-based hierarchical organization
- **Update Frequency**:
  - Savings rates: Twice daily
  - Eviction rates: Daily
- **Network**: Internet access via NAT Gateway, independent of AWS API

### 4. Instance Details Collector
**Purpose**: Retrieval and storage of detailed instance specifications.

**Implementation Details**:
- **Trigger**: Executes upon successful completion of spot price retrieval
- **Data Points**: Currently collected attributes:
  - vCPUs
  - RAM
  - Architecture
  - Manufacturer
- **Extensibility**: Compatible with all attributes available through AWS describe_instance_types API

**IAM Permissions**:
- describe_instance_types

### 5. Dataset Generator
**Purpose**: Consolidation and organization of collected data for analysis.

**Implementation Details**:
- **Trigger**: EventBridge rule "dataset-daily" executes Lambda function "createdataset-docker" at 02:00 daily
- **Output**:
  - Region-specific instance type information
  - Weekly regional price data files
  - Daily consolidated cross-region price data

### 6. EC2 and Fleet Event Monitor
**Purpose**: Collection and analysis of spot fleet operational data from external accounts.

**Implementation Details**:
- **Event Monitoring**:
  - Fleet state transitions
  - Instance lifecycle events
  - Spot interruption warnings
  - Rebalance recommendations

**Analysis Objectives**:
- Instance type capacity availability
- System initialization latency
- Eviction rate patterns across different timeframes
- Rebalance recommendation and interruption correlation analysis

**Event Categories**:
1. Fleet-related:
   - State changes
   - Information updates
   - Error conditions
2. Instance-related:
   - State transitions
   - Interruption warnings
   - Rebalance recommendations

**Data Storage**:
- Destination: S3 bucket "urv-spot-events"
- Organization: Hierarchical prefix system based on event type and source

**IAM Permissions**:
- put_object
- describe_instances
- describe_availability_zones
- describe_fleets
- describe_fleet_instances
