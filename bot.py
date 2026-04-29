import json
import os
from io import BytesIO
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.error import TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)
from PIL import Image, ImageDraw, ImageFont


load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
CHANNEL_ID = os.getenv("CHANNEL_ID", "").strip()
OWNER_ID = os.getenv("OWNER_ID", "").strip()
START_NUMBER = int(os.getenv("START_NUMBER", "0"))
STATE_FILE = Path(os.getenv("STATE_FILE", "state.json"))
MAX_CAPTION_LENGTH = 1024
MAX_HISTORY_ITEMS = 50
WATERMARK_TEXT = "REFERENCIAS DOXER PERU 🇵🇪"
DEFAULT_TEMPLATES = {
    "osiptel": "ENTREGA NUMEROS OSIPTEL. ✞",
    "ficha": "ENTREGA FICHA Y NUMEROS OSIPTEL. ✞",
    "sms": "ENTREGA SMS WHATSAPP. ✞",
    "whatsapp": "ENTREGA SMS WHATSAPP. ✞",
}

FIXED_FOOTER = """💠DESEAS EL SERVICIO?!
💠MAS SERVICIOS: @ServiciosDoxer
💠ESCRIBEME: @PeruDoxer"""
FIXED_SERVICE = "VENTA"


def load_state() -> dict:
    if STATE_FILE.exists():
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    else:
        state = {}

    state.setdefault("last_number", START_NUMBER)
    state.setdefault("footer", FIXED_FOOTER)
    state.setdefault("history", [])
    state.setdefault("templates", {})
    for name, detail in DEFAULT_TEMPLATES.items():
        state["templates"].setdefault(name, detail)
    return state


