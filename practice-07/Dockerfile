FROM python:3.12-alpine
WORKDIR /app
COPY requirements.txt .
ARG PIP_CERT
RUN --mount=type=secret,id=ca,target=/run/build-ca.pem PIP_CERT=${PIP_CERT:-/etc/ssl/certs/ca-certificates.crt} pip install --no-cache-dir -r requirements.txt
COPY --chmod=644 main.py .
USER nobody
EXPOSE 8000
CMD ["python", "-m", "flask", "--app", "main", "run", "--host=0.0.0.0", "--port=8000"]
