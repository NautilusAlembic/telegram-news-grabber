#!/bin/bash
set -e

# ─────────────────────────────────────────────────────────
#  TG Граббер Новостей — Установочный скрипт для VPS
# ─────────────────────────────────────────────────────────

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

INSTALL_DIR="$HOME/telegram-news-grabber"
REPO_URL="https://github.com/NautilusAlembic/telegram-news-grabber.git"

echo -e "${CYAN}╔══════════════════════════════════════════╗${NC}"
echo -e "${CYAN}║   TG Граббер Новостей — Установка        ║${NC}"
echo -e "${CYAN}╚══════════════════════════════════════════╝${NC}"
echo ""

# Проверка git
if ! command -v git &>/dev/null; then
    echo -e "${YELLOW}Устанавливаю git...${NC}"
    if command -v apt-get &>/dev/null; then
        sudo apt-get update -qq && sudo apt-get install -y -qq git
    elif command -v yum &>/dev/null; then
        sudo yum install -y git
    elif command -v dnf &>/dev/null; then
        sudo dnf install -y git
    fi
fi

# Проверка Python
echo -e "${YELLOW}[1/6] Проверка Python...${NC}"
if command -v python3 &>/dev/null; then
    PY_VERSION=$(python3 --version 2>&1)
    echo -e "${GREEN}  $PY_VERSION найден${NC}"
else
    echo -e "${RED}  Python3 не найден. Устанавливаю...${NC}"
    if command -v apt-get &>/dev/null; then
        sudo apt-get update -qq && sudo apt-get install -y -qq python3 python3-pip python3-venv
    elif command -v yum &>/dev/null; then
        sudo yum install -y python3 python3-pip
    elif command -v dnf &>/dev/null; then
        sudo dnf install -y python3 python3-pip
    else
        echo -e "${RED}  Не удалось определить пакетный менеджер. Установите Python 3.10+ вручную.${NC}"
        exit 1
    fi
fi

# Проверка pip и venv
echo -e "${YELLOW}[2/6] Проверка pip...${NC}"
if ! python3 -m pip --version &>/dev/null; then
    echo -e "${YELLOW}  Устанавливаю pip...${NC}"
    if command -v apt-get &>/dev/null; then
        sudo apt-get install -y -qq python3-pip python3-venv
    else
        curl -sS https://bootstrap.pypa.io/get-pip.py | python3
    fi
fi
# Ensure venv module is available
if ! python3 -m venv --help &>/dev/null 2>&1; then
    if command -v apt-get &>/dev/null; then
        sudo apt-get install -y -qq python3-venv
    fi
fi
echo -e "${GREEN}  pip готов${NC}"

# Клонирование/обновление репозитория
echo -e "${YELLOW}[3/6] Загрузка проекта...${NC}"
if [ -d "$INSTALL_DIR" ]; then
    echo -e "${YELLOW}  Обновляю существующую установку...${NC}"
    cd "$INSTALL_DIR"
    git pull --ff-only 2>/dev/null || true
else
    git clone "$REPO_URL" "$INSTALL_DIR"
    cd "$INSTALL_DIR"
fi
echo -e "${GREEN}  Проект загружен в $INSTALL_DIR${NC}"

# Создание data директории
mkdir -p "$INSTALL_DIR/data"

# Установка зависимостей
echo -e "${YELLOW}[4/6] Установка зависимостей...${NC}"
python3 -m venv "$INSTALL_DIR/venv"
source "$INSTALL_DIR/venv/bin/activate"
pip install --upgrade pip -q
pip install -e . -q
echo -e "${GREEN}  Зависимости установлены${NC}"

