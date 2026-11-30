FROM python:3.12-slim
WORKDIR /app
COPY factory.py server.py /app/
RUN useradd --create-home factory
USER factory
ENV PYTHONUNBUFFERED=1 FACTORY_DB=/data/factory.db
CMD ["python","factory.py","serve"]
