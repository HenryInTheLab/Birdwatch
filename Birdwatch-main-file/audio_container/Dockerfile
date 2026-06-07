# using aws runtime base image
FROM public.ecr.aws/lambda/python:3.12

# Install system dependencies for audio processing
RUN dnf update -y && \
    dnf install -y \
        gcc \
        gcc-c++ \
        make \
        cmake \
        pkgconfig \
        libsndfile-devel \
        python3-devel \
        openblas-devel \
        lapack-devel \
    && dnf clean all \
    && rm -rf /var/cache/dnf

# setting lambda root working dir
WORKDIR ${LAMBDA_TASK_ROOT}

# Copy requirements to working dir
COPY requirements.txt .


# Install everything need for lambda and birdnet analyzer
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt && \
    pip cache purge

# Copy the BirdNET analyzer source code
COPY birdnet_analyzer/ ./birdnet_analyzer/

# Copy the lambda function
COPY lambda_function.py .

# Setting ENV var
ENV PYTHONPATH="${LAMBDA_TASK_ROOT}:${PYTHONPATH:-}" \
    TF_CPP_MIN_LOG_LEVEL=3 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Set the Lambda handler
CMD ["lambda_function.lambda_handler"]