#!/bin/bash

# Скрипт запуска бота "Выборный консультант"
# Все данные инициализируются автоматически при первом запуске!

echo "🗳️ Запуск бота 'Выборный консультант'..."
echo ""

# Проверка .env
if [ ! -f .env ]; then
    echo "❌ Файл .env не найден!"
    echo "📝 Создайте .env из env.example и укажите BOT_TOKEN"
    echo "   cp env.example .env"
    echo "   nano .env  # или используйте любой редактор"
    exit 1
fi

# Проверка BOT_TOKEN
if grep -q "your_bot_token_here" .env || grep -q "test_token" .env; then
    echo "⚠️  BOT_TOKEN не настроен!"
    echo "📝 Откройте .env и укажите реальный токен от @BotFather"
    echo ""
    echo "Продолжить тестирование? (y/n)"
    read -r response
    if [[ ! "$response" =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Проверка venv
if [ ! -d "venv" ]; then
    echo "❌ Виртуальное окружение не найдено!"
    echo "📝 Создайте его командой: python -m venv venv"
    exit 1
fi

echo ""
echo "🚀 Запускаю бота..."
echo "ℹ️  Все данные будут проиндексированы автоматически при первом запуске"
echo ""

# Запуск бота (используем -m для правильного разрешения импортов)
cd "$(dirname "$0")"
export PYTHONPATH="${PYTHONPATH}:$(pwd)"
./venv/bin/python -m bot.main



