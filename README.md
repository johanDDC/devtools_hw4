# LLM Memory Service

Сервис извлечения и хранения памяти о пользователе для чатовой LLM.

Из переданного диалога сервис (путём похода в OpenRouter) факты о пользователе и сохраняет в PostgreSQL. Пользователь может получить список фактов после авторизации.

## Устройство сервиса

Маршруты находятся в `app/routes.py`, схемы Pydantic — в `app/schemas.py`, основная логика — в `app/services.py`, а работа с базой данных и ORM-модель — в `app/db.py` и `app/models.py`.

Например, при запросе `POST /forward`:

1. FastAPI проверяет тело запроса по схеме `ForwardRequest`. Зависимость `Depends(current_user)` из `app/auth.py` проверяет JWT и возвращает id пользователя, а `Depends(get_session)` из `app/db.py` предоставляет сессию базы данных.
2. Маршрут передаёт эти данные в `extract_and_save_facts` из `app/services.py`. Функция передаёт сообщения и время начала диалога в Jinja-шаблон, отправляет промпт в OpenRouter и проверяет ответ по схеме `ExtractedFacts`.
3. Функция `save_facts` из `app/db.py` сохраняет факты в PostgreSQL одной транзакцией с помощью SQLAlchemy и модели `Fact`. Маршрут возвращает результат по схеме `FactsResponse`.

## Настройка

Для запуска требуется API-ключ [OpenRouter](https://openrouter.ai/keys). Используется (бесплатная) модель `nvidia/nemotron-3.5-super-vl:free`, локальные веса скачивать не требуется. Шаблон извлечения фактов находится в `resources/extract_facts.jinja`.

Создайте файл `.env` исползуя шаблон `.env.example`. укажите ключ OpenRouter и заполните `JWT_SECRET`:

```bash
python -c 'import secrets; print(secrets.token_hex(32))'
```

## Запуск

Запустите контейнеры из корня репозитория.

```bash
docker compose up -d --build
docker compose ps
curl -sS -i http://localhost:8000/info
```

Дождитесь ответа HTTP 200 от `/info`. Для новой пустой базы примените миграции.

```bash
docker compose exec api alembic upgrade head
```

Docker Compose запускает FastAPI на порту 8000 и PostgreSQL. Alembic создаёт схему базы данных. Данные хранятся в именованном томе `pgdata` и сохраняются после перезапуска контейнеров.

Документация API и интерактивный Swagger UI доступны по адресу [http://localhost:8000/docs](http://localhost:8000/docs).

### Существующая база до Alembic

Если база создана предыдущей версией сервиса, после запуска и проверки готовности контейнеров проверьте её схему.

```bash
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "\d+ facts"'
```
Ожидается примерно такой ответ:

|  Column   |            Type             | 
|-----------|-----------------------------|
| id        | integer                     |
| user_id   | integer                     |
| text      | text                        |
| timestamp | timestamp without time zone |

Если схема совпадает и миграции Alembic ещё не применялись, отметьте начальную ревизию и примените последующие миграции.

```bash
docker compose exec api alembic stamp 20261224_0001
docker compose exec api alembic upgrade head
```

При отличиях сначала приведите схему к ожидаемой, сохранив данные.

## Начальные данные

Файл `resources/facts.json` с исходными фактами прилагается. При отсутствии файла его можно создать со следующими демонстрационными данными.

```json
[
  {
    "id": 1,
    "text": "Пользователь празднует Новый год",
    "timestamp": "2026-12-31 23:59:59"
  }
]
```

Чтобы загрузить стартовый набор фактов, выполните команду (от корня проекта)

```bash
docker compose run --rm --no-deps -v "$PWD/resources/facts.json:/tmp/facts.json:ro" api python -m app.seed /tmp/facts.json
```

Начальные факты привязываются к пользователю с `user_id = 1`. Для работы API загрузка начальных фактов необязательна.

## Примеры запросов

### Описание сервиса

```bash
curl -sS http://localhost:8000/info
```

Ожидаемый ответ (HTTP 200).

```json
{"description":"Сервис извлечения и хранения памяти о пользователе для чатовой LLM."}
```

### Авторизация

```bash
curl -sS -X POST http://localhost:8000/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"demo","password":"demo_password"}'
```

Ожидаемый ответ (HTTP 200).

```json
{"access_token":"<jwt>","token_type":"bearer"}
```

Токен живёт 2 минуты, скопируйте его для следующих команд.

### Извлечение фактов из диалога

```bash
curl -sS -X POST http://localhost:8000/forward \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{
    "timestamp":"2026-12-12 10:00:00",
    "messages":[
      {"role":"user","content":"Курить люблю. Просто жесть как люблю курить. Курил бы и курил. Курил бы 24 часа в сутки. Не могу жить без сигарет."},
      {"role":"assistant","content":"О как!"}
    ]
  }'
```
Может потребоваться подождать ответа, всё же это бесплатная модель, и на неё есть нагрузка. Пример успешного ответа (точный текст зависит от ответа модели):

```json
{
  "facts": [
    {
      "id": 2,
      "text": "Пользователь любит курить",
      "timestamp": "2026-12-12 10:00:00"
    }
  ]
}
```

### Получение сохранённых фактов

```bash
curl -sS http://localhost:8000/facts \
  -H "Authorization: Bearer $TOKEN"
```

Пример ответа (HTTP 200) после загрузки демонстрационных данных и извлечения нового факта.

```json
{
  "facts": [
    {
      "id": 1,
      "text": "Пользователь празднует Новый год",
      "timestamp": "2026-12-31 23:59:59"
    },
    {
      "id": 2,
      "text": "Пользователь любит курить",
      "timestamp": "2026-12-12 10:00:00"
    }
  ]
}
```

`/forward` и `/facts` возвращают HTTP 401 при отсутствующем, недействительном или просроченном токене.

## Перезапуск

```bash
docker compose down
docker compose up -d
```

После повторной авторизации `GET /facts` возвращает сохранённые до перезапуска записи.

## Тесты

Тесты применяют миграции Alembic к отдельной базе, используют синтетические данные и подменяют ответ OpenRouter. Для запуска необходимы Docker и uv.
Следующая команда поднимает отдельную тестовую базу PostgreSQL на порту 55432:

```bash
docker run --rm -d --name memory-test-db -e POSTGRES_USER=memory_test -e POSTGRES_PASSWORD=memory_test -e POSTGRES_DB=memory_test -p 127.0.0.1:55432:5432 postgres:16
docker exec memory-test-db pg_isready -h 127.0.0.1 -U memory_test -d memory_test
```

Из корня проекта запустите тесты с Python 3.12 и группой зависимостей `dev`.

```bash
uv run --python 3.12 --group dev python -m pytest -q tests/test_api.py
```

После завершения остановите тестовую базу.

```bash
docker stop memory-test-db
```