def save_state(state: dict) -> None:
    STATE_FILE.write_text(
        json.dumps(state, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def is_allowed(update: Update) -> bool:
    if not OWNER_ID:
        return True
    user = update.effective_user
    return bool(user and str(user.id) == OWNER_ID)


def escape_html(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def parse_caption(caption: str) -> str:
    text = " ".join(caption.strip().split()).upper()
    corrections = {
        "ENTREGA NUMERO OSIPTEL": "ENTREGA NUMEROS OSIPTEL. ✞",
        "ENTREGA NUMEROS OSIPTEL": "ENTREGA NUMEROS OSIPTEL. ✞",
        "ENTREGA FICHA NUMEROS OSIPTEL": "ENTREGA FICHA Y NUMEROS OSIPTEL. ✞",
        "ENTREGA FICHA Y NUMEROS OSIPTEL": "ENTREGA FICHA Y NUMEROS OSIPTEL. ✞",
        "ENTREGA SMS WHATSAPP": "ENTREGA SMS WHATSAPP. ✞",
        "ENTREGA WHATSAPP": "ENTREGA SMS WHATSAPP. ✞",
    }
    return corrections.get(text.rstrip(". ✞"), corrections.get(text, text))


def resolve_detail(text: str, state: dict) -> str:
    detail = parse_caption(text)
    template = state["templates"].get(detail.lower())
    return template if template else detail


def image_bytes(data: bytes) -> BytesIO:
    bio = BytesIO(data)
    bio.name = "referencia.jpg"
    bio.seek(0)
    return bio


def get_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    font_paths = [
        "C:/Windows/Fonts/seguiemj.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ]
    for font_path in font_paths:
        if Path(font_path).exists():
            return ImageFont.truetype(font_path, size=size)
    return ImageFont.load_default()


def add_watermark(raw_photo: bytes) -> bytes:
    image = Image.open(BytesIO(raw_photo)).convert("RGBA")
    width, height = image.size
    bar_height = max(74, int(height * 0.095))

    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.rectangle((0, 0, width, bar_height), fill=(10, 23, 38, 255))

    font_size = max(22, int(width * 0.045))
    font = get_font(font_size)
    text = WATERMARK_TEXT
    margin_x = max(16, int(width * 0.035))

    while font_size > 14:
        font = get_font(font_size)
        bbox = draw.textbbox((0, 0), text, font=font)
        if bbox[2] - bbox[0] <= width - (margin_x * 2):
            break
        font_size -= 2

    bbox = draw.textbbox((0, 0), text, font=font)
    text_height = bbox[3] - bbox[1]
    y = int((bar_height - text_height) / 2) - bbox[1]
    draw.text((margin_x, y), text, font=font, fill=(205, 154, 255, 255))

    watermarked = Image.alpha_composite(image, overlay).convert("RGB")
    output = BytesIO()
    watermarked.save(output, format="JPEG", quality=92, optimize=True)
    return output.getvalue()


async def download_photo_bytes(
    context: ContextTypes.DEFAULT_TYPE, file_id: str
) -> bytes:
    photo_file = await context.bot.get_file(file_id)
    raw_photo = await photo_file.download_as_bytearray()
    return bytes(raw_photo)


def build_caption(number: int, detail: str, footer: str) -> str:
    first_line = f"[#{number} {FIXED_SERVICE}]"
    if detail:
        first_line = f"{first_line} {detail}"
    return f"{first_line}\n{footer}"


def build_bold_caption(number: int, detail: str, footer: str) -> str:
    plain_caption = build_caption(number, detail, footer)
    return f"<b>{escape_html(plain_caption)}</b>"


def validate_caption_length(plain_caption: str) -> str | None:
    if len(plain_caption) <= MAX_CAPTION_LENGTH:
        return None
    extra = len(plain_caption) - MAX_CAPTION_LENGTH
    return (
        "El texto esta muy largo para una foto de Telegram. "
        f"Recorta {extra} caracteres e intenta otra vez."
    )


def confirmation_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("Publicar", callback_data="publish"),
                InlineKeyboardButton("Editar texto", callback_data="edit_text"),
            ],
            [InlineKeyboardButton("Cancelar", callback_data="cancel")],
        ]
    )


def template_keyboard(state: dict) -> InlineKeyboardMarkup:
    names = list(state["templates"].keys())[:12]
    rows = []
    for index in range(0, len(names), 2):
        rows.append(
            [
                InlineKeyboardButton(
                    names[index].upper(), callback_data=f"template:{names[index]}"
                ),
                *(
                    [
                        InlineKeyboardButton(
                            names[index + 1].upper(),
                            callback_data=f"template:{names[index + 1]}",
                        )
                    ]
                    if index + 1 < len(names)
                    else []
                ),
            ]
        )
    rows.append([InlineKeyboardButton("Cancelar", callback_data="cancel")])
    return InlineKeyboardMarkup(rows)


async def show_next_step(
    query_or_message,
    context: ContextTypes.DEFAULT_TYPE,
    pending: dict,
    state: dict,
) -> None:
    caption = pending.get("original_caption", "")
    if not caption.strip():
        await query_or_message.reply_photo(
            photo=image_bytes(pending["photo_bytes"]),
            caption="Elige una plantilla o mandame el texto para esta foto.",
            reply_markup=template_keyboard(state),
        )
        return

    detail = resolve_detail(caption, state)
    plain_caption = build_caption(pending["number"], detail, state["footer"])
    length_error = validate_caption_length(plain_caption)
    if length_error:
        await query_or_message.reply_text(length_error)
        return

    formatted_caption = build_bold_caption(pending["number"], detail, state["footer"])
    pending.update(
        {
            "detail": detail,
            "plain_caption": plain_caption,
            "caption": formatted_caption,
        }
    )
    await query_or_message.reply_photo(
        photo=image_bytes(pending["photo_bytes"]),
        caption=f"<b>Vista previa:</b>\n\n{formatted_caption}",
        parse_mode=ParseMode.HTML,
        reply_markup=confirmation_keyboard(),
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update):
        return

    state = load_state()
    next_number = state["last_number"] + 1
    await update.message.reply_text(
        "Listo. Mandame una foto con caption asi:\n\n"
        "ENTREGA FICHA Y NUMEROS OSIPTEL. ✞\n\n"
        f"La proxima referencia sera #{next_number}.\n\n"
        "Comandos utiles:\n"
        "/estado\n"
        "/setnumero 673\n"
        "/setpie texto nuevo"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update):
        return

    await update.message.reply_text(
        "Comandos del bot:\n\n"
        "/estado - ver proximo numero y texto fijo\n"
        "/ultimas - ver ultimas referencias\n"
        "/setnumero 673 - ajustar el ultimo numero publicado\n"
        "/agregarplantilla osiptel ENTREGA NUMEROS OSIPTEL. ✞\n"
        "/editarplantilla osiptel ENTREGA NUMEROS OSIPTEL. ✞\n"
        "/plantillas - ver plantillas guardadas\n"
        "/usarplantilla - mostrar botones de plantillas\n"
        "/verplantilla osiptel - previsualizar una plantilla\n"
        "/borrarplantilla osiptel - borrar una plantilla\n"
        "/setpie texto - cambiar texto fijo de abajo\n"
        "/borrarultima - borrar la ultima publicacion del canal\n"
        "/cancelar - cancelar publicacion pendiente\n"
        "/id - ver tu ID de Telegram"
    )


async def my_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if user:
        await update.message.reply_text(f"Tu ID es: {user.id}")


async def set_number(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update):
        return

    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text(
            "Usa el comando asi: /setnumero 673\n"
            "Si tu ultima referencia fue 673, la proxima sera 674."
        )
        return

    state = load_state()
    state["last_number"] = int(context.args[0])
    save_state(state)
    await update.message.reply_text(
        f"Guardado. La proxima referencia sera #{state['last_number'] + 1}."
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update):
        return

    state = load_state()
    await update.message.reply_text(
        f"Proxima referencia: #{state['last_number'] + 1}\n"
        f"Canal configurado: {CHANNEL_ID}\n\n"
        f"Texto fijo actual:\n{state['footer']}"
    )


async def set_footer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update):
        return

    parts = update.message.text.split(maxsplit=1)
    footer = parts[1].strip() if len(parts) > 1 else ""
    if not footer:
        await update.message.reply_text(
            "Usa el comando asi:\n\n"
            "/setpie 💠DESEAS EL SERVICIO?!\n"
            "💠MAS SERVICIOS: @ServiciosDoxer\n"
            "💠ESCRIBEME: @PeruDoxer"
        )
        return

    state = load_state()
    state["footer"] = footer
    save_state(state)
    await update.message.reply_text(f"Texto fijo actualizado:\n\n{footer}")


