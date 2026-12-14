# Развёртывание CRIS БНТУ на Windows-ПК (Supabase + waitress + Caddy)

Инструкция для сервера «на своём ПК» под Windows 10/11.

## 1. База данных — Supabase (ничего устанавливать не нужно)

Создайте проект на https://supabase.com и получите строку подключения
по инструкции [docs/SUPABASE.md](SUPABASE.md). В итоге в `.env` проекта
появится `DATABASE_URL=postgresql+psycopg://...` — локальный SQL не требуется.

## 2. Проект на сервере

1. Установите свежий [Python](https://www.python.org/downloads/) (3.12 или
   новее, подойдёт и 3.15; галочка **Add python.exe to PATH**) и
   [Git](https://git-scm.com/download/win).
2. В PowerShell:

```powershell
cd C:\
git clone https://github.com/Lynx31-01/CRIS-BNTU.git
cd CRIS-BNTU
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

## 3. Конфигурация

Создайте файл `.env` в корне проекта:

```
DATABASE_URL=postgresql+psycopg://postgres.<id_проекта>:ВАШ_ПАРОЛЬ@aws-0-eu-central-1.pooler.supabase.com:5432/postgres?sslmode=require
SECRET_KEY=длинная_случайная_строка
OPENALEX_INSTITUTION_ID=I45812101
OPENALEX_MAILTO=ваш.email@bntu.by
SCOPUS_API_KEY=ваш_ключ_scopus
SCOPUS_AFFIL_QUERY=Belarusian National Technical University
```

`DATABASE_URL` берётся из Supabase (docs/SUPABASE.md). Случайный SECRET_KEY
можно сгенерировать так:
`python -c "import secrets; print(secrets.token_hex(32))"`

## 4. Первый запуск и проверка

```powershell
waitress-serve --host 0.0.0.0 --port 8000 run:app
```

Откройте в браузере `http://127.0.0.1:8000` — должен появиться дашборд
(пока пустой). Таблицы в PostgreSQL создадутся автоматически при первом старте.

## 5. Наполнение базы

В другом окне PowerShell (с активированным venv):

```powershell
python scripts/import_cli.py openalex --from 2000
python scripts/import_cli.py scopus --from 2000
```

Первый импорт полной истории (~9-10 тыс. работ) займёт 15-30 минут,
прогресс виден на странице «Импорт данных» после завершения.

## 6. Доступ сотрудников: порт, роутер, домен, HTTPS

1. **Файрвол Windows**: Правило для входящих подключений → порт TCP 8000
   (или 80/443, если используете Caddy из этого раздела).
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

## 7. Автозапуск и бэкапы

**Автозапуск** — Планировщик заданий Windows: триггер «При запуске системы»,
действие — запуск `run_server.bat`:

```bat
cd /d C:\CRIS-BNTU
call .venv\Scripts\activate
waitress-serve --host 0.0.0.0 --port 8000 run:app
```

(галочка «Выполнять вне зависимости от входа пользователя»).

**Бэкап базы** — Supabase хранит данные в облаке, но на бесплатном тарифе
автоматических бэкапов нет, поэтому раз в неделю выгружайте CSV-отчёты
из приложения (Отчёты → Скачать CSV) либо делайте дамп:

```powershell
pg_dump "postgresql://postgres.<id_проекта>:ВАШ_ПАРОЛЬ@aws-0-eu-central-1.pooler.supabase.com:5432/postgres" -F c -f cris_backup.dump
```

## 8. Безопасность

- Пароль БД Supabase — длинный и уникальный; он живёт только в `.env`.
- `.env` не публикуется в git (уже в `.gitignore`).
- ПК-сервер должен иметь обновляемую систему; в идеале — отдельная учётка
  Windows без прав администратора для сервера.
- Когда добавим авторизацию в приложение, включите её до публичного доступа.
