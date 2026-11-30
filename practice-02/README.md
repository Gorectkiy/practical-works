# Практическая работа № 2. Развёртывание GitLab и GitLab Runner на виртуальной машине

## Цель работы

Развернуть собственный GitLab CE, подключить Runner с Docker executor и проверить работу репозитория и CI/CD после отправки изменений по SSH.

## Задание

Подготовить Linux-сервер, установить GitLab и настроить доступ администратора. Создать проект и Runner с тегом `linux`. Отправить начальный коммит, добавить `hello.txt`, запустить пайплайн и создать ветку `feature/update-readme`.

## Ход выполнения работы

Для стенда использован контейнер Ubuntu 22.04.5 LTS в облачной среде. SSH был доступен на локальном порту 12222, веб-интерфейс GitLab — на 18888. Самостоятельная установка гостевой ОС на отдельной ВМ в этом прогоне не выполнялась. Полное обновление гостевой ОС командой `apt upgrade` на стенде не проводилось. В Ubuntu обновлён индекс пакетов, установлены Git, SSH-сервер, curl, сертификаты, Perl, tzdata и Postfix. Проверка по SSH вернула `PRETTY_NAME="Ubuntu 22.04.5 LTS"`.

На отдельной Ubuntu ВМ последовательность установки из методических указаний следующая. Переменные `VM_USER` и `VM_IP` обозначают пользователя и адрес ВМ:

```bash
ssh "$VM_USER@$VM_IP"
# В сессии на ВМ задать VM_IP равным её адресу.
sudo apt update && sudo apt upgrade -y
sudo apt install -y curl openssh-server ca-certificates tzdata perl postfix docker.io
curl -fsSL https://packages.gitlab.com/install/repositories/gitlab/gitlab-ce/script.deb.sh -o /tmp/gitlab-ce.sh
sudo bash /tmp/gitlab-ce.sh
sudo env EXTERNAL_URL="http://$VM_IP" apt install -y gitlab-ce
sudo cat /etc/gitlab/initial_root_password
```

Для Postfix в мастере установки выбирается Internet Site. На проверочном стенде из-за ограничения места файлы GitLab CE 17.11.7 распакованы потоком из официального deb-пакета, службы настроены командой `gitlab-ctl reconfigure`. После входа в веб-интерфейс под `root` временный пароль заменён. В браузере появилось сообщение `Password was successfully updated. Please sign in again.`, после чего выполнен вход с новым паролем.

В GitLab создан пустой проект `root/test-project`. Проект, запись Runner и публичный ключ созданы через API GitLab. В веб-интерфейсе этим действиям соответствуют Create blank project, Settings → CI/CD → Runners → New project runner и Preferences → SSH Keys. В настройках Runner указан тег `linux`. Команда `gitlab-runner register` привязала Runner 17.11.3 по токену аутентификации. Выбран исполнитель `docker` с образом `alpine:latest`. На стенде Runner работал отдельным процессом на хосте с доступом к Docker, а контейнеры заданий подключались к сети GitLab.

Для установки Runner как службы на обычной ВМ используются команды:

```bash
curl -fsSL https://packages.gitlab.com/install/repositories/runner/gitlab-runner/script.deb.sh -o /tmp/gitlab-runner.sh
sudo bash /tmp/gitlab-runner.sh
sudo apt install -y gitlab-runner
sudo gitlab-runner register
sudo gitlab-runner verify
sudo gitlab-runner status
```

Публичная часть ключа Ed25519 добавлена в профиль GitLab. В локальном репозитории сначала создан `README.md` с заголовком `# Test Project`. Затем добавлен [hello.txt](test-project/hello.txt) со строкой `Hello from GitLab!`. Каждый шаг отправлен в `main` отдельным коммитом. В [конфигурации пайплайна](test-project/.gitlab-ci.yml) задание `job1` выполняет на стадии `test` команду `echo "CI/CD is working!"`. Тег задания совпадает с тегом Runner.

Из `main` создана ветка `feature/update-readme`. В [README проекта](test-project/README.md) добавлена строка «Раздел About this project». После push открыт Merge Request № 1 в `main`. Каталог `test-project` содержит файлы ветки с изменённым README. [Git bundle](test-project.bundle) сохраняет обе ветки и историю. Чтобы просмотреть их локально:

```bash
git clone -b main test-project.bundle test-project-history
git -C test-project-history log --oneline --all --graph
git -C test-project-history diff main origin/feature/update-readme
```

## Результаты выполнения

Команда настройки GitLab завершилась сообщением `gitlab Reconfigured!`. Команда `gitlab-ctl status` показала работающие службы, в том числе nginx, PostgreSQL, Redis, Gitaly и Puma. После отправки коммитов команда `git ls-remote --heads origin` вернула:

```text
3cb6a73ab41d2d07f0125752833c048195904fb0  refs/heads/feature/update-readme
14f9d9fd9b449bf6e0019778f33a5c7b515c5f6a  refs/heads/main
```

В проекте отображался Runner № 1 со статусом `online`. Пайплайн № 1 для `main` и № 2 для `feature/update-readme` завершились со статусом `success` (в интерфейсе — Passed). В журнале задания `job1` в обоих случаях присутствует строка `CI/CD is working!`.

![Два успешно завершённых пайплайна проекта](images/pipelines.png)

## Ответы на контрольные вопросы

1. **Какие ресурсы нужны ВМ?** В методичке указано не менее 4 ГБ оперативной памяти и доступ к порту 80 для HTTP. Для SSH обычно нужен порт 22. На диске должно хватать места для пакета, его распаковки, БД и репозиториев. При нехватке памяти установка и запуск служб могут завершиться ошибкой.
2. **Для чего нужен Postfix?** Это почтовый транспорт. Через него GitLab может передавать уведомления, например о Merge Request или восстановлении пароля.
3. **Где хранится временный пароль?** В `/etc/gitlab/initial_root_password`. По истечении 24 часов файл удаляется при следующем запуске перенастройки GitLab. Для дальнейшего входа задаётся свой пароль.
4. **Что делает GitLab Runner?** Получает задания от координатора GitLab, готовит среду, исполняет скрипты и передаёт серверу журнал и результат.
5. **Чем различаются Docker и Shell executor?** Docker executor запускает задание в контейнере с выбранным образом. Shell executor выполняет команды на машине Runner от имени его системного пользователя и использует установленные там программы.
6. **Как добавить ключ?** Создать пару командой `ssh-keygen -t ed25519`, скопировать содержимое файла с окончанием `.pub` и добавить его в SSH Keys в профиле. Закрытый ключ хранится на клиенте. Проверить подключение командой `ssh -T git@адрес-сервера`.
7. **Как проверить Runner?** На машине Runner команда `gitlab-runner verify` проверяет связь зарегистрированного исполнителя с GitLab. При установке службой `gitlab-runner status` показывает состояние службы. В проекте проверяют статус online, а запуск задания с нужным тегом подтверждает работу executor.
8. **Где посмотреть историю пайплайнов?** В проекте открыть Build → Pipelines (в прежних версиях CI/CD → Pipelines). Из пайплайна можно перейти к заданию и его журналу.

## Вывод

В собственном GitLab создан проект, проверены SSH-доступ и обе удалённые ветки. Docker Runner выполнил задание в каждом из двух пайплайнов. Изменение README оформлено отдельным Merge Request.