async def set_template(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update):
        return

    parts = update.message.text.split(maxsplit=2)
    if len(parts) < 3:
        await update.message.reply_text(
            "Usa el comando asi:\n\n"
            "/plantilla osiptel ENTREGA NUMEROS OSIPTEL. ✞\n\n"
            "Luego mandas una foto con caption: osiptel"
        )
        return

    name = parts[1].strip().lower()
    detail = parse_caption(parts[2])
    state = load_state()
    state["templates"][name] = detail
    save_state(state)
    await update.message.reply_text(
        f"Plantilla guardada.\n\n{name} = {detail}"
    )


async def list_templates(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update):
        return

    state = load_state()
    templates = state["templates"]
    if not templates:
        await update.message.reply_text("Todavia no tienes plantillas guardadas.")
        return

    lines = ["Plantillas:"]
    for name, detail in sorted(templates.items()):
        lines.append(f"{name} = {detail}")
    await update.message.reply_text("\n".join(lines))


async def use_template_buttons(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    if not is_allowed(update):
        return

    pending = context.user_data.get("pending_post")
    if not pending:
        await update.message.reply_text(
            "Primero mandame una foto sin caption, o una foto y luego usa este comando."
        )
        return

    state = load_state()
    await update.message.reply_text(
        "Elige una plantilla:",
        reply_markup=template_keyboard(state),
    )


async def view_template(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update):
        return

    if not context.args:
        await update.message.reply_text("Usa el comando asi: /verplantilla osiptel")
        return

    name = context.args[0].strip().lower()
    state = load_state()
    detail = state["templates"].get(name)
    if not detail:
        await update.message.reply_text(f"No encontre la plantilla: {name}")
        return

    next_number = state["last_number"] + 1
    preview = build_bold_caption(next_number, detail, state["footer"])
    await update.message.reply_text(
        f"<b>Vista previa de {escape_html(name)}:</b>\n\n{preview}",
        parse_mode=ParseMode.HTML,
    )


async def delete_template(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update):
        return

    if not context.args:
        await update.message.reply_text("Usa el comando asi: /borrarplantilla osiptel")
        return

    name = context.args[0].strip().lower()
    state = load_state()
    removed = state["templates"].pop(name, None)
    if not removed:
        await update.message.reply_text(f"No encontre la plantilla: {name}")
        return

    save_state(state)
    await update.message.reply_text(f"Borre la plantilla: {name}")


async def last_posts(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update):
        return

    state = load_state()
    history = state["history"][-5:]
    if not history:
        await update.message.reply_text("Todavia no hay referencias publicadas.")
        return

    lines = ["Ultimas referencias:"]
    for item in reversed(history):
        lines.append(f"#{item['number']} - {item['detail']}")
    await update.message.reply_text("\n".join(lines))


async def request_delete_last(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    if not is_allowed(update):
        return

    state = load_state()
    history = state["history"]
    if not history:
        await update.message.reply_text("No hay publicaciones guardadas para borrar.")
        return

    last = history[-1]
    keyboard = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("Si, borrar", callback_data="delete_last_confirm"),
                InlineKeyboardButton("No", callback_data="delete_last_cancel"),
            ]
        ]
    )
    await update.message.reply_text(
        f"Quieres borrar la ultima publicacion del canal?\n\n"
        f"#{last['number']} - {last['detail']}",
        reply_markup=keyboard,
    )


