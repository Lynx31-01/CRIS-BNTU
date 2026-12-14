# Развёртывание CRIS БНТУ на Windows-ПК (PostgreSQL + waitress + Caddy)

Инструкция для сервера «на своём ПК» под Windows 10/11.

## 1. Установка PostgreSQL

При установке (Postgres Pro или обычный PostgreSQL):

- задайте и **запишите пароль** суперпользователя `postgres`;
- порт оставьте `5432`;
- установите pgAdmin (графическая консоль) — идёт в комплекте.

База по умолчанию слушает только `localhost` — это правильно, менять не нужно.

## 2. Создание базы и пользователя

Откройте pgAdmin → Servers → PostgreSQL → правой кнопкой **Query Tool**
(или `psql -U postgres`) и выполните:

```sql
CREATE USER cris WITH PASSWORD 'СЛОЖНЫЙ_ПАРОЛЬ';
CREATE DATABASE cris OWNER cris;
```

Проверить подключение можно в pgAdmin: база `cris` должна открыться без ошибок.

## 3. Проект на сервере

1. Установите [Python 3.12](https://www.python.org/downloads/) (галочка
   **Add python.exe to PATH** при установке) и [Git](https://git-scm.com/download/win).
2. В PowerShell:

```powershell
cd C:\
git clone https://github.com/Lynx31-01/CRIS-BNTU.git
cd CRIS-BNTU
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt waitress
```

## 4. Конфигурация

Создайте файл `.env` в корне проекта:

```
DATABASE_URL=postgresql+psycopg2://cris:СЛОЖНЫЙ_ПАРОЛЬ@localhost:5432/cris
SECRET_KEY=длинная_случайная_строка
OPENALEX_INSTITUTION_ID=I45812101
OPENALEX_MAILTO=ваш.email@bntu.by
SCOPUS_API_KEY=ваш_ключ_scopus
SCOPUS_AFFIL_QUERY=Belarusian National Technical University
```

Случайный SECRET_KEY можно сгенерировать так:
`python -c "import secrets; print(secrets.token_hex(32))"`

## 5. Первый запуск и проверка

```powershell
waitress-serve --host 0.0.0.0 --port 8000 run:app
```

Откройте в браузере `http://127.0.0.1:8000` — должен появиться дашборд
(пока пустой). Таблицы в PostgreSQL создадутся автоматически при первом старте.

## 6. Наполнение базы

В другом окне PowerShell (с активированным venv):

```powershell
python scripts/import_cli.py openalex --from 2000
python scripts/import_cli.py scopus --from 2000
```

Первый импорт полной истории (~9-10 тыс. работ) займёт 15-30 минут,
прогресс виден на странице «Импорт данных» после завершения.

## 7. Доступ сотрудников: порт, роутер, домен, HTTPS

1. **Файрвол Windows**: Правило для входящих подключений → порт TCP 8000
   (или 80/443, если используете Caddy из шага 8).
2. **Роутер**: пробросьте внешний порт (80/443) на IP вашего ПК, порт 8000.
   Если IP у провайдера динамический — настройте DDNS (у многих роутеров
   есть встроенный, например No-IP/DuckDNS).
3. **Домен**: A-запись домена → ваш внешний IP.
4. **HTTPS (обязательно)**: проще всего [Caddy](https://caddyserver.com/download) —
   один exe-файл, сертификаты Let's Encrypt получает сам. Файл `Caddyfile`:

```
cris.ваш-домен.by {
    reverse_proxy 127.0.0.1:8000
}
```

Запуск: `caddy run` в папке с Caddyfile.

## 8. Автозапуск и бэкапы

**Автозапуск** — Планировщик заданий Windows: триггер «При запуске системы»,
действие — запуск `run_server.bat`:

```bat
cd /d C:\CRIS-BNTU
call .venv\Scripts\activate
waitress-serve --host 0.0.0.0 --port 8000 run:app
```

(галочка «Выполнять вне зависимости от входа пользователя»).

**Бэкап базы** — раз в сутки по расписанию:

```powershell
& "C:\Program Files\PostgreSQL\19\bin\pg_dump.exe" -U cris -F c cris > C:\backups\cris_%DATE%.dump
```

Восстановление: `pg_restore -U cris -d cris backup.dump`.

## 9. Безопасность

- Пароль БД — длинный и уникальный; порт 5432 **не открывать** наружу.
- `.env` не публикуется в git (уже в `.gitignore`).
- ПК-сервер должен иметь обновляемую систему; в идеале — отдельная учётка
  Windows без прав администратора для сервера.
- Когда добавим авторизацию в приложение, включите её до публичного доступа.
