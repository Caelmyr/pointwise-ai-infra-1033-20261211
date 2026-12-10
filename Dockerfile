FROM python:3.11-slim
WORKDIR /pass
COPY . .
ENV PYTHONPATH=/pass/src PYTHONDONTWRITEBYTECODE=1
CMD ["python3", "-m", "passwatch", "serve", "--host", "0.0.0.0"]