async def cancel_pending(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update):
        return

    context.user_data.pop("pending_post", None)
    context.user_data.pop("awaiting_edit_text", None)
    await update.message.reply_text("Listo, cancele la publicacion pendiente.")


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update):
        return

    message = update.message
    caption = message.caption or ""
    state = load_state()
    next_number = state["last_number"] + 1
    photo_file_id = message.photo[-1].file_id
    raw_photo = await download_photo_bytes(context, photo_file_id)
    watermarked_photo = add_watermark(raw_photo)

    context.user_data["pending_post"] = {
        "photo_file_id": photo_file_id,
        "photo_bytes": watermarked_photo,
        "number": next_number,
        "original_caption": caption,
    }

    await show_next_step(
        message,
        context,
        context.user_data["pending_post"],
        state,
    )


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_allowed(update):
        return

    if not context.user_data.get("awaiting_edit_text"):
        pending = context.user_data.get("pending_post")
        if pending and "caption" not in pending:
            state = load_state()
            detail = resolve_detail(update.message.text, state)
            plain_caption = build_caption(pending["number"], detail, state["footer"])
            length_error = validate_caption_length(plain_caption)
            if length_error:
                await update.message.reply_text(length_error)
                return

            formatted_caption = build_bold_caption(
                pending["number"], detail, state["footer"]
            )
            pending.update(
                {
                    "detail": detail,
                    "plain_caption": plain_caption,
                    "caption": formatted_caption,
                }
            )
            await update.message.reply_photo(
                photo=image_bytes(pending["photo_bytes"]),
                caption=f"<b>Vista previa:</b>\n\n{formatted_caption}",
                parse_mode=ParseMode.HTML,
                reply_markup=confirmation_keyboard(),
            )
            return

        await update.message.reply_text("Mandame una foto para preparar una referencia.")
        return

    pending = context.user_data.get("pending_post")
    if not pending:
        context.user_data.pop("awaiting_edit_text", None)
        await update.message.reply_text(
            "No encontre una publicacion pendiente. Mandame la foto otra vez."
        )
        return

    state = load_state()
    detail = resolve_detail(update.message.text, state)
    plain_caption = build_caption(pending["number"], detail, state["footer"])
    length_error = validate_caption_length(plain_caption)
    if length_error:
        await update.message.reply_text(length_error)
        return

    formatted_caption = build_bold_caption(pending["number"], detail, state["footer"])
    pending["detail"] = detail
    pending["plain_caption"] = plain_caption
    pending["caption"] = formatted_caption
    context.user_data["awaiting_edit_text"] = False

    await update.message.reply_photo(
        photo=image_bytes(pending["photo_bytes"]),
        caption=f"<b>Vista previa corregida:</b>\n\n{formatted_caption}",
        parse_mode=ParseMode.HTML,
        reply_markup=confirmation_keyboard(),
    )


