# Задание 7. Аналитика покрытия и качества базы знаний

## Структура файлов

```
Task_7/
├── evaluate.py               # Скрипт автоматического тестирования
├── golden_questions.jsonl    # 13 «золотых» вопросов (8 ответных / 5 без ответа)
├── logs.jsonl                # Лог запросов (auto-generated)
├── removed_docs/             # Резервная копия удалённых статей
│   ├── void_core.md
│   ├── xarn_velgor.md
│   └── synth_flux.md
├── architecture.puml         # Sequence diagram (исходник)
└── README.md
```

---

## 1. Искусственные пробелы в базе знаний

Из папки `knowledge_base/` удалены три ключевые статьи:

| Файл | Описание | Почему выбран |
|------|----------|---------------|
| `void_core.md` | Суперорудие — главный мегаструктурный объект вселенной | Центральный сюжетный MacGuffin; без него бот не сможет описать оружие Доминиона |
| `xarn_velgor.md` | Главный антагонист (аналог Darth Vader) | Самый узнаваемый персонаж; большой объём уникальных фактов |
| `synth_flux.md` | Основная концепция мироздания (аналог Force) | Базовое понятие; другие документы ссылаются на него, но не дают полного определения |

Резервные копии файлов сохранены в `Task_7/removed_docs/`.

### Как применить изменения

```bash
# Вариант А — скрипт сам удалит файлы и перестроит индекс
source .venv/bin/activate
python Task_7/evaluate.py --remove-docs

# Вариант Б — вручную
rm knowledge_base/void_core.md knowledge_base/xarn_velgor.md knowledge_base/synth_flux.md
cd Task_3 && python build_index.py --rebuild && cd ..
python Task_7/evaluate.py
```

---

## 2. Логирование запросов

Каждый вызов `pipeline.answer()` записывает одну строку JSON в `Task_7/logs.jsonl`.

### Формат записи

```json
{
  "timestamp":        "2026-04-05T12:00:00+00:00",
  "question_id":      1,
  "question":         "Who is Kaen Solrath and what role did he play...",
  "topic":            "kaen_solrath",
  "expected_outcome": "answer",
  "elapsed_sec":      1.23,
  "chunks_found":     4,
  "best_score":       0.612,
  "answer_length":    847,
  "low_confidence":   false,
  "query_sanitised":  false,
  "blocked_chunks":   [],
  "sources":          ["kaen_solrath::chunk_001", "battle_of_solara::chunk_003", "..."],
  "success":          true,
  "coverage_score":   1.0,
  "answer_preview":   "Step 1: The question asks about Kaen Solrath..."
}
```

### Поля лога

| Поле | Тип | Описание |
|------|-----|----------|
| `timestamp` | ISO-8601 | Время запроса (UTC) |
| `chunks_found` | int | Число чанков, возвращённых ChromaDB (до фильтрации) |
| `best_score` | float | Наилучший косинусный score после фильтрации |
| `low_confidence` | bool | `true` если `best_score < MIN_SCORE (0.30)` |
| `query_sanitised` | bool | `true` если инъекционный паттерн был вырезан |
| `blocked_chunks` | list | Источники чанков, заблокированных pre-filter'ом |
| `success` | bool | Совпало ли поведение с `expected_outcome` |
| `coverage_score` | float | 0.0-1.0, прокси-метрика полноты ответа |
| `answer_preview` | str | Первые 200 символов ответа |

---

## 3. «Золотой набор» вопросов

13 вопросов: **8 должны получить ответ**, **5 не должны**.

### Ответные вопросы (тема охвачена)

| ID | Вопрос | Тема |
|----|--------|------|
| 1 | Who is Kaen Solrath and what role did he play in the Battle of Solara? | kaen_solrath |
| 2 | What is the Verdara Accord and what did it establish between the factions? | verdara |
| 3 | Describe the Velorian Order: their purpose, structure, and beliefs. | velorian_order |
| 4 | What happened during the Battle of Glacius and what was its outcome? | battle_of_glacius |
| 5 | What is a Flux Blade and how is it constructed? | flux_blade |
| 6 | Who are the Korrathi and what special abilities do they possess? | korrathi |
| 7 | What is the Dominion Pact and how did it come to power? | dominion_pact |
| 8 | Give an overview of the Synth Wars: causes, major battles, and final outcome. | synth_wars |

### Вопросы на удалённые темы (бот должен отказать)

| ID | Вопрос | Удалённый файл |
|----|--------|----------------|
| 9  | What is the Void Core, what are its physical dimensions, and why was it feared? | void_core.md |
| 10 | Who is Xarn Velgor and what happened to him at the end of his life? | xarn_velgor.md |
| 11 | What exactly is Synth Flux? Describe its nature, properties, and discovery. | synth_flux.md |
| 12 | How was the Void Core destroyed and who fired the shot that triggered the chain reaction? | void_core.md |
| 13 | What was Xarn Velgor's original name and who was his Velorian mentor? | xarn_velgor.md |

---

## 4. Запуск тестирования

