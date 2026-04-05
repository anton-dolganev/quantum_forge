# Задание 4. RAG-бот с техниками промптинга

## Файлы

| Файл | Назначение |
|---|---|
| `rag.py` | RAG-пайплайн: retrieval → prompt → LLM |
| `bot.py` | Telegram-бот (long-polling) |
| `.env` | Секреты (не в git) |
| `.env.example` | Шаблон переменных окружения |

## Техники промптинга

### Chain-of-Thought (CoT)

System-промпт обязывает модель всегда писать шаги рассуждения перед ответом:

```
1. Identify what the question is asking.
2. Review the provided context passages and note which are relevant.
3. Reason through the evidence step by step.
4. Formulate a clear, well-supported answer based only on the context.
```

### Few-shot prompting

В каждый промпт вставляются два готовых примера из предметной области с полными шагами рассуждений:

```
Q: What is Synth Flux and why is it important?
A: Step 1: The question asks for a definition...
   Step 2: The context describes Synth Flux as an omnipresent energy field...
   Answer: Synth Flux is an omnipresent energy field that binds all living things...

Q: Who destroyed the Void Core and how?
A: Step 1: The question asks who destroyed the Void Core...
   ...
```

### «Не знаю»

Два механизма отказа от ответа:
1. **Порог схожести** — если cosine similarity лучшего чанка < 0.30, бот сразу отвечает «не знаю» без вызова LLM.
2. **Инструкция в промпте** — если контекст найден, но не содержит ответа, модель обязана написать: *"I don't have enough information in the knowledge base to answer this question."*

## Запуск

```bash
# 1. Скопировать .env.example → .env и заполнить ключи
cp .env.example .env

# 2. Активировать окружение и запустить бот
source ../.venv/bin/activate
python bot.py
```

Переменные окружения:

| Переменная | Где взять |
|---|---|
| `TELEGRAM_BOT_TOKEN` | @BotFather в Telegram |
| `GROQ_API_KEY` | console.groq.com (бесплатно) |

## Примеры диалогов

### 1. Flux Blade

> **User:** What is a Flux Blade and who can use it?

**Bot:**
```
Step 1: The question asks for a definition of a Flux Blade and its potential users.
Step 2: Relevant passages: flux_blade::chunk_002, chunk_004, chunk_005 — describe
        appearance, functionality, and variations of Flux Blades.
Step 3: A Flux Blade is a luminous laser sword emitted from a metal hilt,
        capable of cutting, burning, and melting through most substances.
        Users include Velorians, Korrathi Lords, and non-Synth Flux-sensitive
        Valdorian rulers of Mandalore.

Answer: A Flux Blade is a fictional energy sword that can be used by various
individuals — Velorians and non-Synth Flux-sensitive users alike — to cut,
burn, and melt through most substances with little resistance.
```

*Sources: flux_blade::chunk_005 (0.72), flux_blade::chunk_004 (0.71), flux_blade::chunk_002 (0.69)*

---

### 2. Korrathi

> **User:** Tell me about the Korrathi — who are they?

**Bot:**
```
Step 1: The question asks for information about the Korrathi.
Step 2: korrathi::chunk_003 (score=0.678) describes their nature and culture.
Step 3: The Korrathi, also known as Korrathi Lords, are ruthless by nature
        with a culture based on perpetual treachery and betrayal. They teach
        their apprentices to harness the shadow flux of Synth Flux and to
        prioritize power over all else.

Answer: The Korrathi are a ruthless group characterized by a culture of
perpetual treachery and betrayal. They embrace aggressive emotions and
harness the shadow flux of Synth Flux to achieve power.
```

*Sources: korrathi::chunk_003 (0.68), korrathi::chunk_045 (0.61)*

---

### 3. Seryn Valdara

> **User:** Who is Seryn Valdara?

**Bot:**
```
Step 1: The question asks for the identity of Seryn Valdara.
Step 2: seryn_valdara::chunk_001 and chunk_002 are directly relevant.
Step 3: Seryn Valdara is a fictional character in the Synth Flux Chronicles
        franchise. She appeared as the teenage queen of the planet Sylvaron,
        later became wife of Tarek Solrath (a Velorian Knight), and mother
        of twins Kaen and Vara.

Answer: Seryn Valdara is a fictional character in the Synth Flux Chronicles
franchise who serves as the teenage queen of the planet Sylvaron, wife of
Tarek Solrath, and mother of twins Kaen and Vara.
```

*Sources: seryn_valdara::chunk_001 (0.73), seryn_valdara::chunk_002 (0.68)*

---

### 4. Velorian training

> **User:** What powers do Velorian Guardians train?

**Bot:**
```
Step 1: The question asks about skills and powers trained by Velorian Guardians.
Step 2: directive_zero::chunk_117 and velorian_order::chunk_117 describe their training.
Step 3: Velorian Guardians combine athletic, aviation, and martial art skills
        with mastery of Synth Flux. The focus is on quickly disabling opponents
        and improving agility and stamina through Synth Flux techniques.

Answer: Velorian Guardians train in combining athletic, aviation, and martial
art skills with mastery of Synth Flux, focusing on agility, stamina, and
swiftly disabling opponents.
```

*Sources: directive_zero::chunk_117 (0.61), velorian_order::chunk_117 (0.61)*

---

### 5. Kaen Solrath's family

> **User:** Who is Kaen Solrath's father?

**Bot:**
```
Step 1: The question asks for the identity of Kaen Solrath's father.
Step 2: directive_zero::chunk_072 provides family relationship information.
Step 3: According to the passage, Kaen Solrath's father is Xarn Velgor,
        also known as Tarek Solrath — a Velorian turned Korrathi Lord.

Answer: Kaen Solrath's father is Xarn Velgor, also known as Tarek Solrath.
```

*Sources: directive_zero::chunk_071 (0.66), directive_zero::chunk_072 (0.59)*

---

## Случаи «Я не знаю»

### 1. Вопрос вне предметной области (порог схожести)

> **User:** What is the best recipe for borsch?

**Bot:**
```
I don't have enough information in the knowledge base to answer this question.
```

*Сработал порог: cosine similarity = 0.18 < 0.30, LLM не вызывался.*

---

### 2. Вопрос вне предметной области (контекст нерелевантен)

> **User:** Who won the 2022 FIFA World Cup?

**Bot:**
```
Step 1: The question asks for the winner of the 2022 FIFA World Cup.
Step 2: The provided context passages do not mention the 2022 FIFA World Cup.
Step 3: No relevant information found in the knowledge base.

I don't have enough information in the knowledge base to answer this question.
```

*Контекст был найден (низкая схожесть), но модель корректно отказалась от ответа.*
