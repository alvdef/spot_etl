## Visión General del Sistema
La infraestructura consta de múltiples procesos ETL (Extracción, Transformación y Carga) desplegados en AWS Lambda, diseñados para recolectar y procesar datos de precios y especificaciones de instancias. El sistema mantiene una base de datos PostgreSQL y almacenamiento en S3 para la persistencia de datos. Todos los componentes implementan métricas de CloudWatch para monitoreo y debug.

## Componentes Principales

### 1. Retriever de Precios Spot
**Propósito**: Recolección de precios de instancias spot de AWS.

**Detalles de Implementación**:
- **Trigger**: La regla de EventBridge "retrieval-trigger" ejecuta la función Lambda "retrieval-docker" cada hora a los :10 minutos.
- **Ventana de Recolección de Datos**: Ventana de recuperación mínima de dos horas para garantizar una captura de datos completa.
- **Retención de Datos**: La operacion describe_spot_price_history mantiene el historial de precios de los últimos 90 días.

**Permisos de IAM**:
- describe_spot_price_history
- describe_availability_zones
- describe_regions
- put_metric_data

### 2. Retriever de Precios Bajo Demanda
**Propósito**: Recolección y procesamiento de precios de instancias bajo demanda de AWS.

**Detalles de Implementación**:
- **Trigger**: La regla de EventBridge "ondemand-weekly" ejecuta la función Lambda "ondemand-docker" a las 00:00 los domingos.
- **Procesamiento de Datos**: Filtra los datos de precios en función de criterios específicos:
  - Tipo de Término: OnDemand
  - Familias de Productos: Compute Instance, Compute Instance (bare metal)
  - Sistema Operativo: Valores no NA
  - Estado de Capacidad: Usado
  - Modelo de Licencia: No requiere licencia
  - Software Pre-instalado: NA
  - Tenencia: Compartida
  - Precio: > 0

**Permisos de IAM**:
- describe_availability_zones
- describe_regions
- put_metric_data
- list_price_lists
- get_price_list_file_url

### 3. Retriever de eviction
**Propósito**: Recolección de tasas de eviction en instancias. Usa fuente semi-oficial.

**Detalles de Implementación**:
- **Trigger**: La regla de EventBridge "eviction-daily" ejecuta la función Lambda "eviction-docker" a la 01:00 diariamente.
- **Estructura de Datos**: Organización jerárquica basada en la región.
- **Frecuencia de Actualización**:
  - Tasas de ahorro: Dos veces al día
  - Tasas de desalojo: Diario
- **Red**: Acceso a Internet mediante un Gateway NAT, independiente de la API de AWS.

### 4. Retriever de Detalles de Instancia
**Propósito**: Recuperación y almacenamiento de especificaciones detalladas de instancias.

**Detalles de Implementación**:
- **Trigger**: Se ejecuta si el retriever de precios spot ha terminado con éxito.
- **Puntos de Datos**: Actualmente se recolectan los siguientes atributos:
  - vCPUs
  - RAM
  - Arquitectura
  - Fabricante
- **Extensibilidad**: Compatible con todos los atributos disponibles a través de la API de AWS describe_instance_types.

**Permisos de IAM**:
- describe_instance_types 

### 6. Generador de Datasets
**Propósito**: Consolidación y organización de los datos recolectados para análisis.

**Detalles de Implementación**:
- **Trigger**: La regla de EventBridge "dataset-daily" ejecuta la función Lambda "createdataset-docker" a las 02:00 diariamente.
- **Salida**:
  - Información de los tipos de instancia por región
  - Archivos semanales de precios por región
  - Datos consolidados diarios de precios entre regiones

### 7. Monitor de Eventos EC2 y Fleet
**Propósito**: Recolección y análisis de datos operativos de spot fleet de cuentas externas.

**Detalles de Implementación**:
- **Despliegue**: uso de plantillas de cloudformation para desplegar la infraestructura en la cuenta externa.
- **Monitoreo de Eventos**:
  - Transiciones de estado de fleet
  - Eventos del ciclo de vida de instancias
  - Advertencias de interrupción spot
  - Recomendaciones de rebalanceo

**Objetivos de Análisis**:
- Disponibilidad de capacidad de tipos de instancia
- Latencia de inicialización del sistema
- Patrones de tasas de desalojo en diferentes intervalos de tiempo
- Análisis de correlación entre recomendaciones de rebalanceo y advertencias de interrupción

**Categorías de Eventos**:
1. Relacionados con Fleet:
   - Cambios de estado
   - Actualizaciones de información
   - Condiciones de error
2. Relacionados con Instancias:
   - Transiciones de estado
   - Advertencias de interrupción
   - Recomendaciones de rebalanceo

**Almacenamiento de Datos**:
- Destino: Bucket S3 "urv-spot-events"
- Organización: Sistema de prefijos jerárquico basado en el tipo de evento y la fuente.

