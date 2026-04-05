# Задание 3. Векторный индекс базы знаний

## Модель эмбеддингов

| Параметр | Значение |
|---|---|
| Название | `sentence-transformers/all-MiniLM-L6-v2` |
| Репозиторий | https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2 |
| Размер эмбеддингов | 384 измерения |
| Тип | Локальная (без API-ключа) |
| Язык | Английский |

> Для продакшн-варианта рекомендована `text-embedding-3-small` (OpenAI) — выше качество, но требует API-ключ.

## База знаний

- Вселенная: **Synth Flux Chronicles** (вымышленный аналог Star Wars)
- Источник: 48 статей Wikipedia с заменёнными терминами
- Расположение: `knowledge_base/*.md`

## Параметры чанкинга

| Параметр | Значение |
|---|---|
| `chunk_size` | 800 символов (~150-200 токенов) |
| `chunk_overlap` | 100 символов |
| Метод | `RecursiveCharacterTextSplitter` (LangChain) |

## Векторная БД

ChromaDB — персистентный режим, локальная папка `chroma_db/`.

## Запуск

```bash
# Установить зависимости
pip install langchain langchain-community langchain-huggingface chromadb sentence-transformers

# Построить индекс и прогнать тестовые запросы
python build_index.py

# Пересобрать с нуля
python build_index.py --rebuild
```

## Результаты индексации

| Метрика | Значение |
|---|---|
| Документов | 48 |
| Чанков в индексе | 2748 |
| Время генерации | 159 с (~2.6 мин, включая загрузку модели 79 MB) |
| Повторный запуск (модель в кэше) | ~30 с |
| Размер модели (ONNX) | 79 MB (кэш `~/.cache/chroma`) |

## Пример тестовых запросов

```
Query: Who is Xarn Velgor and what is his role in the Dominion Pact?
  [1] xarn_velgor.md::chunk_001  — лидер Dominion Pact, бывший Velorian Knight...
  [2] tarek_solrath.md::chunk_003 — трансформация из Tarek Solrath в Xarn Velgor...

Query: What is Synth Flux and how do Velorians use it?
  [1] synth_flux.md::chunk_001  — energy field connecting all living things...
  [2] velorian_order.md::chunk_005 — Velorians channel Synth Flux through training...

Query: Describe the Void Core weapon and how it was destroyed.
  [1] void_core.md::chunk_002  — moon-sized battle station capable of destroying planets...
  [2] battle_of_solara.md::chunk_001 — Kaen Solrath fired a proton torpedo into the exhaust port...
```

## Структура метаданных чанка

```json
{
  "source":    "xarn_velgor.md",
  "title":     "Xarn Velgor",
  "filepath":  "/absolute/path/to/knowledge_base/xarn_velgor.md",
  "chunk_id":  "xarn_velgor.md::chunk_001"
}
```
