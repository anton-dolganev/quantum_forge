# Задание 6. Автоматическое ежедневное обновление базы знаний

## Источник данных

Папка `Task_6/docs/` — «входящий лоток» для новых документов.  
Чтобы добавить новую статью в базу знаний, достаточно скопировать туда `.md`-файл.  
При следующем запуске скрипт обнаружит файл автоматически.

В продакшн-сценарии папку `docs/` можно заменить на:
- монтированный S3-бакет (через `s3fs`),
- GitHub-репозиторий (clone + pull перед запуском),
- папку Google Drive (через `rclone`).

---

## Структура файлов

```
Task_6/
├── docs/                  # Входящий лоток — кладём .md сюда
│   └── nexus_station.md   # Пример нового документа
├── update_index.py        # Скрипт обновления индекса
├── cron_install.sh        # Установка cron-задачи (запустить один раз)
├── state.json             # Хэши файлов (auto-generated)
└── update.log             # JSON-lines лог (auto-generated)
```

---

## Архитектурная диаграмма

Исходник диаграммы: [architecture.puml](architecture.puml)

![Архитектурная диаграмма](architecture.png)

---

## Алгоритм обнаружения изменений

| Ситуация | Действие |
|---|---|
| Файл новый (нет в `state.json`) | Разбить на чанки → добавить в индекс |
| Файл изменён (MD5 не совпадает) | Удалить старые чанки → перечанковать → добавить |
| Файл удалён (есть в `state.json`, нет на диске) | Удалить чанки из индекса |
| Файл не изменился | Пропустить |

---

## Запуск

```bash
# Разовый запуск
source .venv/bin/activate
python Task_6/update_index.py

# Dry-run — показать изменения, не трогая индекс
python Task_6/update_index.py --dry-run

# Указать другую папку с документами
python Task_6/update_index.py --docs /path/to/other/docs

# Установить cron-задачу (один раз)
bash Task_6/cron_install.sh
```

---

## Настройка cron

`cron_install.sh` добавляет в crontab пользователя:

```
0 6 * * *  /path/.venv/bin/python /path/Task_6/update_index.py >> /path/Task_6/update.log 2>&1
```

Задача запускается **ежедневно в 06:00** по локальному времени.

При ошибке:
- скрипт завершается с кодом `1`
- ошибка пишется в `update.log` в поле `"errors"`
- следующий запуск автоматически повторит попытку для всех изменённых файлов

---

## Формат лога

Каждый запуск дописывает одну JSON-строку в `update.log`:

```json
{
  "started_at":     "2026-04-05T12:48:16.188964+00:00",
  "finished_at":    "2026-04-05T12:48:16.582141+00:00",
  "elapsed_sec":    0.39,
  "dry_run":        false,
  "docs_dir":       "/path/Task_6/docs",
  "added_files":    ["nexus_station.md"],
  "updated_files":  [],
  "deleted_files":  [],
  "added_chunks":   3,
  "deleted_chunks": 0,
  "total_chunks":   2752,
  "errors":         []
}
```

---

## Результаты тестирования

Все 4 сценария проверены вручную:

| Сценарий | Лог |
|---|---|
| Новый файл (`nexus_station.md`) | `+1 files / +3 chunks / total 2752` |
| Повторный запуск (нет изменений) | `+0 files / +0 chunks / total 2752` |
| Изменение файла (дописан раздел) | `~1 files / +3 chunks / -3 chunks / total 2752` |
| Удаление файла | `-1 files / -3 chunks / total 2749` |

Пример лога (4 запуска подряд):

```
{"added_files": ["nexus_station.md"], "added_chunks": 3, "total_chunks": 2752, "errors": []}
{"added_files": [],                   "added_chunks": 0, "total_chunks": 2752, "errors": []}
{"updated_files": ["nexus_station.md"],"added_chunks": 3, "deleted_chunks": 3, "total_chunks": 2752, "errors": []}
{"deleted_files": ["nexus_station.md"],"deleted_chunks": 3, "total_chunks": 2749, "errors": []}
```
