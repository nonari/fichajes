"""Report handler failures: log the traceback and tell the chat instead of going silent."""
from fichaxebot.logging_config import get_logger

logger = get_logger(__name__)

ERROR_MESSAGE = (
    "❌ Se produjo un error inesperado ({}). "
    "Vuelve a intentarlo; los detalles están en el registro del bot."
)


async def report_error(update, context) -> None:
    logger.error("Error while handling an update", exc_info=context.error)
    chat = getattr(update, "effective_chat", None)
    if chat is None:
        return
    try:
        await context.bot.send_message(
            chat_id=chat.id, text=ERROR_MESSAGE.format(type(context.error).__name__),
        )
    except Exception:  # noqa: BLE001 - reporting must never raise from the error handler
        logger.exception("Could not report the error to chat %s", chat.id)
