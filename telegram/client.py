import logging
from pyrogram import Client
from typing import Optional

logger = logging.getLogger(__name__)


class TelegramClient:
    """Wrapper untuk Pyrogram client"""
    
    def __init__(self, api_id: int, api_hash: str, session_name: str = "gold_seller_session"):
        self.api_id = api_id
        self.api_hash = api_hash
        self.session_name = session_name
        self.client: Optional[Client] = None
    
    def initialize(self) -> bool:
        """Initialize Pyrogram client"""
        try:
            self.client = Client(
                name=self.session_name,
                api_id=self.api_id,
                api_hash=self.api_hash
            )
            logger.info("Telegram client initialized")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize Telegram client: {e}")
            return False
    
    async def start(self):
        """Start client (async)"""
        if self.client:
            await self.client.start()
            logger.info("Telegram client started")
    
    async def stop(self):
        """Stop client"""
        if self.client:
            await self.client.stop()
            logger.info("Telegram client stopped")
    
    def get_client(self) -> Optional[Client]:
        """Get Pyrogram client instance"""
        return self.client
    
    async def send_message(self, username: str, text: str):
        """Send message to user"""
        if self.client:
            try:
                await self.client.send_message(username, text)
                logger.info(f"Message sent to {username}")
            except Exception as e:
                logger.error(f"Failed to send message to {username}: {e}")
                raise
    
    async def join_channel(self, channel_username: str):
        """Join channel or group"""
        if self.client:
            try:
                await self.client.join_chat(channel_username)
                logger.info(f"Joined channel/group: {channel_username}")
            except Exception as e:
                logger.error(f"Failed to join channel/group {channel_username}: {e}")
                raise