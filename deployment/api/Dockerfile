# USES CUSTOM IMAGE BECAUSE AWS ONES DONT SUPPORT ASYNC
ARG LAMBDA_TASK_ROOT="/function"
FROM python:3.12 as build-image

ARG IMAGE="api"
ARG LAMBDA_TASK_ROOT
RUN mkdir -p ${LAMBDA_TASK_ROOT}

RUN apt-get update && apt-get install -y curl

COPY api ${LAMBDA_TASK_ROOT}
COPY aws ${LAMBDA_TASK_ROOT}/aws
COPY database ${LAMBDA_TASK_ROOT}/database
COPY models ${LAMBDA_TASK_ROOT}/models
COPY .env.remote ${LAMBDA_TASK_ROOT}/.env

COPY deployment/${IMAGE}/${IMAGE}_requirements.txt ${LAMBDA_TASK_ROOT}
COPY deployment/modules_requirements.txt ${LAMBDA_TASK_ROOT}

RUN pip install --target ${LAMBDA_TASK_ROOT} awslambdaric
RUN pip install --target ${LAMBDA_TASK_ROOT} -r ${LAMBDA_TASK_ROOT}/${IMAGE}_requirements.txt
RUN pip install --target ${LAMBDA_TASK_ROOT} -r ${LAMBDA_TASK_ROOT}/modules_requirements.txt

RUN curl -Lo /usr/local/bin/aws-lambda-rie https://github.com/aws/aws-lambda-runtime-interface-emulator/releases/latest/download/aws-lambda-rie \
    && chmod +x /usr/local/bin/aws-lambda-rie

FROM python:3.12-slim

ARG LAMBDA_TASK_ROOT
WORKDIR ${LAMBDA_TASK_ROOT}

COPY --from=build-image ${LAMBDA_TASK_ROOT} ${LAMBDA_TASK_ROOT}
COPY --from=build-image /usr/local/bin/aws-lambda-rie /usr/local/bin/aws-lambda-rie

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

ENTRYPOINT [ "/usr/local/bin/python", "-m", "awslambdaric" ]
CMD [ "main.handler" ]
