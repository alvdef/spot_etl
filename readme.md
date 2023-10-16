export PYTHONPATH=/home/alvarodefrancisco/beca/spot

/home/alvarodefrancisco/beca/spot_data

se lanza en ec2, maquina vinculada con instancia rds.

RDS:
- posgres 14.7
- iniciar sesion con las credenciales elegidas, luego: CREATE DATABASE spot;
- crear tabla con sentencia de la carpeta /sql


Para ejecutar:
descargar aws cli v2, iniciar sesion. mirar docs de main.py

variables de entorno:
DB_HOST=spot.((depende de la instancia de bbdd)).us-east-1.rds.amazonaws.com
DB_USER=postgres
DB_PASSWORD=((unacontraseñaguay))
DB_NAME=spot