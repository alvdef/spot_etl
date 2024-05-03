# !/bin/bash
# REQUIREMENTS: jq, docker, aws-cli
set -e

cd "$(dirname "$0")/.."
IMAGE=$1

if [ -z "$IMAGE" ]; then
    echo "Please provide an image name."
    exit 1
fi
if [ "$IMAGE" != "api" ] && [ "$IMAGE" != "retrieval" ]; then
    echo "Invalid image name. Please provide either 'api' or 'retrieval'."
    exit 1
fi

echo "Building and deploying $IMAGE image..."
docker build --platform linux/arm64 -t $IMAGE -f deployment/$IMAGE/Dockerfile .
docker tag $IMAGE:latest REDACTED_AWS_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/$IMAGE:latest


echo "Testing $IMAGE image..."
if [ "$IMAGE" = "api" ]; then
    ENTRYPOINT="main.handler"
    docker run --platform linux/arm64 -d -v ~/.aws-lambda-rie/aws-lambda -p 9000:8080 \
        --entrypoint /usr/local/bin/aws-lambda-rie \
        $IMAGE:latest /usr/local/bin/python -m awslambdaric $ENTRYPOINT
    sleep 3
    curl -X POST "http://localhost:9000/2015-03-31/functions/function/invocations"  \
        -H "Content-Type: application/json" -d @deployment/$IMAGE/test_payload.json > response.json
    
    statusCode=$(jq -r '.statusCode' response.json)

    if [ "$statusCode" -eq 200 ]; then
        echo "Status code is 200. OK."
    else
        echo "Status code is not 200, it's $statusCode"
        exit 1
    fi

elif [ "$IMAGE" = "retrieval" ]; then
    echo "Retrieval image does not have a test."
else
    echo "Invalid image name. Please provide either 'api' or 'retrieval'."
    exit 1
fi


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
