FROM python:3.14-slim

WORKDIR /app

# CPU-only PyTorch first: the default wheels bundle CUDA and are several GB larger.
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.12.0 torchaudio==2.11.0
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py *.json ./

# The model that splits a mix into stems (320 MB). It is stored here so that the running worker downloads nothing.
RUN python -c "import torchaudio; torchaudio.pipelines.HDEMUCS_HIGH_MUSDB.get_model()"

# Trained weights are not in Git; docker-compose.yml mounts AI/ai-worker/weights here.
VOLUME /app/weights

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
