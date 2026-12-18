# Локальный запуск CRIS БНТУ на Windows + PostgreSQL

Эта инструкция рассчитана на один ПК: PostgreSQL установлен на компьютере, Flask-приложение запускается на нём же, а интерфейс открывается по адресу http://127.0.0.1:8000.

> В CRIS пока нет полноценной авторизации и ролей. Поэтому приложение намеренно ограничено локальным компьютером. Не пробрасывайте порт на роутере и не включайте удалённый доступ до реализации аутентификации, авторизации и HTTPS.

## 1. Убедиться, что PostgreSQL запущен

1. Нажмите Win + R, введите services.msc.
2. Найдите службу PostgreSQL (имя обычно содержит версию, например postgresql-x64-16).
3. Состояние должно быть «Выполняется». Если служба остановлена — запустите её.
4. Откройте pgAdmin 4 и подключитесь к локальному серверу:
   - Host: 127.0.0.1
   - Port: 5432
   - Maintenance database: postgres
   - Username: пользователь, созданный при установке PostgreSQL (часто postgres).

Если pgAdmin не установлен, установите его вместе с PostgreSQL или используйте psql.

## 2. Создать отдельного пользователя и базу CRIS

В pgAdmin откройте Query Tool на базе postgres и выполните:

    CREATE ROLE cris LOGIN PASSWORD 'ЗАМЕНИТЕ_НА_СВОЙ_СЛОЖНЫЙ_ПАРОЛЬ';

Затем в отдельном Query Tool на базе postgres выполните:

    CREATE DATABASE cris OWNER cris ENCODING 'UTF8';

Команду CREATE DATABASE выполняйте отдельно, не внутри транзакции. Если роль или база уже существуют, не создавайте дубликаты: проверьте их в pgAdmin и используйте существующие объекты.

Проверьте подключение новой роли:
- Host: 127.0.0.1
- Port: 5432
- Maintenance database: cris
- Username: cris
- Password: пароль, установленный выше.

## 3. Скачать проект и установить Python-зависимости

Установите Python 3.12 или новее и Git. В PowerShell выполните:

    cd C:\
    git clone https://github.com/Lynx31-01/CRIS-BNTU.git
    cd CRIS-BNTU
    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    pip install -r requirements.txt

Если PowerShell запрещает запуск Activate.ps1, разрешите его только в текущем окне:

    Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
    .\.venv\Scripts\Activate.ps1

После закрытия окна PowerShell это разрешение сбросится.

## 4. Настроить .env

Скопируйте шаблон:

    Copy-Item .env.example .env

Откройте файл .env в редакторе и заполните минимум:

    DATABASE_URL=postgresql+psycopg://cris:ВАШ_ПАРОЛЬ@127.0.0.1:5432/cris
    SECRET_KEY=ДЛИННАЯ_СЛУЧАЙНАЯ_СТРОКА
    CRIS_ALLOW_REMOTE_ACCESS=false

    OPENALEX_INSTITUTION_ID=I45812101
        OPENALEX_API_KEY=

    SCOPUS_API_KEY=
    SCOPUS_INST_TOKEN=
    SCOPUS_AFFIL_ID=
    SCOPUS_AFFIL_QUERY=Belarusian National Technical University

Сгенерировать SECRET_KEY можно командой:

    python -c "import secrets; print(secrets.token_hex(32))"

Скопируйте результат в .env. Если пароль PostgreSQL содержит символы @, :, /, #, ? или %, их нужно URL-кодировать в DATABASE_URL; проще для первого локального запуска задать длинный пароль из букв и цифр.

Ключи Scopus и OpenAlex можно добавить позднее. Не вставляйте их в исходники Python, README, Issues или коммиты Git.

## 5. Создать структуру базы через миграции

**Новая пустая база:**

    python -m flask --app run:app db upgrade

Убедитесь, что команда завершилась без ошибок. В pgAdmin в базе cris появятся таблицы authors, publications, author_publication, import_runs, publication_source_records и служебная таблица alembic_version.

**Важное отличие для существующей базы из старой версии CRIS:** если в PostgreSQL уже есть таблицы authors, publications, author_publication, import_runs, не запускайте db upgrade сразу. Сначала сделайте резервную копию. Затем отметьте старую структуру как базовую версию и примените новую миграцию:

    python -m flask --app run:app db stamp 0001_initial
    python -m flask --app run:app db upgrade

Команда stamp не переносит и не меняет данные — она только сообщает Alembic, что базовые таблицы уже существуют. Используйте её только если структура действительно соответствует старой модели CRIS. Если не уверены, сначала покажите структуру таблиц специалисту или создайте отдельную тестовую базу.

