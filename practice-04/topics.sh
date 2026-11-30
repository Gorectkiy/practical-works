#!/bin/sh
set -eu
create_topic() {
    docker compose exec -T kafka kafka-topics --bootstrap-server kafka:29092 \
        --create --if-not-exists --topic "$1" --partitions "$2" --replication-factor 1
}
create_topic orders 3
create_topic notifications 1
create_topic errors 1
docker compose exec -T kafka kafka-topics --bootstrap-server kafka:29092 --list
