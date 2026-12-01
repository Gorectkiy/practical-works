import json
import random
from datetime import datetime, timezone
from fastapi import FastAPI, Response
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST

app = FastAPI()
requests = Counter("app_requests", "HTTP requests", ["route", "status"])


@app.middleware("http")
async def observe(request, call_next):
    response = await call_next(request)
    route = getattr(request.scope.get("route"), "path", "unknown")
    requests.labels(route, str(response.status_code)).inc()
    print(json.dumps(dict(time=datetime.now(timezone.utc).isoformat(), route=route,
          level="ERROR" if response.status_code >= 500 else "INFO", status=response.status_code)), flush=True)
    return response


@app.get("/")
@app.get("/health")
def health():
    return {"status":"ok"}


@app.get("/cpu")
def cpu():
    return {"result":sum(i*i for i in range(100000))}


@app.get("/crash")
def crash():
    return Response(status_code=500 if random.random()<0.3 else 200)


@app.get("/metrics")
def metrics():
    return Response(generate_latest(),media_type=CONTENT_TYPE_LATEST)
