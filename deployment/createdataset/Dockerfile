FROM public.ecr.aws/lambda/python:3.12

ARG IMAGE="createdataset"

COPY scripts ${LAMBDA_TASK_ROOT}/scripts
COPY aws ${LAMBDA_TASK_ROOT}/aws
COPY database ${LAMBDA_TASK_ROOT}/database
COPY models ${LAMBDA_TASK_ROOT}/models
COPY .env.remote ${LAMBDA_TASK_ROOT}/.env
COPY config.yaml ${LAMBDA_TASK_ROOT}/config.yaml

COPY deployment/${IMAGE}/${IMAGE}_requirements.txt ${LAMBDA_TASK_ROOT}
COPY deployment/modules_requirements.txt ${LAMBDA_TASK_ROOT}

RUN pip install --target ${LAMBDA_TASK_ROOT} -r ${LAMBDA_TASK_ROOT}/${IMAGE}_requirements.txt
RUN pip install --target ${LAMBDA_TASK_ROOT} -r ${LAMBDA_TASK_ROOT}/modules_requirements.txt

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

CMD [ "scripts.analysis.create_dataset.lambda_handler" ]
