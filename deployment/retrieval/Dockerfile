# Define custom function directory
ARG FUNCTION_DIR="/function"

FROM python:3.12 as build-image

# Include global arg in this stage of the build
ARG FUNCTION_DIR

# Install curl
RUN apt-get update && apt-get install -y curl

# Copy function code
RUN mkdir -p ${FUNCTION_DIR}

COPY scripts ${FUNCTION_DIR}/scripts
COPY aws ${FUNCTION_DIR}/aws
COPY database ${FUNCTION_DIR}/database
COPY .env ${FUNCTION_DIR}/.env

COPY deployment/retrieval/retrieval_requirements.txt ${FUNCTION_DIR}
COPY deployment/modules_requirements.txt ${FUNCTION_DIR}

# Install the function's dependencies
RUN pip install \
    --target ${FUNCTION_DIR} \
        awslambdaric

RUN pip install  \
    --target ${FUNCTION_DIR} \
    -r ${FUNCTION_DIR}/retrieval_requirements.txt

RUN pip install  \
    --target ${FUNCTION_DIR} \
    -r ${FUNCTION_DIR}/modules_requirements.txt

# Download the RIE
RUN curl -Lo /usr/local/bin/aws-lambda-rie https://github.com/aws/aws-lambda-runtime-interface-emulator/releases/latest/download/aws-lambda-rie \
    && chmod +x /usr/local/bin/aws-lambda-rie


# Use a slim version of the base Python image to reduce the final image size
FROM python:3.12-slim

# Include global arg in this stage of the build
ARG FUNCTION_DIR
# Set working directory to function root directory
WORKDIR ${FUNCTION_DIR}

# Copy in the built dependencies
COPY --from=build-image ${FUNCTION_DIR} ${FUNCTION_DIR}

# Copy aws-lambda-rie from build-image
COPY --from=build-image /usr/local/bin/aws-lambda-rie /usr/local/bin/aws-lambda-rie

# Set runtime interface client as default command for the container runtime
ENTRYPOINT [ "/usr/local/bin/python", "-m", "awslambdaric" ]
# Pass the name of the function handler as an argument to the runtime
CMD [ "scripts.retrieval.retrieve_spot.lambda_handler" ]