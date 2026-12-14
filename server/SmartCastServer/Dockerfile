FROM python:3.12-slim
RUN pip install --no-cache-dir aiohttp==3.14.3
WORKDIR /app
COPY server.py .
CMD ["python","-B","server.py"]
