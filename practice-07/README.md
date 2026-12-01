# Практическая работа № 7. Развёртывание приложения в Kubernetes

## Цель работы

Упаковать веб-приложение в Docker-образ и предоставить к нему доступ через Service в локальном кластере Minikube.

## Задание

Создать приложение на Python, собрать образ `app:0.1`, запустить Minikube и загрузить образ в кластер. Описать отдельный Pod, Deployment с двумя репликами и Service. Проверить состояние объектов и запросить приложение по HTTP.

## Ход выполнения работы

В [main.py](main.py) реализован маршрут `GET /`. Он возвращает приветствие и имя контейнера. В Kubernetes это имя позволяет определить Pod, обработавший запрос. Версия Flask закреплена в [requirements.txt](requirements.txt).

[Dockerfile](Dockerfile) устанавливает зависимости и запускает приложение от пользователя `nobody`. Сервер слушает порт 8000 на всех интерфейсах контейнера. Команда сборки из каталога работы:

```bash
docker build -t app:0.1 .
```

Для локального кластера выбран вариант с загрузкой образа напрямую в Minikube. Во всех манифестах контейнеров указано `imagePullPolicy: Never`. Команды для запуска стенда:

```bash
minikube start --driver=docker
minikube image load app:0.1
kubectl apply -f pod.yaml
kubectl wait --for=condition=Ready pod/app-single --timeout=120s
kubectl apply -f deployment.yaml
kubectl rollout status deployment/app --timeout=120s
kubectl apply -f service.yaml
kubectl get pods,svc
kubectl get endpointslices -l kubernetes.io/service-name=app
minikube service app --url
```

[Отдельный Pod](pod.yaml) запускает один экземпляр приложения. [Deployment](deployment.yaml) через ReplicaSet поддерживает две реплики с меткой `app: web`. Если удалить одну из них, контроллер создаст замену. Проба готовности проверяет ответ маршрута `/`.

[Service](service.yaml) типа NodePort принимает трафик на выделенном порту узла и направляет его на порт 8000 готовых реплик. Селектор Service совпадает с меткой шаблона Deployment. У отдельного Pod другая метка, поэтому он исключён из маршрутизации. Для HTTP-проверки нужно открыть URL из вывода последней команды. Если Minikube поддерживает доступ через туннель, терминал с этой командой должен оставаться открытым.

## Результаты выполнения

Docker собрал образ `app:0.1`. При сборке в облачной среде сертификат сетевого прокси передан через секрет BuildKit. Фрагмент вывода:

```text
writing image sha256:b638fa2af3a93f84656da26d8ed9811888493a15d5ea35b96e1c346a8f628d52 done
naming to docker.io/library/app:0.1 done
```

Контейнер запущен с пробросом порта `127.0.0.1:18708:8000`. Ответ на `curl -fsS http://127.0.0.1:18708/`:


```json
{"hostname":"7a9651136c6c","message":"Hello from Kubernetes!"}
```

Три манифеста прошли проверку по строгим JSON-схемам Kubernetes 1.32.0.

Minikube завершил создание узла с ошибкой GUEST_PROVISION: Docker не смог смонтировать /lib/modules. Поэтому загрузка образа в кластер, запуск реплик и HTTP через Service остались непроверенными.

## Вывод

В Docker приложение ответило по HTTP. Подготовлены Pod, Deployment на две реплики и NodePort Service. Проверка маршрутизации в кластере требует работающего Minikube.
