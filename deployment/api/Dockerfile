ARG FUNCTION_DIR="/function"

FROM python:3.12 as base-build
ARG FUNCTION_DIR
RUN mkdir -p ${FUNCTION_DIR}

COPY aws ${FUNCTION_DIR}/aws
COPY database ${FUNCTION_DIR}/database
COPY models ${FUNCTION_DIR}/models
COPY .env.remote ${FUNCTION_DIR}/.env
COPY deployment/modules_requirements.txt ${FUNCTION_DIR}

RUN pip install --target ${FUNCTION_DIR} -r ${FUNCTION_DIR}/modules_requirements.txt

FROM base-build as api-build
ARG FUNCTION_DIR

COPY api ${FUNCTION_DIR}
COPY deployment/api/api_requirements.txt ${FUNCTION_DIR}

RUN pip install --target ${FUNCTION_DIR} awslambdaric
RUN pip install --target ${FUNCTION_DIR} -r ${FUNCTION_DIR}/api_requirements.txt

RUN apt-get update && apt-get install -y curl
RUN curl -Lo /usr/local/bin/aws-lambda-rie https://github.com/aws/aws-lambda-runtime-interface-emulator/releases/latest/download/aws-lambda-rie
RUN chmod +x /usr/local/bin/aws-lambda-rie

FROM python:3.12-slim
ARG FUNCTION_DIR
WORKDIR ${FUNCTION_DIR}

COPY --from=api-build ${FUNCTION_DIR} ${FUNCTION_DIR}
COPY --from=api-build /usr/local/bin/aws-lambda-rie /usr/local/bin/aws-lambda-rie

ENTRYPOINT [ "/usr/local/bin/python", "-m", "awslambdaric" ]
CMD [ "main.handler" ]