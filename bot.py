import asyncio
import os
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton
from dotenv import load_dotenv

from database import db
from parser import TelegramGiftParser

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
API_URL = os.getenv("API_URL")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Создаем экземпляр парсера
gift_parser = TelegramGiftParser()


def is_admin(user_id: int) -> bool:
    """Проверка, является ли пользователь админом"""
    return user_id == ADMIN_ID


@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    """Обработчик команды /start - открывает Web App через inline кнопку"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🚀 Открыть профиль", web_app=WebAppInfo(url=API_URL))]
        ]
    )
    
    if is_admin(message.from_user.id):
        await message.answer(
            f"👋 Привет, {message.from_user.first_name}! (Админ)\n\n"
            "Добро пожаловать в NFT Proto Bot.\n"
            "Нажми на кнопку ниже, чтобы открыть профиль.\n\n"
            "💡 Доступные команды:\n"
            "• Отправь ссылку на подарок - добавлю в коллекцию\n"
            "• /mygifts - посмотреть и удалить подарки\n"
            "• /update - обновить данные профиля для сайта",
            reply_markup=keyboard
        )
    else:
        await message.answer(
            f"👋 Привет, {message.from_user.first_name}!\n\n"
            "Добро пожаловать в NFT Proto Bot.\n"
            "Нажми на кнопку ниже, чтобы посмотреть коллекцию NFT подарков!",
            reply_markup=keyboard
        )


@dp.message(Command("update"))
async def cmd_update(message: types.Message):
    """Обработчик команды /update - обновляет данные профиля админа"""
    if not is_admin(message.from_user.id):
        await message.answer("❌ Эта команда доступна только администратору.")
        return
    
    try:
        # Получаем информацию о пользователе
        user = message.from_user
        username = user.username
        first_name = user.first_name
        
        # Получаем фото профиля
        avatar_url = None
        try:
            user_profile_photos = await bot.get_user_profile_photos(user.id, limit=1)
            if user_profile_photos.total_count > 0:
                # Получаем файл фото (берём самое большое разрешение)
                photo = user_profile_photos.photos[0][-1]
                file = await bot.get_file(photo.file_id)
                # Формируем URL для скачивания
                avatar_url = f"https://api.telegram.org/file/bot{BOT_TOKEN}/{file.file_path}"
        except Exception as e:
            print(f"Error getting profile photo: {e}")
        
        # Сохраняем профиль в базу данных
        success = db.save_user_profile(ADMIN_ID, username, first_name, avatar_url)
        
        if not success:
            await message.answer("❌ Ошибка при сохранении профиля.")
            return
        
        # Получаем статистику подарков
        stats = db.get_user_stats(ADMIN_ID)
        gifts_count = stats.get('total_count', 0)
        
        response = "✅ <b>Профиль обновлен!</b>\n\n"
        response += "👤 <b>Профиль:</b>\n"
        response += f"• Имя: {first_name}\n"
        if username:
            response += f"• Username: @{username}\n"
        if avatar_url:
            response += "• Аватар: ✅ Загружен\n"
        else:
            response += "• Аватар: ❌ Не найден\n"
        
        response += "\n📊 <b>Статистика:</b>\n"
        response += f"• Всего подарков: {gifts_count}\n"
        response += f"• Коллекций: {stats.get('collections', 0)}\n"
        response += f"• Уникальных: {stats.get('unique_count', 0)}\n"
        response += f"• Обычных: {stats.get('regular_count', 0)}\n"
        response += f"• Общая стоимость: {stats.get('total_value', 0)} ⭐\n\n"
        response += "Теперь все пользователи могут видеть этот профиль на сайте."
        
        await message.answer(response, parse_mode="HTML")
        
    except Exception as e:
        await message.answer(f"❌ Ошибка при обновлении: {str(e)}")
        print(f"Error in cmd_update: {e}")
        import traceback
        traceback.print_exc()


@dp.message(Command("mygifts"))
async def cmd_my_gifts(message: types.Message):
    """Обработчик команды /mygifts - показывает список подарков админа для удаления"""
    if not is_admin(message.from_user.id):
        await message.answer("❌ Эта команда доступна только администратору.")
        return
    
    try:
        gifts = db.get_user_gifts(ADMIN_ID)
        
        if not gifts:
            await message.answer("📦 У вас пока нет подарков в коллекции.")
            return
        
        # Создаем inline кнопки для каждого подарка
        keyboard_buttons = []
        for gift in gifts:
            button_text = f"🗑️ {gift['name'][:30]}"
            callback_data = f"delete_{gift['id']}"
            keyboard_buttons.append([
                InlineKeyboardButton(text=button_text, callback_data=callback_data)
            ])
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
        
        await message.answer(
            f"🎁 <b>Ваши подарки ({len(gifts)}):</b>\n\n"
            "Нажмите на подарок, чтобы удалить его:",
            parse_mode="HTML",
            reply_markup=keyboard
        )
        
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")


@dp.callback_query(lambda c: c.data.startswith("delete_"))
async def handle_delete_gift(callback: types.CallbackQuery):
    """Обработчик удаления подарка"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Только админ может удалять подарки!", show_alert=True)
        return
    
    try:
        gift_id = int(callback.data.split("_")[1])
        
        # Получаем информацию о подарке перед удалением
        gifts = db.get_user_gifts(ADMIN_ID)
        gift = next((g for g in gifts if g['id'] == gift_id), None)
        
        if not gift:
            await callback.answer("❌ Подарок не найден!", show_alert=True)
            return
        
        # Удаляем подарок
        success = db.delete_gift(gift_id, ADMIN_ID)
        
        if success:
            await callback.answer(f"✅ Подарок '{gift['name']}' удален!", show_alert=True)
            
            # Обновляем список подарков
            gifts = db.get_user_gifts(ADMIN_ID)
            
            if not gifts:
                await callback.message.edit_text("📦 Все подарки удалены. Коллекция пуста.")
            else:
                # Обновляем кнопки
                keyboard_buttons = []
                for g in gifts:
                    button_text = f"🗑️ {g['name'][:30]}"
                    callback_data = f"delete_{g['id']}"
                    keyboard_buttons.append([
                        InlineKeyboardButton(text=button_text, callback_data=callback_data)
                    ])
                
                keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
                
                await callback.message.edit_text(
                    f"🎁 <b>Ваши подарки ({len(gifts)}):</b>\n\n"
                    "Нажмите на подарок, чтобы удалить его:",
                    parse_mode="HTML",
                    reply_markup=keyboard
                )
        else:
            await callback.answer("❌ Не удалось удалить подарок!", show_alert=True)
            
    except Exception as e:
        await callback.answer(f"❌ Ошибка: {str(e)}", show_alert=True)


