import os
import logging
from PIL import Image
import io
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes
import asyncio

# Налаштування логування
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Тимчасове сховище для даних користувачів
user_data = {}

class ImageOverlayBot:
    def __init__(self, token, overlay1_path, overlay2_path):
        self.token = token
        self.overlay1_path = overlay1_path
        self.overlay2_path = overlay2_path
        self.application = Application.builder().token(token).build()
        
        # Завантажуємо готові фото при старті
        self.overlay1 = None
        self.overlay2 = None
        self.load_overlays()
        
        # Реєстрація обробників
        self.application.add_handler(CommandHandler("start", self.start))
        self.application.add_handler(MessageHandler(filters.PHOTO, self.handle_photo))
        self.application.add_handler(CallbackQueryHandler(self.handle_callback))
        
    def load_overlays(self):
        """Завантажує готові фото для накладання"""
        try:
            self.overlay1 = Image.open(self.overlay1_path).convert('RGBA')
            self.overlay2 = Image.open(self.overlay2_path).convert('RGBA')
            logger.info("✅ Готові фото успішно завантажено")
        except Exception as e:
            logger.error(f"❌ Помилка завантаження готових фото: {e}")
            self.overlay1 = None
            self.overlay2 = None
    
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обробник команди /start"""
        welcome_message = (
            "👋 Привіт! Я бот для накладання готових зображень на ваші фото.\n\n"
            "📸 Як це працює:\n"
            "1. Надішліть мені своє фото\n"
            "2. Виберіть кольорову гаму\n"
            "3. Виберіть бажану прозорість\n"
            "4. Отримайте готове фото!\n\n"
            "💡 Готові зображення вже завантажено в бота\n"
            "🎨 Підтримуються формати: JPG, PNG"
        )
        
        # Показуємо прев'ю готових фото
        keyboard = [
            [InlineKeyboardButton("📸 Подивитись готові фото", callback_data="show_overlays")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(welcome_message, reply_markup=reply_markup)
    
    async def show_overlays_preview(self, query):
        """Показує прев'ю готових фото"""
        if self.overlay1 and self.overlay2:
            # Зберігаємо прев'ю в тимчасові файли
            preview1 = io.BytesIO()
            preview2 = io.BytesIO()
            
            # Зменшуємо розмір для прев'ю
            preview_img1 = self.overlay1.copy()
            preview_img2 = self.overlay2.copy()
            
            preview_img1.thumbnail((300, 300), Image.Resampling.LANCZOS)
            preview_img2.thumbnail((300, 300), Image.Resampling.LANCZOS)
            
            preview_img1.save(preview1, format='PNG')
            preview_img2.save(preview2, format='PNG')
            
            preview1.seek(0)
            preview2.seek(0)
            
            # Відправляємо прев'ю
            await query.message.reply_photo(
                photo=InputFile(preview1, filename="overlay1.png"),
                caption="🖼️ чорно-червоне"
            )
            await query.message.reply_photo(
                photo=InputFile(preview2, filename="overlay2.png"),
                caption="🖼️ черовне-чорне"
            )
            
            await query.message.reply_text(
                "Тепер надішліть своє фото, на яке потрібно накласти одне з цих зображень"
            )
        else:
            await query.message.reply_text("❌ Помилка: готові фото не завантажено")
    
    async def handle_photo(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обробник отриманих фотографій від користувача"""
        user_id = update.effective_user.id
        
        # Завантажуємо фото користувача
        photo_file = await update.message.photo[-1].get_file()
        photo_bytes = await photo_file.download_as_bytearray()
        
        # Зберігаємо фото користувача
        user_data[user_id] = {'user_photo': photo_bytes}
        
        # Показуємо вибір готових фото
        keyboard = [
            [
                InlineKeyboardButton("🖼️ Готове фото #1", callback_data="select_overlay_1"),
                InlineKeyboardButton("🖼️ Готове фото #2", callback_data="select_overlay_2")
            ],
            [
                InlineKeyboardButton("👁️ Подивитись фото ще раз", callback_data="show_overlays")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "✅ Ваше фото отримано!\n\n"
            "Тепер виберіть, яке готове фото накласти зверху:",
            reply_markup=reply_markup
        )
    
    async def handle_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обробник натискань кнопок"""
        query = update.callback_query
        await query.answer()
        
        user_id = update.effective_user.id
        callback_data = query.data
        
        if callback_data == "show_overlays":
            await self.show_overlays_preview(query)
            
        elif callback_data in ["select_overlay_1", "select_overlay_2"]:
            # Зберігаємо вибір користувача
            overlay_choice = 1 if callback_data == "select_overlay_1" else 2
            user_data[user_id]['overlay_choice'] = overlay_choice
            
            # Показуємо вибір прозорості
            keyboard = [
                [
                    InlineKeyboardButton("50%", callback_data="opacity_50"),
                    InlineKeyboardButton("60%", callback_data="opacity_60"),
                    InlineKeyboardButton("70%", callback_data="opacity_70")
                ],
                [
                    InlineKeyboardButton("40%", callback_data="opacity_40"),
                    InlineKeyboardButton("80%", callback_data="opacity_80"),
                    InlineKeyboardButton("Свій %", callback_data="opacity_custom")
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(
                f"✅ Вибрано готове фото #{overlay_choice}\n\n"
                "Тепер виберіть прозорість накладання:",
                reply_markup=reply_markup
            )
            
        elif callback_data.startswith("opacity_"):
            # Обробка вибору прозорості
            if callback_data == "opacity_custom":
                await query.edit_message_text(
                    "Будь ласка, введіть бажаний відсоток прозорості (від 0 до 100):"
                )
                context.user_data['waiting_for_opacity'] = True
                return
            
            opacity = int(callback_data.split('_')[1])
            await self.process_images(user_id, query, opacity)
    
    async def process_images(self, user_id, query, opacity_percent):
        """Обробка зображень та накладання"""
        try:
            # Перевіряємо наявність даних
            if user_id not in user_data:
                await query.edit_message_text("❌ Помилка: дані не знайдено. Спробуйте ще раз.")
                return
            
            # Отримуємо фото користувача
            user_photo_bytes = user_data[user_id]['user_photo']
            overlay_choice = user_data[user_id]['overlay_choice']
            
            # Вибираємо потрібне готове фото
            if overlay_choice == 1:
                overlay = self.overlay1.copy()
                overlay_name = "Готове фото #1"
            else:
                overlay = self.overlay2.copy()
                overlay_name = "Готове фото #2"
            
            # Конвертуємо фото користувача в PIL Image
            background = Image.open(io.BytesIO(user_photo_bytes))
            
            # Конвертуємо в RGBA якщо потрібно
            if background.mode != 'RGBA':
                background = background.convert('RGBA')
            
            # Змінюємо розмір готового фото під фон
            bg_width, bg_height = background.size
            
            # Розмір готового фото - 1/5 від ширини фону (20%)
            overlay_width = int(bg_width * 0.2)
            overlay_height = int(overlay.height * (overlay_width / overlay.width))
            
            # Якщо висота більша за фон, зменшуємо пропорційно
            if overlay_height > bg_height:
                overlay_height = int(bg_height * 0.2)
                overlay_width = int(overlay.width * (overlay_height / overlay.height))
            
            # Змінюємо розмір готового фото
            overlay = overlay.resize((overlay_width, overlay_height), Image.Resampling.LANCZOS)
            
            # Змінюємо прозорість
            overlay_with_opacity = self.change_opacity(overlay, opacity_percent / 100)
            
            # Розміщуємо в правому нижньому кутку з відступом
            padding = 20
            position = (bg_width - overlay_width - padding, bg_height - overlay_height - padding)
            
            # Накладаємо зображення
            background.paste(overlay_with_opacity, position, overlay_with_opacity)
            
            # Конвертуємо назад в RGB для збереження як JPG
            result = background.convert('RGB')
            
            # Оптимізуємо розмір
            output = io.BytesIO()
            result.save(output, format='JPEG', quality=85, optimize=True)
            output.seek(0)
            
            # Отримуємо розмір файлу
            file_size_kb = output.getbuffer().nbytes / 1024
            
            # Очищаємо тимчасові дані
            del user_data[user_id]
            
            # Відправляємо результат
            await query.edit_message_text("✅ Обробка завершена! Зачекайте секунду...")
            await query.message.reply_photo(
                photo=output,
                caption=(
                    f"✅ Готово!\n\n"
                    f"📌 Використано: {overlay_name}\n"
                    f"🎨 Прозорість: {opacity_percent}%\n"
                    f"📏 Розмір накладки: {overlay_width}x{overlay_height}px\n"
                    f"💾 Розмір файлу: {file_size_kb:.1f} KB\n\n"
                    f"🔄 Щоб зробити ще одне фото, просто надішліть нове фото"
                )
            )
            
        except Exception as e:
            logger.error(f"Помилка при обробці: {e}")
            await query.edit_message_text(
                "❌ Сталася помилка при обробці фото.\n"
                "Будь ласка, переконайтеся, що фото в правильному форматі, і спробуйте ще раз."
            )
            # Очищаємо тимчасові дані
            if user_id in user_data:
                del user_data[user_id]
    
    def change_opacity(self, image, opacity):
        """Змінює прозорість зображення"""
        if opacity >= 1.0:
            return image
        
        # Створюємо копію зображення
        transparent_image = image.copy()
        
        # Отримуємо дані альфа-каналу
        if transparent_image.mode == 'RGBA':
            alpha = transparent_image.split()[3]
            # Змінюємо прозорість
            alpha = alpha.point(lambda p: int(p * opacity))
            # Застосовуємо новий альфа-канал
            transparent_image.putalpha(alpha)
        
        return transparent_image
    
    async def handle_text(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обробник текстових повідомлень для користувацької прозорості"""
        if context.user_data.get('waiting_for_opacity'):
            try:
                opacity = int(update.message.text)
                if 0 <= opacity <= 100:
                    user_id = update.effective_user.id
                    if user_id in user_data:
                        # Створюємо фейковий query для обробки
                        class FakeQuery:
                            def __init__(self, message):
                                self.message = message
                            async def answer(self):
                                pass
                            async def edit_message_text(self, text):
                                await self.message.reply_text(text)
                        
                        fake_query = FakeQuery(update.message)
                        await self.process_images(user_id, fake_query, opacity)
                    else:
                        await update.message.reply_text(
                            "❌ Помилка: спочатку надішліть фото та виберіть накладку"
                        )
                else:
                    await update.message.reply_text("❌ Будь ласка, введіть число від 0 до 100")
            except ValueError:
                await update.message.reply_text("❌ Будь ласка, введіть коректне число")
            
            context.user_data['waiting_for_opacity'] = False
    
    def run(self):
        """Запуск бота"""
        # Додаємо обробник текстових повідомлень
        self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_text))
        
        print("🤖 Бот запущено...")
        print(f"📁 Готове фото #1: {self.overlay1_path}")
        print(f"📁 Готове фото #2: {self.overlay2_path}")
        self.application.run_polling(allowed_updates=Update.ALL_TYPES)

# ==================== НАЛАШТУВАННЯ ====================
# Токен вашого бота (отримайте від @BotFather)
BOT_TOKEN = "8650416275:AAGqsgoIoAFKV4bqXpBeCdVCL_BSQIDrvho"

# Шляхи до готових фото
OVERLAY_1_PATH = "overlay1.png"
OVERLAY_2_PATH = "overlay2.png"

# ==================== ЗАПУСК ====================
if __name__ == "__main__":
    # Перевіряємо наявність необхідних бібліотек
    try:
        from PIL import Image
        import telegram
    except ImportError:
        print("❌ Встановіть необхідні бібліотеки:")
        print("pip install python-telegram-bot pillow")
        exit(1)
    
    # Перевіряємо наявність готових фото
    if not os.path.exists(OVERLAY_1_PATH):
        print(f"❌ Файл {OVERLAY_1_PATH} не знайдено!")
        print("Будь ласка, додайте готові фото в ту ж папку, де знаходиться бот")
        exit(1)
    
    if not os.path.exists(OVERLAY_2_PATH):
        print(f"❌ Файл {OVERLAY_2_PATH} не знайдено!")
        print("Будь ласка, додайте готові фото в ту ж папку, де знаходиться бот")
        exit(1)
    
    # Запускаємо бота
    bot = ImageOverlayBot(BOT_TOKEN, OVERLAY_1_PATH, OVERLAY_2_PATH)
    bot.run()