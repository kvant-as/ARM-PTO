# CRUD-сайт на Flask + PostgreSQL (AJAX)

Веб-приложение с **двумя связанными таблицами** и полностью **асинхронным
(AJAX/fetch) обменом данными**: страницы рендерятся один раз, все операции
чтения/записи выполняются через JSON API без перезагрузки.

## Структура проекта

```
├── app.py               # Flask: модели, валидация, JSON API
├── requirements.txt     # зависимости
├── static/
│   └── app.js           # AJAX-хелперы (fetch), уведомления, кэш отделов
└── templates/
    ├── base.html        # общий шаблон (Bootstrap 5)
    ├── index.html       # две таблицы + модальные формы (всё через AJAX)
    └── view.html        # карточка сотрудника (загружается через AJAX)
```

## Установка и запуск

1. Установите и запустите PostgreSQL (например, через Docker):
   ```bash
   docker run -d --name pg -e POSTGRES_USER=test_admin \
     -e POSTGRES_PASSWORD=1234 -e POSTGRES_DB=Test_Database -p 5432:5432 postgres:16
   ```
2. `pip install -r requirements.txt` (драйвер — psycopg 3)
3. Настройте подключение (по умолчанию
   `postgresql://test_admin:1234@localhost:5432/Test_Database`):
   ```bash
   export DATABASE_URL="postgresql://user:password@host:5432/dbname"
   ```
4. `python app.py` — таблицы `employees` и `departments` создаются в PostgreSQL
   автоматически (`db.create_all()`). Если база недоступна, приложение не падает,
   а отвечает понятной ошибкой 503.
5. Откройте **http://127.0.0.1:5000**

> SQL генерируется для диалекта PostgreSQL: `SERIAL`--id, `NUMERIC(12,2)`,
> `UNIQUE`/`FOREIGN KEY`-ограничения; поиск использует нативный `ILIKE`.

## Модель данных

* `Employee` (таблица `employees`): имя, должность, e-mail (уникальный),
  телефон, зарплата, дата приёма, примечание, **department_id (FK)**.
* `Department` (таблица `departments`, вторая, связанная): название (уникальное),
  описание. Связь «один-ко-многим» с сотрудниками; при удалении отдела
  сотрудники каскадно удаляются (`cascade="all, delete-orphan"`).

## Интерфейс

* **Таблица сотрудников** — загружается через `GET /api/employees`, живой поиск
  (`?q=`), добавление/редактирование в модальной форме. В форме поле «Отдел» —
  **выпадающий список**, наполняемый данными из таблицы `departments`.
* **Таблица отделов** — справочник: данные можно **пополнять, редактировать и
  удалять** прямо на странице (модальная форма); после изменения выпадающие
  списки и обе таблицы обновляются без перезагрузки.

## JSON API

| Метод | URL | Описание |
|-------|-----|----------|
| GET | `/api/employees?q=...` | Список сотрудников (поиск по имени/должности/e-mail) |
| GET | `/api/employees/<id>` | Один сотрудник |
| POST | `/api/employees` | Создать (form-data) |
| PUT | `/api/employees/<id>` | Обновить |
| DELETE | `/api/employees/<id>` | Удалить |
| GET | `/api/departments` | Список отделов (+ количество сотрудников) |
| POST | `/api/departments` | Создать отдел |
| PUT | `/api/departments/<id>` | Обновить отдел |
| DELETE | `/api/departments/<id>` | Удалить отдел |

Ошибки валидации возвращаются как `{"errors": [...]}` с кодом 400 и выводятся
на клиенте bootstrap-алертами.
