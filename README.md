# CRIS БНТУ — Current Research Information System

Система управления научной информацией для Лаборатории научных коммуникаций БНТУ:
база публикаций и авторов с веб-интерфейсом и выгрузкой данных из OpenAlex, Scopus
и РИНЦ (eLibrary).

## Стек

- **Backend:** Python 3.11+, Flask, Flask-SQLAlchemy (SQLite; PostgreSQL включается через `DATABASE_URL`)
- **Frontend:** Jinja2-шаблоны, чистый HTML/CSS (без внешних CDN — работает в закрытом контуре)
- **Импорт:** OpenAlex (REST, без ключа), Scopus (Elsevier REST API, по ключу), РИНЦ (CSV/XLSX из eLibrary)

## Быстрый старт

```bash
cd cris-bntu
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # при необходимости заполните ключи
python run.py
```

Открыть http://127.0.0.1:5000

## Источники данных

### OpenAlex (работает сразу)
Без API-ключа. На странице «Импорт данных» задайте ID организации
(БНТУ — `I45812101`), при желании диапазон лет и e-mail (вежливый пул API).
Импорт идёт постранично по 200 записей. Для больших выгрузок можно получить
бесплатный ключ на https://openalex.org/users/me и указать его в `.env`
(`OPENALEX_API_KEY`), чтобы поднять лимиты запросов.

### Scopus
Получите ключ на https://dev.elsevier.com и укажите в `.env`:

```
SCOPUS_API_KEY=...
SCOPUS_INST_TOKEN=...   # опционально, для институционального доступа
```

ID организации (AFFIL_ID) БНТУ можно найти через Scopus affiliation search
(например, запросом `AFFIL(Belarusian National Technical University)`).
Импортёр ходит в REST API `content/search/scopus`; pybliometrics не обязателен,
но используется те же ключи и те же таблицы базы.

### РИНЦ / eLibrary
У eLibrary нет открытого REST API, поэтому импорт выполняется из файловой выгрузки:
в eLibrary откройте «Мои публикации» → экспорт в CSV/XLSX и загрузите файл на
странице импорта. Колонки распознаются гибко (Название/Title, Год, DOI, Издание, Авторы…).

### Web of Science
Заготовка на странице импорта. Подключение возможно через WoS Lite API
(требуется подписка InCites) — когда у лаборатории появится доступ.

## Структура

```
cris-bntu/
├── run.py                  # точка входа
├── config.py               # конфигурация (env-переменные)
├── app/
│   ├── models.py           # Author, Publication, ImportRun (SQLAlchemy)
│   ├── routes/             # main, authors, publications, importers, reports
│   ├── services/           # openalex, scopus, elibrary, sync (общий upsert)
│   └── templates/          # Jinja2-шаблоны интерфейса
├── scripts/                # вспомогательные скрипты
└── tests/                  # smoke-тесты
```

## Отчёты

- Дашборд: публикации по годам, топ цитируемых, счётчики
- Отчёты: разрезы по годам/типам/изданиям, топ авторов
- CSV-выгрузки: `/reports/publications.csv` и `/reports/authors.csv` (Excel-совместимые, UTF-8 BOM, разделитель `;`)

## Тесты

```bash
pip install pytest
pytest tests/ -v
```

## Планы развития

- PostgreSQL + полнотекстовый поиск
- Web of Science (WoS Lite API)
- Дедупликация авторов (объединение профилей из разных источников)
- Роли пользователей и журнал изменений
- Экспорт отчётных форм (форма 1-наука и т.п.)
