# ER-диаграмма
```mermaid
erDiagram
    USERS {
        INTEGER id PK
        TEXT username UK
        TEXT password_hash
        TEXT role
    }
    CLIENTS {
        INTEGER id PK
        TEXT name
        TEXT email
        TEXT phone
        TEXT created_at
    }
    TASKS {
        INTEGER id PK
        TEXT title
        TEXT description
        TEXT status
        TEXT priority
        INTEGER client_id FK
        TEXT due_date
        TEXT created_at
    }
    CLIENTS o|--o{ TASKS : "связан с"
```
Реляционная схема приведена к 3НФ: клиентские данные вынесены из задач, атрибуты атомарны, неключевые поля зависят от ключа. В таблице пользователей роль хранится в поле CHECK, так как учебный прототип предполагает только две роли.
