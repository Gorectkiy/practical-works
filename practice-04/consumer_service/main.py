import asyncio
import json
from contextlib import AsyncExitStack, asynccontextmanager

import aio_pika
from aiokafka import AIOKafkaConsumer
from fastapi import FastAPI, HTTPException

from settings import AMQP, BROKER, KAFKA, TOPICS

received = {topic: [] for topic in TOPICS}


async def process(topic, body):
    event = json.loads(body)
    await asyncio.sleep(1)
    received[topic].append(event)


async def consume_kafka(topic, consumer):
    while True:
        batch = await consumer.getmany(timeout_ms=500, max_records=32)
        tasks = [
            asyncio.create_task(process(topic, record.value))
            for records in batch.values()
            for record in records
        ]
        if tasks:
            await asyncio.gather(*tasks)
            await consumer.commit()


def handler(topic):
    async def consume(message):
        async with message.process(requeue=True):
            await process(topic, message.body)

    return consume


@asynccontextmanager
async def lifespan(app):
    async with AsyncExitStack() as stack:
        tasks = []
        if BROKER == "kafka":
            for topic in TOPICS:
                consumer = AIOKafkaConsumer(
                    topic,
                    bootstrap_servers=KAFKA,
                    group_id=f"{topic}-group",
                    enable_auto_commit=False,
                    auto_offset_reset="earliest",
                )
                await consumer.start()
                stack.push_async_callback(consumer.stop)
                tasks.append(asyncio.create_task(consume_kafka(topic, consumer)))
        else:
            connection = await aio_pika.connect_robust(AMQP)
            stack.push_async_callback(connection.close)
            channel = await connection.channel()
            await channel.set_qos(prefetch_count=32)
            for topic in TOPICS:
                queue = await channel.declare_queue(topic, durable=True)
                await queue.consume(handler(topic))
        app.state.tasks = tasks
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)


app = FastAPI(title="Consumer Service", lifespan=lifespan)


def result(topic):
    return {topic: received[topic], "count": len(received[topic])}


@app.get("/orders/")
async def orders():
    return result("orders")


@app.get("/notifications/")
async def notifications():
    return result("notifications")


@app.get("/errors/")
async def errors():
    return result("errors")


@app.get("/health")
async def health():
    if any(task.done() for task in app.state.tasks):
        raise HTTPException(503, "Consumer stopped")
    return {"status": "healthy"}
