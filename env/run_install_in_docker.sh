#!/bin/bash

# Build and run the Docker container
docker run -it --rm --entrypoint /bin/bash -v "$PWD":/var/task public.ecr.aws/lambda/python:3.11 -c "yum install -y zip && /var/task/env/install_zip_dependencies.sh"