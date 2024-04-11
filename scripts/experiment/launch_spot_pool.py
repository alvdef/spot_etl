from datetime import datetime
import re
import sys
import time
from aws import AWSActionExecutor, AWSInfoRetriever, UnfulfillableCapacityError, InsufficientInstanceCapacityError
import json
from uuid import uuid4 as uuid

from aws.exceptions import InvalidParameterValueError, MaxQuotaError

INSTANCE_FILTER = {
    "ArchitectureTypes": ["x86_64"],
    "VirtualizationTypes": ["hvm", "paravirtual"],
    "InstanceRequirements": {
        "VCpuCount": { "Min": 4, "Max": 96 },
        "MemoryMiB": { "Min": 0 },
        "AllowedInstanceTypes": ["c5*", "c6*", "c7*"],
    }
}
OS_FILTER = [
    "Linux/UNIX",
]
INSTANCE_MODS = ['n', 'd']
SECONDS_EXPERIMENT = 3600
MAX_SPOTS = 200
REDUCE_NUM_SPOTS = 10
BUCKET_NAME = "spots-experiment"
MAX_VCPUS = 1200

def custom_sort_key(instance_type):
    # Define a dictionary to specify the order of terms
    term_order = {"micro": 0, "nano": 1, "small": 2, "medium": 3, "large": 4, "xlarge": 5}
    
    # Split the instance type into components
    match = re.match(r'^([a-z]+)(\d+)([a-z]+)?\.(\d+)?([a-z]+)?$', instance_type)
    if match:
        family = match.group(1)
        family_order = ord(family[0])  # Get the ASCII value of the first letter of the family
        
        # Sort by the first number after the family
        number_after_family = int(match.group(2))
        
        # Sort by letters after the number to the dot
        letters_after_number = match.group(3) if match.group(3) else ""
        letters_after_number_order = ord(letters_after_number[0]) if letters_after_number else 0
        
        # Sort by the first numbers before the first letter
        first_numbers = int(match.group(4)) if match.group(4) else 0
        
        # Sort by terms (micro, nano, small, etc.)
        term = match.group(5) if match.group(5) else ""
        term_order_value = term_order.get(term, float('inf'))  # Use float('inf') if term is not in the dictionary
    
        # return (family_order, number_after_family, letters_after_number_order, first_numbers, term_order_value) # FIRST INSTANCE TYPE, THEN SIZE
        return (family_order, first_numbers, term_order_value, number_after_family, letters_after_number_order) # FIRST SIZE, THEN INSTANCE TYPE
    
    # Return a default value if the instance type doesn't match the expected format
    return (float('inf'), float('inf'), float('inf'), float('inf'), float('inf'))


def launch_pool(region: str, instance_type: list = None, availability_zone: list = None):
    pool_executor = AWSActionExecutor(region=region)
    num_spots = MAX_SPOTS
    while True:
        # if successful: return pool_info
        try:
            pool_info = pool_executor.create_spot_fleet(availability_zone, instance_type, num_spots)
            fleetId = pool_info["FleetId"]
            print(f"SUCCESS: Launched spot fleet ({availability_zone} - {instance_type}) -> {num_spots} instances. (id: {fleetId})")
            return pool_info

        # if not available capacity for the instance type: none
        except (UnfulfillableCapacityError, InsufficientInstanceCapacityError) as e:
            print(f"Could not launch ({availability_zone} - {instance_type}) -> {num_spots} instances. Reducing number.")
            if num_spots > 10:                
                num_spots -= REDUCE_NUM_SPOTS
            elif num_spots > 1:
                num_spots -= 1
            else:
                print(f"ERROR not available capacity for ({availability_zone} - {instance_type}).", file=sys.stderr)
                return None
        except InvalidParameterValueError as e:
            # if availability_zone not supported raises this
            print(f"ERROR invalid parameters: {e}", file=sys.stderr)
            return None
                
        # if unsolvable error: false
        except MaxQuotaError as e: 
            # a veces da error y no da cpus que se pueden lanzar. para evitar que no se lance nunca y se quede esperando
            # guardamos registro de vcpus lanzados y si hay disponibles en un rango pasaremos a la siguiente iteracion
            print(f"ERROR Maxed available vCPU for account: {e}", file=sys.stderr)
            return False
        except Exception as e:
            print(f"ERROR creating fleet: {e}", file=sys.stderr)
            return False
        

