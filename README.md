# RAG-бот на базе знаний Synth Flux Chronicles

Реализация RAG-системы для компании **QuantumForge Software** на основе вымышленной базы знаний «Synth Flux Chronicles».

---

## Стек

| Компонент | Решение |
|-----------|---------|
| Эмбеддинги | `all-MiniLM-L6-v2` (ChromaDB default, ONNX, без PyTorch) |
| Векторная БД | ChromaDB (persistent mode) |
| LLM | Groq API — `llama-3.3-70b-versatile` (free tier) |
| Чанкер | `RecursiveCharacterTextSplitter` (800 / 100) |
| Бот | python-telegram-bot, long-polling |

---

## Структура проекта

```
Sprint/
├── knowledge_base/          # 49 .md статей базы знаний
├── Task_3/                  # Задание 3 — построение векторного индекса
│   ├── build_index.py
│   └── chroma_db/           # (gitignored) ChromaDB index
├── Task_4/                  # Задание 4 — RAG-бот с Few-shot + CoT
│   ├── rag.py
│   ├── bot.py
│   └── .env                 # (gitignored) TELEGRAM_BOT_TOKEN, GROQ_API_KEY
├── Task_5/                  # Задание 5 — Защита от prompt injection
├── Task_6/                  # Задание 6 — Автообновление индекса (cron)
│   ├── update_index.py
│   ├── cron_install.sh
│   └── docs/
└── Task_7/                  # Задание 7 — Аналитика качества KB
    ├── evaluate.py
    ├── golden_questions.jsonl
    └── removed_docs/
```

---

## Быстрый старт

```bash
# 1. Создать virtualenv и установить зависимости
python -m venv .venv
source .venv/bin/activate
pip install chromadb langchain-text-splitters python-telegram-bot openai python-dotenv

# 2. Построить индекс
cd Task_3 && python build_index.py --rebuild && cd ..

# 3. Задать ключи
cp Task_4/.env.example Task_4/.env
# Заполнить TELEGRAM_BOT_TOKEN и GROQ_API_KEY

# 4. Запустить бота
python Task_4/bot.py

# 5. Запустить оценку качества
python Task_7/evaluate.py
```

---

## Задания

| # | Название | Ключевые файлы |
|---|----------|----------------|
| 1 | Исследование моделей и инфраструктуры | [Project_Template.md](Project_Template.md) |
| 2 | Подготовка базы знаний | [knowledge_base/](knowledge_base/), [prepare_kb.py](prepare_kb.py)
| 3 | Векторный индекс | [Task_3/](Task_3/), [Task_3/README.md](Task_3/README.md) |
| 4 | RAG-бот (Few-shot + CoT) | [Task_4/rag.py](Task_4/rag.py), [Task_4/README.md](Task_4/README.md) |
| 5 | Защита от prompt injection | [Task_4/rag.py](Task_4/rag.py), [Task_5/README.md](Task_5/README.md) |
| 6 | Автообновление индекса | [Task_6/update_index.py](Task_6/update_index.py), [Task_6/README.md](Task_6/README.md) |
| 7 | Аналитика качества KB | [Task_7/evaluate.py](Task_7/evaluate.py), [Task_7/README.md](Task_7/README.md) |
