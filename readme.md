# EC2 SPOT MARKET ANALYZER

## Summary
Codebase that retreives prices from the ec2 spot price history from Amazon Web Services, stores it in PostgreSQL and permorms analysis on the prices related to frequency, quantity and the on-demand price. 


## Installation:
Get a permanent key on AWS IAM. Use [this article](https://docs.aws.amazon.com/es_es/cli/latest/userguide/cli-authentication-user.html#cli-authentication-user-get) from the official documentation to guide you through the process.
Once you obtain the credentials, fill the Dockerfile.example file, remove the ".example" and run the container.


## Running the app
The interaction with the system will be done preferably using the REST API interface. The documentation will be located on the "/docs" path.

To start the api use the command `PYTHONPATH=$(pwd):$(pwd)/api uvicorn api.main:app --host 0.0.0.0 --port 8000`