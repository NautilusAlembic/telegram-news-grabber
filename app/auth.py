"""
Standalone script to authenticate the Telegram client.
Run: python -m app.auth
"""
import asyncio

from telethon import TelegramClient

from app.config import TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_SESSION_NAME


async def main() -> None:
    if not TELEGRAM_API_ID or not TELEGRAM_API_HASH:
        print("ERROR: Set TELEGRAM_API_ID and TELEGRAM_API_HASH environment variables.")
        print("Get them at https://my.telegram.org/apps")
        return

    print(f"API ID: {TELEGRAM_API_ID}")
    print(f"Session: {TELEGRAM_SESSION_NAME}")
    print()

    client = TelegramClient(TELEGRAM_SESSION_NAME, TELEGRAM_API_ID, TELEGRAM_API_HASH)
    await client.start()

    me = await client.get_me()
    print(f"\nAuthenticated as: {me.first_name} (@{me.username})")
    print("Session saved. You can now run the grabber.")

    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