**Permisos de IAM**:
- put_object
- describe_instances
- describe_availability_zones
- describe_fleets
- describe_fleet_instances

## Buckets

### c5s87mnoh3
Bucket destinado al experimento de asignación de instancias spot según la cantidad de vCPUs solicitadas.
- **Script:** scripts/experiment/assignment_pools.py
```
{"FleetId": "fleet-47972537-3686-4e0f-ae98-a3a232ce1b80", "Tags": [{"Key": "Date", "Value": "2024-09-30 17:35:37.460485"}, {"Key": "TargetVCPUs", "Value": "100"}, {"Key": "SpotExperiment", "Value": "True"}], "TargetVCPUs": 100, "AllocatedVCPUs": 192, "Instances": [{"InstanceId": null, "InstanceType": "c7i.48xlarge", "AvailabilityZone": null, "VCPUs": 192, "Lifecycle": null}], "Status": "Partial"}
```

### spot-datasets
Bucket para almacenar precios e información de instancias. 
- **Script:** scripts/analysis/create_dataset.py

Incluye tres tipos de archivos:
- **instance_info_{region}.csv:** Contiene la descripción y características del tipo de instancia.
```
id,region,av_zone,instance_type,instance_family,generation,modifiers,size,vcpu,memory,architectures,product_description,on_demand_price
42809,ap-northeast-1,a,r5a.xlarge,r,5,a,1,4,32768.0,['x86_64'],Linux/UNIX,0.274
```
- **prices_{region}_{start_date}_{end_date}.csv:** Registro semanal de precios para una región específica.
```
id_instance,spot_price,price_timestamp
14647,5.5008,2024-11-13 00:00:19+00:00
16367,0.9358,2024-11-13 00:00:33+00:00
```
- **prices_today.csv:** Datos de precios del día anterior para todas las regiones.
```
id_instance,spot_price,price_timestamp
14647,5.5008,2024-11-13 00:00:19+00:00
16367,0.9358,2024-11-13 00:00:33+00:00
```

### test-ec2-fleet-urv
Bucket de pruebas para el capturador de eventos de flotas e instancias spot.
- **Script:** scripts/experiment/lambda_ec2_events.py

```
{"resource": "fleet", "id": "fleet-5f37ad0e-15cd-4b4b-8235-712d47b8d3f7", "account": "REDACTED_AWS_ACCOUNT", "time": "2024-07-17T11:45:09Z", "region": "us-east-1", "event_type": "stateChange", "event_subtype": "active", "info": [{"InstanceId": "i-05ecdb15735f23c9c", "InstanceType": "c5.large", "SpotInstanceRequestId": "sir-cis6xtrk"}, {"InstanceId": "i-034d3a8b2ddbddd10", "InstanceType": "c5.large", "SpotInstanceRequestId": "sir-9b26wpig"}, {"InstanceId": "i-0b5b99c36eedf1872", "InstanceType": "c5.large", "SpotInstanceRequestId": "sir-161yznbk"}, {"InstanceId": "i-0df5fba19c04404ef", "InstanceType": "c5.large", ...
```

### urv-spot-events
Bucket utilizado para almacenar los eventos capturados por la URV.
- **Script:** scripts/experiment/lambda_ec2_events.py

```
{"InstanceId": "i-0ed1c9b36c069116c", "InstanceAction": null, "Timestamp": "2024-11-05T11:13:10.641291", "Event": "instanceStarted", "InstanceType": "c7i.24xlarge", "AvailabilityZone": "us-east-1a", "Tags": {"Name": "ow-spot-invoker", "aws:ec2launchtemplate:version": "1", "aws:ec2:fleet-id": "fleet-5917118c-232e-4c96-a618-2728bdaf22ad", "aws:ec2launchtemplate:id": "lt-00ae29203c3c38ad8"}}
```

### spots-experiment
Bucket destinado al experimento de maximización de instancias por tipo y zona de disponibilidad.
- **Script:** scripts/experiment/test_spot_pool_capacity.py

```
{"FleetId": "fleet-fb2c98ae-f13d-e13e-0632-2e88f30e4a0e", "Tags": [{"Key": "Date", "Value": "2024-04-10 10:01:58.795491"}, {"Key": "InstanceType", "Value": "us-east-1a_c5.xlarge"}, {"Key": "NumSpots", "Value": "200"}, {"Key": "SpotExperiment", "Value": "True"}], "FullfilledCapacity": 200, "NumVCpus": 800, "Timestamp": "2024-04-10T10:02:05.679812", "InstanceIds": ["i-0c70c1fc6112c49cc", "i-019cb919e4909557a", "
```

### eviction-rates
Bucket donde se almacenan temporalmente los archivos de tasas de desalojo antes de su persistencia en la base de datos.
- **Script:** scripts/retrieval/insert_eviction.py

```
{"ap-southeast-4": {"Linux": {"i4i.12xlarge": {"s": 85, "r": 3}, "m6g.16xlarge": {"s": 79, "r"...
```