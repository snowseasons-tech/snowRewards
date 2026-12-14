FROM python:3.13-slim-bookworm
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt .
RUN python -m pip install --no-cache-dir --only-binary=:all: -r requirements.txt
COPY app/ .
RUN chmod -R a+rX /app
USER 10001:10001
ENTRYPOINT ["python","runtime.py"]
CMD ["serve"]