def upload_s3(pool_info: dict):
    s3_executor = AWSActionExecutor(region="us-east-1")
    try:
        id_unico = pool_info["FleetId"]
        s3_executor.upload_file(
            BUCKET_NAME,
            f"fleetLaunch/{id_unico}.json",
            json.dumps(pool_info),
        )
        return id_unico

    except Exception as e:
        print(f"ERROR uploading to s3: {e}", file=sys.stderr)
        return False

def manage_launch(availability_zones, instance_types):
    num_running_vcpus = 1160
    failed_instances = []
    # para cada instancia y zona de disponibilidad lanzamos un spot fleet
    for it in instance_types:
        for az in availability_zones:
            if it == "c5.xlarge" or (it == "c5a.xlarge" and az == "us-east-1a"): 
                print(f"SKIPPING {it} {az}")
                continue
            # repeat guarda si se ha lanzado el maximo de vcpus. mientras sea True seguira intentando lanzar, si el fallout no es por falta de vcpus se sigue con la siguiente iteracion
            repeat = True
            while repeat:
                repeat = False
                res = launch_pool("us-east-1", it, az)
                # si se ha lanzado correctamente recibimos un diccionario con metadatos
                if res:
                    num_running_vcpus += res["NumVCpus"]
                    id_unico = upload_s3(res)
                    if id_unico:
                        print(f"SUCCESS ({az} - {it}) uploaded to s3. (id file: {id_unico})")
                    else:
                        print(res)
                        
                # si no se ha podido lanzar por falta de capacidad devuelve None y seguimos con la siguiente iteracion
                                    
                # si no se ha podido lanzar por falta de vcpus en nuestra cuenta u otro motivo:
                #   - si estamos el numero de vcpus en el rango de parar el experimento, se para 1 hora
                #   - si no se sigue con la siguiente iteracion (previene errores de que una instancia no este en esa zona)
                elif res is False:
                    print(f"ERROR Could not launch any spot fleet for {az} and {it}. Used vcpus {num_running_vcpus} - LIMIT {MAX_VCPUS}.")
                    # esta en el rango de parar experimento
                    if num_running_vcpus < MAX_VCPUS and num_running_vcpus > MAX_VCPUS - 500:
                        repeat = True
                        print(f"WARNING: [{datetime.now().isoformat()}] Runned out of vCPUs. Sleeping for 1 hour.")
                        time.sleep(SECONDS_EXPERIMENT)
                        num_running_vcpus = 0
                    # aun no esta en el rango de parar
                    else:
                        failed_instances.append((it, az))
    return failed_instances

def main():
    aws_info = AWSInfoRetriever(region="us-east-1", instance_types_filter=INSTANCE_FILTER, product_description=OS_FILTER)
    availability_zones = aws_info.availability_zones
    
    # filtra las instancias que tienen algun modificador como d(isk) o n(etwork)
    instance_types = [instance_type for instance_type in aws_info.instance_types if not any(letter in instance_type for letter in INSTANCE_MODS)]
    # ordenamos las instancias por el criterio elegido
    instance_types = sorted(instance_types, key=custom_sort_key)
    print(f"TOT {len(instance_types)}: {instance_types}")
    
    # lista donde se guardaran las instancias que no se han podido lanzar 
    failed_instances = []
    while True:
        failed_instances = manage_launch(availability_zones, instance_types)
        print(f"FAILED INSTANCES: {failed_instances}")

        azs = [failed[1] for failed in failed_instances]
        its = [failed[0] for failed in failed_instances]
        failedx2 = manage_launch(azs, its)
        
        print(f"SECOND TIME FAILED: {failedx2}")
                            

if __name__ == "__main__":
    main()
