import os

BROKER = os.getenv("BROKER", "kafka")
if BROKER not in {"kafka", "rabbitmq"}:
    raise ValueError("BROKER must be kafka or rabbitmq")
TOPICS = ("orders", "notifications", "errors")
KAFKA = os.getenv("KAFKA_BOOTSTRAP", "localhost:9093")
AMQP = os.getenv("AMQP_URL", "amqp://guest:guest@localhost/")
