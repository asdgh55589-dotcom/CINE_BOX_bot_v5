"""
CINE BOX – Mandatory Subscription System
Enforces channel membership before the user can interact with the bot.

Configuration:
    Set REQUIRED_CHANNEL in config.py to your channel's @username or numeric ID.
    Leave it as None (or empty string) to disable the subscription gate entirely.

Flow:
    1. Any handler calls `check_subscription(update, context)` before proceeding.
    2. If the user is not a member, the bot sends a subscription prompt and returns False.
    3. The user joins the channel and clicks "✅ تحقق من الاشتراك".
    4. The callback handler re-checks membership and, if verified, proceeds.
    5. If still not subscribed, it re-sends the prompt.
"""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import BadRequest, TelegramError
from telegram.ext import ContextTypes

from core.logger import get_logger

logger = get_logger(__name__)

# Callback data used for the re-check button
CB_CHECK_SUBSCRIPTION = "check_subscription"

# ─── Subscription prompt builder ─────────────────────────────────────────────


def _build_subscription_keyboard(channel_username: str) -> InlineKeyboardMarkup:
    """
    Build the keyboard for the subscription gate message.
    Includes a link button to the channel and a check/verify button.
    """
    # Ensure the channel link is always a valid URL
    channel_link = (
        f"https://t.me/{channel_username.lstrip('@')}"
        if not str(channel_username).lstrip("-").isdigit()
        else f"https://t.me/c/{str(channel_username).lstrip('-100')}"
    )

    keyboard = [
        [
            InlineKeyboardButton(
                text="📢 الاشتراك في القناة",
                url=channel_link,
            )
        ],
        [
            InlineKeyboardButton(
                text="✅ تحقق من الاشتراك",
                callback_data=CB_CHECK_SUBSCRIPTION,
            )
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def _build_subscription_message(first_name: str) -> str:
    """Return the Arabic subscription gate message text."""
    return (
        f"مرحباً بك يا <b>{first_name}</b> في <b>CineBox</b> 🎬🍿\n\n"
        "الرجاء الاشتراك في قناتنا لاستخدام البوت..\n"
        "لا تقلق، لن تندم على الاشتراك! ✨"
    )


# ─── Core subscription check ─────────────────────────────────────────────────


async def check_subscription(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> bool:
    """
    Verify that the interacting user is a member of the required channel.

    Args:
        update: The incoming Telegram Update.
        context: The handler context (used to access bot and config).

    Returns:
        True  – user is subscribed (or subscription gate is disabled).
        False – user is not subscribed; a prompt has been sent to them.
    """
    from config import config

    # Gate disabled → always pass through
    required_channel = getattr(config, "REQUIRED_CHANNEL", None)
    if not required_channel:
        return True

    user = update.effective_user
    if user is None:
        return False

    # Check chat member status
    try:
        member = await context.bot.get_chat_member(
            chat_id=required_channel,
            user_id=user.id,
        )
        # ChatMember statuses that count as "subscribed"
        if member.status in ("member", "administrator", "creator", "owner"):
            return True
    except BadRequest as exc:
        # Bot is not an admin of the channel → log warning and let user through
        logger.warning(
            "Subscription check failed (BadRequest) for channel=%s: %s. "
            "Make sure the bot is an admin of the required channel. "
            "Allowing user %d through.",
            required_channel,
            exc,
            user.id,
        )
        return True
    except TelegramError as exc:
        logger.error(
            "Subscription check TelegramError for user %d: %s", user.id, exc
        )
        # On unexpected API errors, let the user through rather than blocking
        return True

    # ── User is NOT subscribed ─────────────────────────────────────────────
    logger.info(
        "User %d (%s) is not subscribed to %s — sending gate message.",
        user.id,
        user.username or "unknown",
        required_channel,
    )

    channel_username = str(required_channel)
    msg = _build_subscription_message(user.first_name or "عزيزي")
    keyboard = _build_subscription_keyboard(channel_username)

    # Send the prompt to whichever chat surface is active
    try:
        if update.message:
            await update.message.reply_text(
                text=msg,
                parse_mode="HTML",
                reply_markup=keyboard,
            )
        elif update.callback_query:
            await update.callback_query.message.reply_text(
                text=msg,
                parse_mode="HTML",
                reply_markup=keyboard,
            )
    except TelegramError as exc:
        logger.error("Failed to send subscription gate message: %s", exc)

    return False


# ─── Callback handler for the "re-check" button ───────────────────────────────


async def handle_check_subscription_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """
    Handle the ✅ تحقق من الاشتراك callback.
    Re-evaluates membership and either welcomes the user or re-prompts them.
    """
    from config import config

    query = update.callback_query
    await query.answer()

    user = update.effective_user
    required_channel = getattr(config, "REQUIRED_CHANNEL", None)

    if not required_channel:
        # Gate disabled — show main menu
        await _show_main_menu(query, context)
        return

    # Re-check membership
    try:
        member = await context.bot.get_chat_member(
            chat_id=required_channel,
            user_id=user.id,
        )
        is_member = member.status in ("member", "administrator", "creator", "owner")
    except TelegramError as exc:
        logger.error("Re-check subscription TelegramError: %s", exc)
        is_member = True  # fail open

    if is_member:
        logger.info(
            "User %d confirmed subscription to %s.", user.id, required_channel
        )
        await _show_main_menu(query, context)
    else:
        await query.answer(
            "❌ لم يتم التحقق من اشتراكك بعد. يرجى الاشتراك أولاً ثم المحاولة مجدداً.",
            show_alert=True,
        )


async def _show_main_menu(query, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Edit the subscription gate message to show the main menu after verification."""
    from modules.shared.constants import WELCOME_TEXT, build_main_keyboard

    # Clear any stale section state
    context.user_data.pop("current_section", None)

    try:
        await query.edit_message_text(
            text=WELCOME_TEXT,
            parse_mode="HTML",
            reply_markup=build_main_keyboard(),
        )
    except Exception:
        await query.message.reply_text(
            text=WELCOME_TEXT,
            parse_mode="HTML",
            reply_markup=build_main_keyboard(),
        )
