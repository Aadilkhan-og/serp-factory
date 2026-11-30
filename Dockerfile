FROM python:3.12-slim
WORKDIR /app
COPY factory.py server.py entrypoint.py /app/
RUN useradd --create-home --uid 10001 factory && mkdir -p /data
ENV PYTHONUNBUFFERED=1 FACTORY_DB=/data/factory.db
CMD ["python", "entrypoint.py"]
