from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes#, CallbackQueryHandler
import os
import asyncio
from dotenv import load_dotenv
from GSheetConection import FinanceSheetClient
#from MenuTemplate import MenuTemplate
from bvc_scraper import run_bvc_etl

token = os.getenv("TELEGRAM_BOT_TOKEN")

application = ApplicationBuilder().token(token).build() #This start the app

#Input format for what I need to process to log the transaction
#log E|fecha,item, monto_bs, tasabcv, monto_usd, total, detail, type, Cashea, TDC

async def Template(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return

    mensaje = (
        "Here is your template:\n\n"
        "<code>/log E|fecha,item, monto_bs, tasabcv, monto_usd, detail, type, Cashea, TDC</code>"
    )
    await update.message.reply_text(mensaje, parse_mode="HTML")

async def log_transaction(update:Update, context: ContextTypes.DEFAULT_TYPE):
    ## Here I will put the logic to log a transaction
    raw_payload = " ".join(context.args).strip()
    type, data = raw_payload.split("|", 1)


    claves = [ #Especifico las claves del diccionario OJO cerciorate que coincidan con lo que usara la conexion a la hoja.
        "fecha",
        "item",
        "monto_bs",
        "tasabcv",
        "monto_usd",
        "detail",
        "type",
        "Cashea",
        "TDC",
        ]

    campos = [campo.strip() for campo in data.split(",")]
    data_dict = dict(zip(claves, campos))

    finance_client = FinanceSheetClient()

    if type == "I":
        type = "Income"
    elif type == "E":
        type = "Expenses"

    finance_client.registrar_movimiento(type,data_dict)

    await update.message.reply_text("Transaction Logged Successfully")

# async def bvc_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
#     status_msg = await update.message.reply_text("⏳ Extracting BVC prices, please wait...")

#     try:
#         # Offload blocking Playwright & gspread calls to a background thread
#         result_text = await asyncio.to_thread(run_bvc_etl)
#         await status_msg.edit_text(result_text)
#     except Exception as e:
#         await status_msg.edit_text(f"❌ Error updating BVC prices: {e}")

MAX_TELEGRAM_CHARS = 4000


async def bvc_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message is None:
        return

    status_msg = await update.message.reply_text("⏳ Extracting BVC prices, please wait...")

    try:
        # Offload blocking Playwright & gspread calls to a background thread
        result_text = await asyncio.to_thread(run_bvc_etl)
        final_text = str(result_text)[:MAX_TELEGRAM_CHARS]
    except Exception as e:
        final_text = f"❌ Error updating BVC prices: {e}"[:MAX_TELEGRAM_CHARS]

    try:
        await status_msg.edit_text(final_text)
    except Exception:
        try:
            await update.message.reply_text(final_text)
        except Exception:
            pass

application.add_handler(CommandHandler("Template", Template))
application.add_handler(CommandHandler("Log", log_transaction))
application.add_handler(CommandHandler("UpdateBVC", bvc_command))
application.run_polling(allowed_updates=Update.ALL_TYPES)
