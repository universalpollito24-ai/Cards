import asyncio
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from telethon import TelegramClient, events, Button
from datetime import datetime
import pytz
import traceback
from validators import DuplicateCardChecker, luhn_check
from defs import extract_cards, fetch_bin_data 

# Configuración de logs
logging.basicConfig(filename="timestamps.log", level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

# Configuración del bot
API_ID = 22855641
API_HASH = "6503e59a7a3fd10c38fbe4310dbf98d5"
SEND_CHAT = -1003342534044
BOT_TOKEN = "8672650823:AAGFvGu1UD8tijmv9xLRMDNFulhu98T2ZrU"

client = TelegramClient("session", API_ID, API_HASH)
bot_client = TelegramClient("bot_session", API_ID, API_HASH).start(bot_token=BOT_TOKEN)

# Inicialización de validadores y procesadores
duplicate_checker = DuplicateCardChecker()
executor = ThreadPoolExecutor(max_workers=15)

async def send_message(chat_id, message, buttons=None, file=None):
    """Envía un mensaje al chat con manejo de errores."""
    try:
        await bot_client.send_message(chat_id, message, buttons=buttons, link_preview=False, parse_mode="HTML", file=file)
    except Exception as e:
        logging.error(f"Error enviando mensaje a {chat_id}: {e}")
        print(f"[ERROR] No se pudo enviar mensaje: {e}")

@client.on(events.NewMessage)
async def process_message(event):
    """Procesa mensajes entrantes y envía solo la primera tarjeta de cada BIN."""
    text = event.raw_text or ""
    source_name = event.chat.title if event.chat else "Desconocido"

    extracted_cards = extract_cards(text)
    bin_seen = set()

    for card_info in extracted_cards:
        cc = re.sub(r"\D", "", card_info["card"])
        mes, ano, cvv = card_info["month"], card_info["year"], card_info["cvv"]

        if not (13 <= len(cc) <= 19):
            print(f"❌ Tarjeta inválida detectada y descartada: {cc}")
            continue

        bin_number = cc[:6]

        if bin_number in bin_seen:
            print(f"⚠️ Se detectaron múltiples tarjetas del mismo BIN {bin_number}, solo se enviará la primera.")
            continue

        bin_seen.add(bin_number)

        if not cc.startswith(("3", "4", "5", "6")):
            print(f"❌ Tarjeta descartada porque no empieza con 3, 4, 5 o 6: {cc}")
            continue

        if not luhn_check(cc):
            print(f"❌ Tarjeta no pasó Luhn y fue descartada: {cc}")
            continue

        current_year = datetime.now().year
        current_month = datetime.now().month
        if not (current_year <= int(ano) <= current_year + 10):
            print(f"❌ Tarjeta con año inválido detectada y descartada: {cc}")
            continue
        if int(ano) == current_year and int(mes) < current_month:
            print(f"❌ Tarjeta expirada descartada: {cc}")
            continue

        if not duplicate_checker.is_valid(cc):
            print(f"❌ Tarjeta duplicada detectada y descartada: {cc}")
            continue

        tz = pytz.timezone('America/Bogota')
        now = datetime.now(tz)
        date = now.strftime("%Y-%m-%d")
        time_str = now.strftime("%I:%M:%S %p")

        bin_data = await asyncio.get_event_loop().run_in_executor(executor, fetch_bin_data, bin_number)

        if bin_data.get('brand', 'Desconocido') == "Desconocido" and \
           bin_data.get('level', 'Desconocido') == "Desconocido" and \
           bin_data.get('type', 'Desconocido') == "Desconocido":
            print(f"[{date} {time_str}] ❌ BIN desconocido, tarjeta descartada: {cc} | Origen: {source_name}")
            continue

        country_flag = bin_data.get('country_flag', '')
        country_name = bin_data.get('country_name', 'Desconocido')
        brand = f"{bin_data.get('level', 'STANDARD')} - {bin_data.get('type', '')} - {bin_data.get('brand', '')}".upper().strip(" -")
        bank = bin_data.get('bank', 'Desconocido')
        batch_id = f"B{bin_number}"
        extra = f"{cc[:-4]}xxxx|{mes}|{ano}|rnd"

        message = (
            f"<b>[{country_flag}]</b> 𝙔𝙐𝙎𝙀𝙋𝙀 𝙎𝘾𝙍𝘼𝙋𝙋𝙀𝙍 <b>- [#{batch_id}]</b>\n"
            f"<b>━━━━━━━━╰☆╮━━━━━━━━</b>\n"
            f"<b>Card ⤿</b> <code>{cc}|{mes}|{ano}|{cvv}</code>\n"
            f"<b>Status ⤿ Approved ✅</b>\n"
            f"<b>Keyword ⤿ Succeeded!</b>\n"
            f"<b>━━━━━━━━╰☆╮━━━━━━━━</b>\n"
            f"<b>Country ⤿</b> <code>{country_name}</code> <b>[{country_flag}]</b>\n"
            f"<b>Brand ⤿</b> <code>{brand}</code>\n"
            f"<b>Bank ⤿</b> <code>{bank}</code>\n"
            f"<b>━━━━━━━━╰☆╮━━━━━━━━</b>\n"
            f"<b>糸 Extrapolated Extra:</b>\n"
            f"<b>⤿</b> <code>{extra}</code>\n"
            f"<b>━━━━━━━━╰☆╮━━━━━━━━</b>"
        )

        print(f"[{date} {time_str}] ✅ Tarjeta enviada: {cc}|{mes}|{ano}|{cvv} | Origen: {source_name}")

        buttons = [
            Button.url("🔴 Owner", "https://t.me/AboutMePollixUnivers"),
            Button.url("🟢 Referencias", "https://t.me/+lX5ndHgBOiJlZWVh")
        ]
        image_url = "https://i.ibb.co/7xw9PBXD/1245176.jpg"
        await send_message(SEND_CHAT, message, buttons=buttons, file=image_url)

# Iniciar el bot
client.start()
client.run_until_disconnected()
