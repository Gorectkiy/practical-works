import asyncio
from contextlib import asynccontextmanager

import aio_pika
from aiokafka import AIOKafkaProducer
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from settings import AMQP, BROKER, KAFKA, TOPICS


class Order(BaseModel):
    order_id: int
    user_id: int
    product: str
    quantity: int = Field(gt=0)


class Notification(BaseModel):
    user_id: int
    message: str


class ErrorEvent(BaseModel):
    service: str
    message: str


@asynccontextmanager
async def lifespan(app):
    if BROKER == "kafka":
        producer = AIOKafkaProducer(bootstrap_servers=KAFKA, enable_idempotence=True)
        await producer.start()
        app.state.send = producer.send_and_wait
        try:
            yield
        finally:
            await producer.stop()
    else:
        async with await aio_pika.connect_robust(AMQP) as connection:
            channel = await connection.channel()
            for topic in TOPICS:
                await channel.declare_queue(topic, durable=True)

            async def send(topic, body):
                message = aio_pika.Message(
                    body, delivery_mode=aio_pika.DeliveryMode.PERSISTENT
                )
                await channel.default_exchange.publish(
                    message, routing_key=topic, timeout=5
                )

            app.state.send = send
            yield


app = FastAPI(title="Producer Service", lifespan=lifespan)


async def publish(topic, data):
    try:
        await asyncio.wait_for(
            app.state.send(topic, data.model_dump_json().encode()), timeout=10
        )
    except Exception as error:
        raise HTTPException(503, "Broker unavailable") from error


@app.post("/orders/")
async def create_order(order: Order):
    await publish("orders", order)
    return {"status": "success", "message": f"Order {order.order_id} sent to {BROKER}"}


@app.post("/notify/")
async def send_notification(notification: Notification):
    await publish("notifications", notification)
    return {
        "status": "success",
        "message": f"Notification sent to user {notification.user_id}",
    }


@app.post("/errors/")
async def send_error(event: ErrorEvent):
    await publish("errors", event)
    return {"status": "success", "message": "Error published"}


@app.get("/health")
async def health():
    return {"status": "healthy"}
