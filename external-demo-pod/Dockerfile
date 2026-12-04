# The image the customer builds and deploys with their own pipeline (EXTERNAL.md). The IS never
# builds or runs it: it forwards https://<is>/api/plugins/external-demo-pod/... to this app.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    IS_PLUGIN_ID=external-demo-pod \
    IS_PLUGIN_BASE_PATH=/api/plugins/external-demo-pod \
    IS_IDENTITY_REQUIRED=1

WORKDIR /srv
COPY service/requirements.txt service/requirements.txt
RUN pip install --no-cache-dir -r service/requirements.txt
COPY service/ service/

# IS_APP_IDENTITY_KEY comes from the cluster (a Secret), never from the image.
USER 10001
EXPOSE 8000
CMD ["uvicorn", "main:app", "--app-dir", "service", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
