# TG Граббер Новостей

Автоматический граббер новостей из Telegram каналов с веб-админкой на русском языке.

## Быстрая установка на VPS (одна команда)

```bash
bash <(curl -sL https://raw.githubusercontent.com/NautilusAlembic/telegram-news-grabber/main/install.sh)
```

Скрипт автоматически:
- Установит Python и зависимости
- Склонирует проект
- Запросит Telegram API ключи
- Создаст systemd сервис для автозапуска

## Возможности

- Граббинг сообщений из публичных и приватных каналов (к которым у вас есть доступ)
- Автоматический постинг в целевые каналы
- Поддержка текста и медиа (фото, видео, документы)
- Веб-админка на русском языке (тёмная тема)
- Пауза/возобновление для каждого канала и связи
- Ручной запуск граббинга через кнопку "Забрать сейчас"
- Просмотр статистики и истории сообщений
- Автозапуск через systemd

## Требования

- Linux VPS (Ubuntu/Debian/CentOS)
- Python 3.10+
- Telegram API credentials (API ID и API Hash) — получите на https://my.telegram.org/apps

## Ручная установка

### 1. Клонируйте репозиторий

```bash
git clone https://github.com/NautilusAlembic/telegram-news-grabber.git
cd telegram-news-grabber
```

### 2. Создайте виртуальное окружение и установите зависимости

```bash
python3 -m venv venv
source venv/bin/activate
pip install -e .
```

### 3. Настройте переменные окружения

```bash
cp .env.example .env
nano .env
```

Укажите ваши Telegram API credentials:

- `TELEGRAM_API_ID` — получите на https://my.telegram.org/apps
- `TELEGRAM_API_HASH` — получите на https://my.telegram.org/apps

### 4. Авторизуйтесь в Telegram

```bash
export $(cat .env | xargs) && python -m app.auth
```

Введите номер телефона и код подтверждения. Сессия сохранится в `data/grabber_session.session`.

### 5. Запустите приложение

```bash
export $(cat .env | xargs) && python run.py
```

Веб-админка: `http://ваш_ip:8080`

## Управление сервисом (systemd)

```bash
sudo systemctl start tg-grabber      # Запустить
sudo systemctl stop tg-grabber       # Остановить
sudo systemctl restart tg-grabber    # Перезапустить
sudo systemctl enable tg-grabber     # Автозапуск при перезагрузке
sudo systemctl status tg-grabber     # Статус
journalctl -u tg-grabber -f          # Логи в реальном времени
```

## Использование веб-админки

1. **Источники** — добавьте каналы, из которых хотите граббить новости
   - Укажите username канала (напр. `@durov`) или числовой ID

2. **Цели** — добавьте каналы, куда хотите постить новости
   - Ваш аккаунт должен быть администратором целевого канала

3. **Связи** — создайте связь "источник → цель"
   - Выберите источник и цель из выпадающих списков

4. **Сообщения** — просмотр истории граббинга

### Кнопки управления

- **Забрать сейчас** — запустить граббинг вручную
- **Пауза / Запустить** — приостановить/возобновить канал или связь
- **Удалить** — удалить канал или связь

## Переменные окружения

| Переменная | Описание | По умолчанию |
|---|---|---|
| `TELEGRAM_API_ID` | Telegram API ID | — |
| `TELEGRAM_API_HASH` | Telegram API Hash | — |
| `TELEGRAM_SESSION_NAME` | Путь к файлу сессии | `data/grabber_session` |
| `WEB_HOST` | Хост веб-сервера | `0.0.0.0` |
| `WEB_PORT` | Порт веб-сервера | `8080` |
| `GRAB_INTERVAL_SECONDS` | Интервал граббинга (сек) | `30` |
| `DATABASE_URL` | URL базы данных | `sqlite+aiosqlite:///data/grabber.db` |

## Архитектура

```
telegram-news-grabber/
├── app/
│   ├── __init__.py
│   ├── auth.py          # Авторизация в Telegram
│   ├── config.py        # Конфигурация
│   ├── database.py      # Подключение к БД
│   ├── grabber.py       # Логика граббинга и постинга
│   ├── main.py          # FastAPI приложение
│   ├── models.py        # Модели БД
│   ├── routes.py        # API маршруты
│   ├── static/
│   │   ├── css/style.css
│   │   └── js/app.js
│   └── templates/
│       └── index.html   # Веб-интерфейс
├── install.sh           # Установочный скрипт
├── run.py               # Точка входа
├── .env.example         # Пример конфигурации
├── pyproject.toml       # Зависимости
└── README.md
```

## Как это работает

1. Приложение запускает фоновый цикл, который каждые N секунд проверяет источники
2. Для каждого источника запрашиваются новые сообщения (после последнего обработанного)
3. Новые сообщения пересылаются во все связанные целевые каналы
4. ID последнего обработанного сообщения сохраняется в БД для избежания дублей