## 6. Запустить приложение

В активированном виртуальном окружении:

    waitress-serve --host 127.0.0.1 --port 8000 run:app

Откройте в браузере:
- Интерфейс: http://127.0.0.1:8000
- Проверка БД: http://127.0.0.1:8000/health

На странице /health должен отображаться статус ok и database: connected.

Остановить сервер можно сочетанием Ctrl + C в окне PowerShell.

## 7. Проверить приложение до настоящего импорта

В новом окне PowerShell перейдите в каталог проекта, активируйте окружение и выполните:

    pytest -q

Тесты используют временную SQLite-базу и тестовые записи. Это намеренно: автоматические проверки не должны менять рабочую базу PostgreSQL и не требуют обращения к Scopus или OpenAlex.

Затем в pgAdmin откройте Query Tool на базе cris и проверьте количество записей:

    SELECT COUNT(*) AS publications_count FROM publications;
    SELECT COUNT(*) AS authors_count FROM authors;
    SELECT COUNT(*) AS source_records_count FROM publication_source_records;
    SELECT * FROM import_runs ORDER BY started_at DESC LIMIT 10;

На пустой базе счётчики будут равны нулю — это нормально.

## 8. Сделать первый импорт

Сначала проверьте OpenAlex на небольшом диапазоне, например 2024–2025, через страницу «Импорт данных». После завершения:

1. Откройте «Публикации» и проверьте названия, годы, DOI и авторов.
2. Откройте «Авторы» и проверьте ORCID и внешние идентификаторы.
3. В pgAdmin выполните:

       SELECT source, COUNT(*) AS records
       FROM publication_source_records
       GROUP BY source
       ORDER BY source;

       SELECT source, cited_by_count, external_id, publication_id
       FROM publication_source_records
       ORDER BY id DESC
       LIMIT 20;

4. Повторите тот же импорт. Число мастер-записей не должно удвоиться.
5. Затем подключите Scopus и импортируйте тот же период. Совпадающие DOI должны прикрепиться к тем же публикациям, а метрики Scopus должны появиться отдельными строками источника.

Для OpenAlex полная выгрузка более первой страницы (до 100 записей) требует бесплатного API-ключа. Без ключа запросы доступны только для небольшой проверки. Scopus deep paging зависит от уровня доступа Elsevier.

## 9. Резервная копия и восстановление

Создайте папку для резервных копий вне Git-репозитория:

    New-Item -ItemType Directory -Force C:\CRIS-backups

Для резервной копии используйте PostgreSQL pg_dump. Если pg_dump не находится, добавьте папку bin вашей установки PostgreSQL в PATH или укажите полный путь к pg_dump.exe.

    $env:PGPASSWORD = "ПАРОЛЬ_РОЛИ_CRIS"
    pg_dump -h 127.0.0.1 -p 5432 -U cris -d cris -F c -f C:\CRIS-backups\cris_backup.dump
    Remove-Item Env:PGPASSWORD

Восстановление в пустую базу:

    $env:PGPASSWORD = "ПАРОЛЬ_РОЛИ_CRIS"
    pg_restore -h 127.0.0.1 -p 5432 -U cris -d cris --clean --if-exists C:\CRIS-backups\cris_backup.dump
    Remove-Item Env:PGPASSWORD

Не выполняйте восстановление поверх единственной рабочей базы без проверки копии и понимания последствий: --clean удаляет существующие объекты перед восстановлением.

## 10. Что делать, если что-то не работает

- **Connection refused / could not connect:** проверьте службу PostgreSQL, порт 5432, Host и строку DATABASE_URL.
- **password authentication failed:** проверьте пароль и пользователя в pgAdmin; при необходимости сбросьте пароль роли cris.
- **relation does not exist:** миграции не применены или были применены не к той базе; проверьте DATABASE_URL и выполните flask --app run:app db current.
- **401 / 403 в Scopus:** ключ неактивен, не имеет прав на API или отсутствует требуемый институциональный токен.
- **429:** превышена квота запросов; повторите позже и уменьшите частоту импорта.
- **OpenAlex просит API key:** объём результатов превышает 10 000; добавьте бесплатный ключ в локальный .env.

Пока не добавлены учётные записи и роли, используйте систему только локально на серверном ПК. Чтобы дать доступ коллегам по сети, сначала нужно разработать авторизацию и проверку прав, включить аудит действий и настроить HTTPS.
