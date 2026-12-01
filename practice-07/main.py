from socket import gethostname

from flask import Flask

app = Flask(__name__)


@app.get("/")
def index():
    return {"message": "Hello from Kubernetes!", "hostname": gethostname()}
