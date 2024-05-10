# !/bin/bash
# REQUIREMENTS: jq, docker, aws-cli
set -e

function test_function() {
    local SERVICE=$1
    local ENTRYPOINT=$2

    # Check if there's a container running on port 9000
    local CONTAINER_ID=$(docker ps -q --filter "publish=9000")
    
    if [ ! -z "$CONTAINER_ID" ]; then
        echo "Stopping container on port 9000"
        docker stop $CONTAINER_ID
    fi

    docker-compose -f deployment/docker-compose.yml up -d $SERVICE
    sleep 2
    curl -X POST "http://localhost:9000/2015-03-31/functions/function/invocations"  \
        -H "Content-Type: application/json" -d @deployment/$SERVICE/test_payload.json > response.json
    
    local statusCode=$(jq -r '.statusCode' response.json)

    if [ "$statusCode" -eq 200 ]; then
        echo "Status code is 200. OK."
    else
        echo "Status code is not 200, it's $statusCode"
        exit 1
    fi
}

cd "$(dirname "$0")/.."
pwd
SERVICE=$1

if [ -z "$SERVICE" ]; then
    echo "Please provide a service name."
    exit 1
fi
if [ "$SERVICE" != "api" ] && [ "$SERVICE" != "retrieval" ] && [ "$SERVICE" != "ondemand" ] && [ "$SERVICE" != "retrieval" ]; then
    echo "Invalid service name. Please provide either 'api' or 'retrieval'."
    exit 1
fi

echo "Building and deploying $SERVICE service..."
docker-compose -f deployment/docker-compose.yml build $SERVICE

echo "Testing $SERVICE service..."
if [ "$SERVICE" = "api" ]; then
    ENTRYPOINT="main.handler"
    test_function $SERVICE $ENTRYPOINT

elif [ "$SERVICE" = "retrieval" ]; then
    ENTRYPOINT="scripts.retrieval.retrieve_spot.lambda_handler"
    test_function $SERVICE $ENTRYPOINT
else
    echo "Invalid service name. Please provide either 'api' or 'retrieval'."
    exit 1
fi

exit 0

echo "Pushing $IMAGE image to ECR..."
if ! aws ecr get-login-password --region us-east-1 --profile unizar | docker login --username AWS --password-stdin REDACTED_AWS_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com; then
    aws sso login --profile unizar
    aws ecr get-login-password --region us-east-1 --profile unizar | docker login --username AWS --password-stdin REDACTED_AWS_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com
fi
docker push REDACTED_AWS_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/$IMAGE:latest

aws lambda get-function --profile unizar --function-name $IMAGE-docker >/dev/null 2>&1
if [ $? -ne 0 ]; then
    aws lambda create-function \
      --profile unizar \
      --function-name $IMAGE-docker \
      --package-type Image \
      --code ImageUri=REDACTED_AWS_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/$IMAGE:latest \
      --timeout 30 \
      --memory-size 128 \
      --logging-config LogFormat=json,LogGroupName=/aws/lambda/$IMAGE-docker \
      --role arn:aws:iam::REDACTED_AWS_ACCOUNT:role/lambda-role
else
    aws lambda update-function-code \
      --profile unizar \
      --function-name $IMAGE-docker \
      --image-uri REDACTED_AWS_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/$IMAGE:latest
fi
