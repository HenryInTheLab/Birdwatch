FROM public.ecr.aws/lambda/python:3.13

COPY requirements.txt ${LAMBDA_TASK_ROOT}

# RUN dnf install -y \
#     libXext \
#     libSM

RUN pip install -r requirements.txt
RUN pip install roboflow --no-deps
RUN pip install ultralytics --no-deps
RUN pip install supervision --no-deps
RUN pip install torch torchvision --extra-index-url https://download.pytorch.org/whl/cpu
RUN pip install tqdm --no-deps
RUN pip install pyyaml --no-deps
RUN pip install defusedxml --no-deps
RUN pip install scipy --no-deps

COPY src/* ${LAMBDA_TASK_ROOT}

CMD [ "main.lambda_handler" ]