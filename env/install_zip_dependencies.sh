#!/bin/bash

# Define the root directory of your project
DEP_DIR="./python/lib/python3.11/site-packages/"

# Create a directory for the resulting zip files
mkdir -p lambda_uploads

# Function to handle the installation and zipping process
handle_dependencies() {
  requirements_file=$1
  zip_file=$2
  include_custom_packages=$3

  # Create a temporary directory for the dependencies
  dir=python/lib/python3.11/site-packages/
  mkdir -p $dir

  # Install the pip dependencies into the temp folder
    # --platform manylinux2014_x86_64 \
    # --implementation cp \
    # --python-version 3.11 \
  pip install \
    --only-binary=:all: \
    --target ./$dir \
    -r ${requirements_file}

  # Remove unnecessary folders
  find ./$dir -name "*.dist-info" -exec rm -r {} +

  # If include_custom_packages is true, copy the custom packages into the /python/lib/python3.11/site-packages/ folder
  if [ "$include_custom_packages" = true ]; then
    cp -r log data_collection database api_tasks ./$dir
  fi

  # Zip the dependencies
  zip -r ${zip_file} ./python

  # Move the zip file into the lambda_uploads directory
  mv ${zip_file} lambda_uploads/

  # Clean up the temporary and python directories
  rm -rf ./temp ./python
}

handle_dependencies "env/mix_requirements.txt" "dependencies.zip" true

# Change the current working directory to 'api'
cd api
zip -r ../api.zip .
mv ../api.zip ../lambda_uploads/