async def handle_confirmation(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    if not is_allowed(update):
        return

    query = update.callback_query
    await query.answer()

    if query.data == "cancel":
        context.user_data.pop("pending_post", None)
        context.user_data.pop("awaiting_edit_text", None)
        if query.message.photo:
            await query.edit_message_caption("Cancelado. No publique nada.")
        else:
            await query.edit_message_text("Cancelado. No publique nada.")
        return

    if query.data.startswith("template:"):
        pending = context.user_data.get("pending_post")
        if not pending:
            await query.edit_message_text(
                "No encontre una foto pendiente. Mandame la foto otra vez."
            )
            return

        template_name = query.data.split(":", 1)[1]
        state = load_state()
        detail = state["templates"].get(template_name)
        if not detail:
            await query.answer("No encontre esa plantilla.", show_alert=True)
            return

        plain_caption = build_caption(pending["number"], detail, state["footer"])
        length_error = validate_caption_length(plain_caption)
        if length_error:
            await query.message.reply_text(length_error)
            return

        formatted_caption = build_bold_caption(
            pending["number"], detail, state["footer"]
        )
        pending.update(
            {
                "detail": detail,
                "plain_caption": plain_caption,
                "caption": formatted_caption,
            }
        )

        await query.message.reply_photo(
            photo=image_bytes(pending["photo_bytes"]),
            caption=f"<b>Vista previa:</b>\n\n{formatted_caption}",
            parse_mode=ParseMode.HTML,
            reply_markup=confirmation_keyboard(),
        )
        return

    if query.data == "delete_last_cancel":
        await query.edit_message_text("Listo, no borre nada.")
        return

    if query.data == "delete_last_confirm":
        state = load_state()
        history = state["history"]
        if not history:
            await query.edit_message_text("No hay publicaciones guardadas para borrar.")
            return

        last = history.pop()
        try:
            await context.bot.delete_message(
                chat_id=CHANNEL_ID,
                message_id=last["message_id"],
            )
        except TelegramError as error:
            history.append(last)
            save_state(state)
            await query.edit_message_text(
                "No pude borrar esa publicacion. Revisa que el bot siga como "
                f"administrador del canal.\n\nDetalle: {error}"
            )
            return

        if state["last_number"] == last["number"]:
            state["last_number"] = last["number"] - 1
        save_state(state)
        await query.edit_message_text(f"Borre la referencia #{last['number']}.")
        return

    if query.data == "edit_text":
        if not context.user_data.get("pending_post"):
            await query.edit_message_caption(
                "No encontre una publicacion pendiente. Mandame la foto otra vez."
            )
            return

        context.user_data["awaiting_edit_text"] = True
        await query.message.reply_text(
            "Enviame solo el texto nuevo. Ejemplo:\n\n"
            "ENTREGA NUMEROS OSIPTEL. ✞"
        )
        return

    pending = context.user_data.get("pending_post")
    if not pending:
        await query.edit_message_caption(
            "No encontre una publicacion pendiente. Mandame la foto otra vez."
        )
        return

    if "caption" not in pending:
        await query.answer("Primero elige una plantilla o manda el texto.", show_alert=True)
        return

    sent_message = await context.bot.send_photo(
        chat_id=CHANNEL_ID,
        photo=image_bytes(pending["photo_bytes"]),
        caption=pending["caption"],
        parse_mode=ParseMode.HTML,
    )

    state = load_state()
    state["last_number"] = pending["number"]
    state["history"].append(
        {
            "number": pending["number"],
            "detail": pending["detail"],
            "message_id": sent_message.message_id,
            "published_at": datetime.now().isoformat(timespec="seconds"),
        }
    )
    state["history"] = state["history"][-MAX_HISTORY_ITEMS:]
    save_state(state)
    context.user_data.pop("pending_post", None)
    context.user_data.pop("awaiting_edit_text", None)

    await query.edit_message_caption(
        f"Publicado como referencia #{state['last_number']}."
    )


def main() -> None:
    if not BOT_TOKEN or not CHANNEL_ID:
        raise RuntimeError("Falta BOT_TOKEN o CHANNEL_ID en el archivo .env")

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("ayuda", help_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("id", my_id))
    app.add_handler(CommandHandler("setnumero", set_number))
    app.add_handler(CommandHandler("estado", status))
    app.add_handler(CommandHandler("setpie", set_footer))
    app.add_handler(CommandHandler("plantilla", set_template))
    app.add_handler(CommandHandler("agregarplantilla", set_template))
    app.add_handler(CommandHandler("editarplantilla", set_template))
    app.add_handler(CommandHandler("plantillas", list_templates))
    app.add_handler(CommandHandler("usarplantilla", use_template_buttons))
    app.add_handler(CommandHandler("verplantilla", view_template))
    app.add_handler(CommandHandler("borrarplantilla", delete_template))
    app.add_handler(CommandHandler("ultimas", last_posts))
    app.add_handler(CommandHandler("borrarultima", request_delete_last))
    app.add_handler(CommandHandler("cancelar", cancel_pending))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(CallbackQueryHandler(handle_confirmation))
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
