import logging
import re
from typing import Dict, Any, Callable, Optional
from pyrogram import Client

from telegram.client import TelegramClient

logger = logging.getLogger(__name__)


class ChannelMonitor:
    """Monitor channel bandar lain"""

    def __init__(self, telegram_client: TelegramClient, rate_matcher, tracker, offer_sender=None):
        self.telegram = telegram_client
        self.rate_matcher = rate_matcher
        self.tracker = tracker
        self.offer_sender = offer_sender
        self.client: Optional[Client] = telegram_client.get_client()
        self.monitoring_channels = set()
        self.on_match_callback: Optional[Callable] = None
        self.matches_panel = None
        self.monitor_all_groups = True  # Auto detect all channels/groups
        self.auto_send = True  # Auto-send on match
        self.last_process_time = 0  # Rate limiting
        self.min_process_interval = 5  # 5 seconds between processing to prevent overload

    def detect_game(self, text: str) -> str:
        """Deteksi game dari teks: 'aion' atau 'wow'"""
        lower = text.lower()
        if 'wow' in lower or 'world of warcraft' in lower or 'anniversary' in lower or 'forever' in lower or 'hardcore' in lower or 'midnight' in lower:
            return 'wow'
        elif 'aion' in lower or 'kinah' in lower:
            return 'aion'
        return 'unknown'
    
    def set_match_callback(self, callback: Callable):
        """Set callback saat ada match"""
        self.on_match_callback = callback
    
    def set_matches_panel(self, matches_panel):
        """Set matches panel untuk update GUI"""
        self.matches_panel = matches_panel
    
    def add_channel(self, channel_username: str):
        """Add channel untuk monitoring"""
        try:
            self.monitoring_channels.add(channel_username)
            logger.info(f"Added channel for monitoring: {channel_username}")
        except Exception as e:
            logger.error(f"Failed to add channel: {e}")
    
    def remove_channel(self, channel_username: str):
        """Remove channel dari monitoring"""
        if channel_username in self.monitoring_channels:
            self.monitoring_channels.remove(channel_username)
            logger.info(f"Removed channel from monitoring: {channel_username}")
    
    def scan_all_channels_sync(self):
        """Scan semua channel secara sync (tanpa async)"""
        try:
            if not self.client:
                logger.error("Telegram client not initialized")
                return []
            
            logger.info("Scanning all channels and groups...")
            dialogs = []
            
            # Use sync method for getting dialogs
            for dialog in self.client.get_dialogs():
                if dialog.chat and dialog.chat.type in ['channel', 'supergroup', 'group']:
                    dialogs.append({
                        'username': dialog.chat.username if dialog.chat.username else None,
                        'title': dialog.chat.title if dialog.chat.title else "Unknown",
                        'type': dialog.chat.type
                    })
            
            logger.info(f"Found {len(dialogs)} channels/groups")
            return dialogs
        except Exception as e:
            logger.error(f"Failed to scan channels: {e}")
            return []
    
    def extract_pm_link(self, text: str) -> Optional[str]:
        """Extract PM link dari text — PM:http(s) atau @username, hindari bot/admin"""
        normalized_text = text.replace('\n', ' ').replace('\r', ' ')

        logger.info(f"Extracting PM from text: {normalized_text[:100]}")

        # Pattern 1: PM: http://t.me/username atau PM: https://t.me/username (boleh ada emoji/spasi sebelum :)
        link_match = re.search(r'(?:\W)?(?:PM|pm|Contact|Add)\s*[:=]\s*https?://t\.me/([a-zA-Z0-9_]+)', normalized_text, re.IGNORECASE)
        if link_match:
            username = link_match.group(1)
            logger.info(f"PM link pattern matched: https://t.me/{username}")
            # Cek apakah username mengandung bot/admin
            lower = username.lower()
            if not any(word in lower for word in ['bot', 'robot', 'admin', 'owner', 'mod']):
                logger.info(f"PM link accepted: @{username}")
                return f"@{username}"
            else:
                logger.info(f"PM link rejected (contains bot/admin): @{username}")

        # Pattern 2: PM: @username (boleh ada emoji/spasi sebelum)
        prefix_match = re.search(r'(?:\W)?(?:PM|pm|Contact|Add)\s*[:=]\s*@([a-zA-Z0-9_]+)', normalized_text, re.IGNORECASE)
        if prefix_match:
            username = prefix_match.group(1)
            logger.info(f"PM @username pattern matched: @{username}")
            lower = username.lower()
            if not any(word in lower for word in ['bot', 'robot', 'admin', 'owner', 'mod']):
                logger.info(f"PM @username accepted: @{username}")
                return f"@{username}"
            else:
                logger.info(f"PM @username rejected (contains bot/admin): @{username}")

        # Pattern 3: semua username, tapi prioritas yang bukan bot/robot/admin
        all_matches = re.findall(r'@([a-zA-Z0-9_]+)', normalized_text)
        logger.info(f"All @username matches: {all_matches}")
        if not all_matches:
            logger.info("No @username found")
            return None

        # Prioritaskan username yang TIDAK mengandung kata 'bot', 'robot', 'admin', 'owner', 'mod'
        for username in all_matches:
            lower = username.lower()
            if not any(word in lower for word in ['bot', 'robot', 'admin', 'owner', 'mod']):
                logger.info(f"Fallback @username accepted: @{username}")
                return f"@{username}"

        # Fallback: kalau semua mengandung kata terlarang, return None
        logger.info("All usernames rejected (contain bot/admin)")
        return None
    
    async def process_message(self, message):
        """Process incoming message dari channel"""
        try:
            text = message.text or message.caption or ""
            if not text:
                return
            
            # Extract PM link
            pm_link = self.extract_pm_link(text)
            if not pm_link:
                logger.debug("No PM link found in message")
                return
            
            # Extract info dari postingan bandar
            bandar_info = self.rate_matcher.extract_bandar_info(text)
            
            if not bandar_info:
                logger.debug("Failed to extract bandar info")
                return
            
            # Add PM link to info
            bandar_info['pm_link'] = pm_link
            bandar_info['message_id'] = message.id
            bandar_info['channel'] = message.chat.username if message.chat else None
            
            logger.info(f"Extracted bandar info: {bandar_info}")
            
            # Trigger callback jika ada
            if self.on_match_callback:
                self.on_match_callback(bandar_info)
                
        except Exception as e:
            logger.error(f"Failed to process message: {e}")
    
    async def start_monitoring(self):
        """Tidak melakukan apapun - jadi saja"""
        logger.info("Monitoring disabled - use manual trigger")
        pass
    
    def manual_check_channel(self, channel_username: str):
        """Manual check satu channel (sync)"""
        try:
            logger.info(f"Manual checking channel: {channel_username}")
            
            if not self.client:
                logger.error("Client not initialized")
                return []
            
            # Gunakan sync method Pyrogram
            try:
                chat = self.client.get_chat(channel_username)
                logger.info(f"Resolved chat: {chat.title}")
                
                # Get history
                messages = list(self.client.get_chat_history(chat.id, limit=5))
                logger.info(f"Found {len(messages)} messages")
                
                results = []
                for msg in messages:
                    text = msg.text or msg.caption or ""
                    results.append({
                        'message': text,
                        'sender': msg.from_user.username if msg.from_user else "Unknown"
                    })
                
                return results
            except Exception as e:
                logger.error(f"Failed to get chat: {e}")
                return []
        except Exception as e:
            logger.error(f"Error in manual check: {e}")
            return []
    
    def start_monitoring_sync(self):
        """Start monitoring - no-op for manual mode"""
        logger.info("Monitoring disabled - using manual trigger only")