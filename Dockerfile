FROM python:3.12-slim
WORKDIR /app
COPY . /app
RUN pip install --no-cache-dir .
ENTRYPOINT ["python", "-m", "nbrain_gs1_mena.mcp_server"]
