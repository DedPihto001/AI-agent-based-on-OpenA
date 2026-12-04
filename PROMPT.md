# Промт для AI-агента в VS Code (Copilot Agent Mode / Chat)

> Скопируйте текст ниже целиком и вставьте в чат Copilot в режиме **Agent**
> (иконка Copilot в панели слева → режим «Agent»). Ключ OpenAI должен быть в `.env`.

---

## Контекст

Я учусь на курсе «Профессия вайб-кодер» (Zerocoder University, модуль 7 «Внедрение ИИ», урок VPf07 «AI-агенты»).
LLM сама по себе генерирует только текст. AI-агент — это программа, которая оборачивает LLM
(OpenAI API, модель gpt-4o-mini) циклом принятия решений и набором инструментов (tools):
агент анализирует задачу на естественном языке, сам выбирает подходящий инструмент, выполняет
действие и возвращает структурированный ответ. Если контекста недостаточно — уточняет детали.
Ключевое отличие: LLM отвечает текстом, агент — действием.

Стек: Python 3.11+, openai (Chat Completions API), ddgs / duckduckgo-search, requests,
python-dotenv, qrcode, colorama. Все API ниже работают без ключей, кроме OpenAI.

## Задача

Создай локального AI-агента на Python со структурой:

```
agent/
├── agent.py          # ядро: цикл tool-calling, системный промпт, память
├── tools.py          # инструменты агента
├── memory.json       # история диалога (долговременная память)
├── __init__.py
run.py                 # CLI-интерфейс (интерактивный чат + одиночный запрос)
requirements.txt
.env                   # OPENAI_API_KEY (не коммитить!)
```

### Обязательные инструменты (agent/tools.py)

1. **web_search(query)** — поиск в интернете через DuckDuckGo (ddgs).
2. **get_weather(city)** — погода для любого города: сначала геокодинг названия в координаты
   (https://geocoding-api.open-meteo.com/v1/search), затем текущая погода
   (https://api.open-meteo.com/v1/forecast, current: temperature_2m, apparent_temperature,
   weather_code, wind_speed_10m, relative_humidity_2m). Расшифруй weather_code в текст.
3. **get_crypto_price(coin, currency)** — курс криптовалют через
   https://api.coingecko.com/api/v3/simple_price (ids=coin, vs_currencies=currency),
   например bitcoin → usd, eur, rub.
4. **file_read(path)** и **file_write(path, content)** — чтение/запись текстовых файлов (UTF-8),
   пусть файлы лежат в рабочей папке проекта workdir/.
5. **Память** (agent/memory.json) — после каждого ответа сохраняй историю диалога
   (ограничь последними 40 сообщениями) и подгружай её при старте.

### Дополнительные инструменты (минимум 2)

6. **get_currency_rate(base, targets)** — курс обычных валют EUR/USD/RUB через
   https://open.er-api.com/v6/latest/{base} (open.er-api.com, без ключа; важно: Frankfurter/ЕЦБ
   не отдаёт RUB — не используй его).
7. **generate_qr(text, filename)** — генерация QR-кода в PNG (библиотека qrcode + Pillow).
8. **calculator(expression)** — калькулятор сложных вычислений с БЕЗОПАСНЫМ eval:
   сначала разбери выражение через ast.parse и разреши только узлы
   BinOp/UnaryOp/Constant/Call с белым списком имён (sqrt, sin, cos, tan, log, log2, log10,
   exp, abs, round, pi, e). Всё остальное отклоняй — чтобы исполнить произвольный код было нельзя.

### Ядро агента (agent/agent.py)

- Системный промпт на русском: ты агент-помощник, умеешь инструменты, не выдумывай числа —
  вызывай инструмент, при нехватке контекста уточняй, помни контекст диалога.
- JSON-схемы инструментов для function calling (type: function, name, description, parameters).
- Цикл: отправить messages + tools модели → если вернула tool_calls, выполнить функции из
  tools.py, добавить результаты ролью tool и повторить (максимум 8 раундов, защита от зацикливания);
  если tool_calls нет — вернуть финальный ответ и сохранить память.
- Ключ и настройки — из .env через python-dotenv: OPENAI_API_KEY, MODEL (по умолчанию gpt-4o-mini),
  опционально OPENAI_BASE_URL для OpenAI-совместимых API (OpenRouter, Groq).
- Логирование всех шагов в agent.log (и в консоль) — это главный инструмент отладки.

### CLI (run.py)

- Интерактивный чат «Вы: / Агент:» с цветным выводом (colorama), команды /exit и /reset
  (очистка памяти). Одиночный запрос: python run.py "текст".

### Требования к качеству

- Таймаут 15 секунд у всех HTTP-запросов; ошибки инструментов возвращай модели текстом,
  а не роняй агента.
- requirements.txt: openai, python-dotenv, ddgs, requests, qrcode, Pillow, colorama.
- README.md: описание инструментов, установка (venv, pip, .env), запуск, примеры запросов.
- .gitignore: venv/, __pycache__/, .env, agent.log, workdir/.

### Проверка после реализации (выполни сам, через venv)

| Проверка | Ожидаемый результат |
|---|---|
| «Привет. Что ты умеешь?» | Перечислены инструменты, ответ на русском |
| «Найди информацию про город Казань» | Результаты DuckDuckGo со ссылками |
| «Сколько стоит 1 bitcoin в rub?» → «А litecoin?» | Цена из CoinGecko; агент помнит валюту из контекста |
| «Какая погода в Москве?» | Температура, условия, ветер, влажность |
| «Какой курс доллара к евро и рублю?» | Курсы из open.er-api.com, включая RUB |
| «Сделай QR-код для https://example.com» | Файл qr.png в workdir/ |
| «Вычисли (2**10 + sqrt(144)) / log2(64)» | 172.67 (примерно) |
| «Создай файл pi.txt с первыми 50 цифрами числа Пи» | Файл создан, цифры верные |
| «Прочитай pi.txt и сделай выжимку в summary.txt» | Агент читает и пишет файл |

Изучи логи agent.log и исправь найденные ошибки (типичные: file not found из-за относительных
путей, geocode timeout — реши абсолютными путями и таймаутами).