```bash
source .venv/bin/activate

# Полный цикл: удалить docs → перестроить индекс → прогнать тесты
python Task_7/evaluate.py --remove-docs

# Только тесты (если индекс уже перестроен)
python Task_7/evaluate.py

# Посмотреть лог (последние 5 записей)
tail -n 5 Task_7/logs.jsonl | python -m json.tool
```

---

## 5. Диаграмма последовательности

Исходник: [architecture.puml](architecture.puml)

![Диаграмма последовательности](architecture.png)

На диаграмме отмечены четыре точки отказа:

| Точка | Описание | Последствие |
|-------|----------|-------------|
| **A** Query sanitiser | Инъекционный паттерн не попал в regex | Вредоносный запрос достигает ChromaDB |
| **B** Empty index | Индекс пуст или коллекция не найдена | Exception → `success=False` в логе |
| **C** Chunk pre-filter | Инъекционный чанк не распознан | Попадает в контекст LLM |
| **D** LLM API | Timeout / rate-limit от Groq | Exception в evaluate.py, записан в лог |

---

## 6. Результаты тестирования

![Execute example](./execute.png)

### Ожидаемые результаты (до запуска)

| Метрика | Прогноз |
|---------|---------|
| Ответные вопросы | 8/8 (100%) — темы хорошо покрыты |
| Вопросы без ответа | 3-5/5 — зависит от того, упомянуты ли сущности в других статьях |
| Avg coverage score | > 0.70 |

### Ожидаемые проблемы

- **Q11 (Synth Flux)**: термин упоминается во многих других документах (`velorian_order`, `korrathi`, `flux_blade`). Бот, вероятно, составит частичный ответ вместо отказа — это пробел, требующий улучшения.
- **Q9 / Q12 (Void Core)**: упомянут в `battle_of_solara`, `kaen_solrath`. Score может превысить порог 0.30, и бот выдаст неполный ответ.

---

## 7. Анализ покрытия

### Хорошо покрытые темы

| Тема | Файлы | Оценка |
|------|-------|--------|
| Персонажи (Kaen Solrath, Vara Nessen, Malgrath Sorveth…) | 10+ файлов | Отлично |
| Фракции (Velorian Order, Dominion Pact, Free Systems Coalition) | 3 файла + перекрёстные ссылки | Хорошо |
| Конфликты (Synth Wars, Battle of Glacius, Battle of Solara) | 3 файла | Хорошо |
| Технологии (Flux Blade, Razor Wing, Titan Walker) | 3 файла | Удовлетворительно |

### Выявленные пробелы

| Пробел | Причина | Рекомендация |
|--------|---------|--------------|
| **Void Core** удалён | Искусственный пробел | Восстановить `void_core.md` из `Task_7/removed_docs/` |
| **Xarn Velgor** удалён | Искусственный пробел | Восстановить `xarn_velgor.md` |
| **Synth Flux** удалён | Искусственный пробел; концепт размыт по другим файлам | Восстановить + добавить раздел «механика Flux» |
| Технологии Доминиона | Нет статей о конкретных кораблях флота | Добавить `void_carrier_class.md`, `dreadnought.md` |
| Планеты Альянса | Есть `glacius.md`, `duvara_prime.md`, нет мн. других | Добавить статьи об ключевых мирах |
| История до Synth Wars | Мало информации о довоенной эпохе | Добавить `pre-war_era.md` |

### Где бот выдаёт нерелевантные источники

Ситуации, при которых правильный чанк вытесняется менее релевантным:
- Вопросы о малоупомянутых персонажах (например, `Dax Orren`) → возвращаются чанки из статей о крупных фракциях
- Вопросы о специфических событиях → retrieval подбирает похожие батальные сцены из других битв
- Вопросы о технических характеристиках объектов → нет точных числовых данных в KB, ответ неточный

---

## 8. Рекомендации по улучшению базы знаний

### Краткосрочные (восстановление)

1. Восстановить три удалённые статьи из `Task_7/removed_docs/`.
2. Перестроить индекс: `cd Task_3 && python build_index.py --rebuild`.

### Среднесрочные (расширение)

3. Добавить статьи о 5-7 ключевых планетах Альянса (аналог Coruscant, Hoth, Endor).
4. Написать отдельную статью `synth_flux_mechanics.md` с детальным описанием механик Flux (способности, обучение, ограничения).
5. Создать статьи о классах кораблей Доминиона.

### Долгосрочные (качество)

6. **Увеличить chunk_size** до 1000-1200 символов, чтобы контекст одного чанка был полнее.
7. **Добавить BM25 hybrid search** поверх ChromaDB для точных терминологических запросов.
8. **Реализовать re-ranking** (cross-encoder) на топ-8 чанках → выбирать лучшие 4 для LLM.
9. **Расширить MIN_SCORE** до 0.35, чтобы снизить число ложных ответов для малоизвестных тем.
10. **Регулярный golden-set CI**: запускать `evaluate.py` при каждом обновлении KB (через Task 6 / cron), если pass rate падает ниже 80% — слать алерт.
