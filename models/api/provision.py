from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel


class Region(str, Enum):
    AP_NORTHEAST_1 = "ap-northeast-1"
    AP_NORTHEAST_2 = "ap-northeast-2"
    AP_NORTHEAST_3 = "ap-northeast-3"
    AP_SOUTH_1 = "ap-south-1"
    AP_SOUTHEAST_1 = "ap-southeast-1"
    AP_SOUTHEAST_2 = "ap-southeast-2"
    CA_CENTRAL_1 = "ca-central-1"
    EU_CENTRAL_1 = "eu-central-1"
    EU_NORTH_1 = "eu-north-1"
    EU_WEST_1 = "eu-west-1"
    EU_WEST_2 = "eu-west-2"
    EU_WEST_3 = "eu-west-3"
    SA_EAST_1 = "sa-east-1"
    US_EAST_1 = "us-east-1"
    US_EAST_2 = "us-east-2"
    US_WEST_1 = "us-west-1"
    US_WEST_2 = "us-west-2"


class InstanceArchitecture(str, Enum):
    ARM = "arm"
    X86 = "x86"


class ProductDescription(str, Enum):
    LinuxUNIX = "Linux/UNIX"
    Windows = "Windows"


class ProvisionPlan(BaseModel):
    Region: str
    AvailabilityZone: str
    InstanceType: str
    ProductDescription: str
    RequestedVCpus: int
    RequestedRAM: int
    NumRequiredMachines: int
    SpotPrice: float
    OnDemandPrice: float
    EvictionRisk: int
    VCpusPerUnit: int
    RAMPerUnit: float
    TotalVCpus: int
    TotalRAM: float
    SpotPricePerUnit: float
    OnDemandPricePerUnit: float


class EventType(str, Enum):
    launch = "launch"
    rebalance = "rebalance"
    eviction = "eviction"


class ProvisionInstanceOrderCriteria(str, Enum):
    price_performance = "price_performance"
    total_price = "total_price"
    vcpu_price = "vcpu_price"


class RangeModel(BaseModel):
    Min: int
    Max: Optional[int]


class FloatRangeModel(BaseModel):
    Min: float
    # Max: float


class InstanceRequirements(BaseModel):
    # VCpuCount: Optional[RangeModel] = None
    # MemoryMiB: Optional[RangeModel] = None
    MemoryGiBPerVCpu: Optional[FloatRangeModel] = None
    ExcludedInstanceTypes: Optional[List[str]] = None

    class Config:
        extra = "allow"


class DictInstanceProvision(BaseModel):
    avg_spot_price: float
    price_per_vcpu: float
    performance_ratio: float


class InstanceTypesProvision(BaseModel):
    region: str
    timestamp: datetime
    instance_types: Dict[str, DictInstanceProvision]
