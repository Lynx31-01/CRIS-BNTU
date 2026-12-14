# Подключение Supabase как базы данных

Supabase — это облачный PostgreSQL: ничего устанавливать на ПК не нужно.
Само приложение CRIS (Flask) при этом по-прежнему запускается у вас
(см. `docs/DEPLOY_WINDOWS.md`, шаги 3–9).

## 1. Создание проекта

1. Зарегистрируйтесь на https://supabase.com (есть бесплатный тариф).
2. **New project** → задайте имя (например `cris-bntu`) и **пароль базы
   данных** — запишите его (это пароль именно БД, не аккаунта Supabase).
3. Регион выберите ближайший (Frankfurt / Stockholm).

## 2. Строка подключения

Project Settings → **Database** → Connection string → **URI**:

- выберите пул соединений (Session pooler / Transaction pooler) — такой
  хост работает по IPv4 и подходит для любых сетей;
- замените `[YOUR-PASSWORD]` на пароль из шага 1.

В `.env` проекта получается примерно такая строка:

```
DATABASE_URL=postgresql+psycopg://postgres.<идентификатор_проекта>:ВАШ_ПАРОЛЬ@aws-0-eu-central-1.pooler.supabase.com:5432/postgres?sslmode=require
```

Обратите внимание:

- драйвер `postgresql+psycopg` (psycopg 3, идёт в requirements);
- имя пользователя — `postgres.<идентификатор_проекта>`;
- `?sslmode=require` в конце.

Строку из личного кабинета никуда не публикуйте — она содержит пароль.

## 3. Запуск приложения

Как в `docs/DEPLOY_WINDOWS.md` (шаги 3–5), только без установки SQL:

```powershell
cd C:\CRIS-BNTU
.\.venv\Scripts\activate
waitress-serve --host 0.0.0.0 --port 8000 run:app
```

При первом старте Flask сам создаст все таблицы в Supabase. Проверить можно
в дашборде Supabase → **Table Editor** — появятся `authors`, `publications`,
`author_publication`, `import_runs`.

## 4. Наполнение базы

```powershell
python scripts/import_cli.py openalex --from 2000
python scripts/import_cli.py scopus --from 2000
```

## 5. Нюансы бесплатного тарифа

- Проект «засыпает» после ~7 дней неактивности и будится первым запросом
  (страница откроется с задержкой в минуту). Недельный cron-импорт
  (README, раздел «Развёртывание») заодно держит проект активным.
- Лимиты: 500 МБ базы — для базы публикаций это годы работы.
- Таблицы и данные удобнее смотреть в Table Editor / SQL Editor дашборда.