# Настройка .env
echo -e "${YELLOW}[5/6] Настройка конфигурации...${NC}"
if [ ! -f "$INSTALL_DIR/.env" ]; then
    echo ""
    echo -e "${CYAN}  Для работы граббера нужны Telegram API credentials.${NC}"
    echo -e "${CYAN}  Получите их на: https://my.telegram.org/apps${NC}"
    echo ""
    read -p "  Введите TELEGRAM_API_ID: " API_ID
    read -p "  Введите TELEGRAM_API_HASH: " API_HASH
    read -p "  Порт веб-админки [8080]: " WEB_PORT
    WEB_PORT=${WEB_PORT:-8080}

    cat > "$INSTALL_DIR/.env" <<EOF
TELEGRAM_API_ID=$API_ID
TELEGRAM_API_HASH=$API_HASH
TELEGRAM_SESSION_NAME=$INSTALL_DIR/data/grabber_session
WEB_HOST=0.0.0.0
WEB_PORT=$WEB_PORT
GRAB_INTERVAL_SECONDS=30
EOF
    echo -e "${GREEN}  Конфигурация сохранена в .env${NC}"
else
    echo -e "${GREEN}  .env уже существует, пропускаю${NC}"
fi

# Создание systemd сервиса
echo -e "${YELLOW}[6/6] Настройка автозапуска...${NC}"
SERVICE_FILE="/etc/systemd/system/tg-grabber.service"

if command -v systemctl &>/dev/null; then
    sudo tee "$SERVICE_FILE" > /dev/null <<EOF
[Unit]
Description=TG News Grabber
After=network.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$INSTALL_DIR
EnvironmentFile=$INSTALL_DIR/.env
ExecStart=$INSTALL_DIR/venv/bin/python run.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

    sudo systemctl daemon-reload
    echo -e "${GREEN}  Сервис tg-grabber создан${NC}"
else
    echo -e "${YELLOW}  systemd не найден, автозапуск не настроен${NC}"
fi

# Получение IP и порта
SERVER_IP=$(hostname -I 2>/dev/null | awk '{print $1}' || echo "ваш_ip")
WEB_PORT=$(grep WEB_PORT "$INSTALL_DIR/.env" 2>/dev/null | cut -d= -f2 || echo "8080")

# Итоговое сообщение
echo ""
echo -e "${CYAN}══════════════════════════════════════════════════════${NC}"
echo -e "${CYAN}           УСТАНОВКА ЗАВЕРШЕНА!${NC}"
echo -e "${CYAN}══════════════════════════════════════════════════════${NC}"
echo ""
echo -e "${BOLD}  Панель управления:${NC}"
echo -e "  ${GREEN}http://${SERVER_IP}:${WEB_PORT}${NC}"
echo ""
echo -e "${BOLD}  Данные для входа:${NC}"
echo -e "  Логин:  ${GREEN}admin${NC}"
echo -e "  Пароль: ${GREEN}admin${NC}"
echo -e "  ${YELLOW}(можно изменить в разделе Настройки)${NC}"
echo ""
echo -e "${CYAN}══════════════════════════════════════════════════════${NC}"
echo ""
echo -e "${YELLOW}Следующие шаги:${NC}"
echo ""
echo -e "  1. Авторизуйтесь в Telegram:"
echo -e "     ${GREEN}cd $INSTALL_DIR && source venv/bin/activate${NC}"
echo -e "     ${GREEN}export \$(cat .env | xargs) && python -m app.auth${NC}"
echo ""
echo -e "  2. Запустите граббер:"
if command -v systemctl &>/dev/null; then
    echo -e "     ${GREEN}sudo systemctl start tg-grabber${NC}"
    echo -e "     ${GREEN}sudo systemctl enable tg-grabber${NC}  (автозапуск при перезагрузке)"
else
    echo -e "     ${GREEN}cd $INSTALL_DIR && source venv/bin/activate${NC}"
    echo -e "     ${GREEN}export \$(cat .env | xargs) && python run.py${NC}"
fi
echo ""
echo -e "  3. Откройте веб-админку:"
echo -e "     ${GREEN}http://${SERVER_IP}:${WEB_PORT}${NC}"
echo ""
