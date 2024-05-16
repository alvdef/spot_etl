FROM public.ecr.aws/lambda/python:3.12

COPY scripts ${LAMBDA_TASK_ROOT}/scripts
COPY aws ${LAMBDA_TASK_ROOT}/aws
COPY database ${LAMBDA_TASK_ROOT}/database
COPY models ${LAMBDA_TASK_ROOT}/models
COPY .env.remote ${LAMBDA_TASK_ROOT}/.env

COPY deployment/retrieval/retrieval_requirements.txt ${LAMBDA_TASK_ROOT}
COPY deployment/modules_requirements.txt ${LAMBDA_TASK_ROOT}

# Install the function's dependencies
RUN pip install \
    --target ${LAMBDA_TASK_ROOT} \
        awslambdaric

RUN pip install  \
    --target ${LAMBDA_TASK_ROOT} \
    -r ${LAMBDA_TASK_ROOT}/retrieval_requirements.txt

RUN pip install  \
    --target ${LAMBDA_TASK_ROOT} \
    -r ${LAMBDA_TASK_ROOT}/modules_requirements.txt

# Set the CMD to your handler (could also be done as a parameter override outside of the Dockerfile)
CMD [ "scripts.retrieval.retrieve_spot.lambda_handler" ]