@dp.message(lambda message: message.web_app_data)
async def handle_web_app_data(message: types.Message):
    """Обработчик данных от веб-приложения"""
    try:
        data = message.web_app_data.data
        
        await message.answer(
            f"✅ <b>Получены данные:</b>\n\n"
            f"<code>{data}</code>",
            parse_mode="HTML"
        )
        
        print(f"Получены данные от пользователя {message.from_user.id}: {data}")
        
    except Exception as e:
        await message.answer(f"❌ Ошибка при обработке данных: {str(e)}")
        print(f"Ошибка обработки web_app_data: {e}")


@dp.message()
async def handle_gift_link(message: types.Message):
    """Обработчик сообщений - парсит ссылки на подарки (только для админа)"""
    if not message.text:
        return
    
    # Проверяем, является ли сообщение ссылкой на подарок
    if not gift_parser.is_gift_link(message.text):
        if is_admin(message.from_user.id):
            await message.answer(
                "❓ Не могу распознать эту ссылку.\n\n"
                "Отправь мне ссылку на подарок Telegram в формате:\n"
                "https://t.me/nft/GiftName-12345"
            )
        return
    
    # Только админ может добавлять подарки
    if not is_admin(message.from_user.id):
        await message.answer(
            "❌ Только администратор может добавлять подарки в коллекцию."
        )
        return
    
    # Показываем что бот работает
    processing_msg = await message.answer("⏳ Обрабатываю подарок...")
    
    try:
        # Используем контекстный менеджер для парсера
        async with gift_parser as parser:
            # Парсим ссылку
            gift_data = await parser.parse_gift_link(message.text)
            
            if not gift_data.get('success'):
                await processing_msg.edit_text(
                    f"❌ Ошибка: {gift_data.get('error', 'Не удалось распарсить ссылку')}"
                )
                return
            
            # Сохраняем подарок в базу (всегда под ADMIN_ID)
            gift_id = db.add_gift(ADMIN_ID, gift_data)
            
            if gift_id:
                # Формируем красивое сообщение
                response = (
                    f"✅ <b>Подарок добавлен!</b>\n\n"
                    f"🎁 <b>{gift_data['name']}</b>\n"
                    f"📦 {gift_data['collection']}\n"
                    f"💎 Редкость: {gift_data['rarity']}\n"
                    f"⭐ Стоимость: {gift_data['value']}\n"
                )
                
                if gift_data.get('serial_number'):
                    response += f"🔢 Серийный номер: {gift_data['serial_number']}\n"
                
                response += f"\n📝 {gift_data['description']}"
                
                # Добавляем кнопку для просмотра профиля
                keyboard = InlineKeyboardMarkup(
                    inline_keyboard=[
                        [InlineKeyboardButton(
                            text="👀 Посмотреть коллекцию", 
                            web_app=WebAppInfo(url=API_URL)
                        )]
                    ]
                )
                
                await processing_msg.edit_text(response, parse_mode="HTML", reply_markup=keyboard)
            else:
                await processing_msg.edit_text(
                    "❌ Не удалось сохранить подарок. Возможно, он уже есть в вашей коллекции."
                )
                
    except Exception as e:
        await processing_msg.edit_text(
            f"❌ Произошла ошибка при обработке подарка:\n{str(e)}"
        )
        print(f"Error processing gift link: {e}")


async def main():
    """Запуск бота"""
    print(f"🤖 Бот запущен! API URL: {API_URL}")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
