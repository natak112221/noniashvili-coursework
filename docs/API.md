# REST API
Все закрытые маршруты используют cookie-сессию и JSON. Логин: `POST /api/login`, выход: `POST /api/logout`.

| Метод | Путь | Назначение | Права |
|---|---|---|---|
| POST | /api/login | Вход `{username,password}` | Гость |
| POST | /api/logout | Выход | Любой |
| GET | /api/me | Сведения о текущем пользователе | Авторизован |
| GET | /api/dashboard | Счётчики задач и клиентов | Авторизован |
| GET | /api/tasks?status=new&q=... | Список/поиск/фильтрация задач | Авторизован |
| POST | /api/tasks | Создание задачи `{title,description,status,priority,client_id,due_date}` | Авторизован |
| PATCH | /api/tasks/{id} | Частичное редактирование задачи | Авторизован |
| DELETE | /api/tasks/{id} | Удаление задачи | Администратор |
| GET | /api/clients | Список клиентов | Авторизован |
| POST | /api/clients | Добавление клиента `{name,email,phone}` | Авторизован |
| DELETE | /api/clients/{id} | Удаление клиента | Администратор |
| GET | /api/exchange-rates | Курсы USD/EUR/CNY из стороннего API | Авторизован |

Коды: 200 — успешно; 201 — создано; 400 — некорректные данные; 401 — не авторизован; 403 — недостаточно прав; 404 — не найдено; 503 — внешний API недоступен.

Пример:
```http
POST /api/tasks
Content-Type: application/json
Cookie: session=...

{"title":"Связаться с клиентом","status":"new","priority":"medium"}
```
```json
{"id": 3}
```

Параметр `page` задаёт номер страницы (от 1), ответ списка задач содержит `items`, `page` и `has_next`. Параметр `q` ищет подстроку без учёта регистра. Запросы POST, PATCH и DELETE требуют `Content-Type: application/json`. Для выхода отправьте `{}`.
