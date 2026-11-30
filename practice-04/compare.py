"""Сравнение времени появления заказа в двух работающих Consumer-сервисах."""

import argparse
import statistics
import time

import httpx


def measure(client, producer, consumer):
    times = []
    for attempt in range(6):
        order = {
            "order_id": time.time_ns() // 1000,
            "user_id": 100,
            "product": "Laptop",
            "quantity": 1,
        }
        start = time.perf_counter()
        client.post(f"{producer}/orders/", json=order).raise_for_status()
        while True:
            result = client.get(f"{consumer}/orders/").raise_for_status().json()
            if order in result["orders"]:
                break
            if time.perf_counter() - start > 10:
                raise TimeoutError(f"Заказ {order['order_id']} не получен")
            time.sleep(0.01)
        if attempt:
            times.append(round(1000 * (time.perf_counter() - start), 1))
    return times


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--kafka", nargs=2, metavar=("PRODUCER", "CONSUMER"), required=True
    )
    parser.add_argument(
        "--rabbitmq", nargs=2, metavar=("PRODUCER", "CONSUMER"), required=True
    )
    args = parser.parse_args()
    with httpx.Client(timeout=12) as client:
        for broker, urls in [("Kafka", args.kafka), ("RabbitMQ", args.rabbitmq)]:
            times = measure(client, *urls)
            print(f"{broker}: {times} мс, медиана {statistics.median(times)} мс")
