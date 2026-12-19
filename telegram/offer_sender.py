import logging
from typing import Dict, Any

from telegram.client import TelegramClient
from tracking.memory_tracker import MemoryTracker
from ai.rate_matcher_simple import RateMatcher

logger = logging.getLogger(__name__)


class OfferSender:
    """Kirim penawaran ke bandar"""
    
    def __init__(self, telegram_client: TelegramClient, tracker: MemoryTracker, rate_matcher: RateMatcher):
        self.telegram = telegram_client
        self.tracker = tracker
        self.rate_matcher = rate_matcher
        self.sell_offer = None
    
    def set_sell_offer(self, sell_offer: Dict[str, Any]):
        """Set jualan user"""
        self.sell_offer = sell_offer
        logger.info(f"Set sell offer: {sell_offer}")
    
    def extract_username(self, pm_link: str) -> str:
        """Extract username dari PM link"""
        if pm_link.startswith('@'):
            return pm_link
        if pm_link.startswith('https://t.me/'):
            return '@' + pm_link.replace('https://t.me/', '')
        return pm_link
    
    async def send_direct_message(self, username: str, message: str) -> str:
        """Kirim pesan langsung tanpa match checking"""
        try:
            # Extract username if it's a link
            bandar_username = self.extract_username(username)
            
            logger.info(f"Sending direct message to {bandar_username}")
            
            # Kirim PM (async)
            await self.telegram.send_message(bandar_username, message)
            
            # Record ke memory
            self.tracker.record_sent(bandar_username, "direct", 0)
            
            logger.info(f"Direct message sent to {bandar_username}")
            return "sent"
            
        except Exception as e:
            logger.error(f"Failed to send direct message to {username}: {e}")
            return "failed"
    
    async def process_match(self, bandar_post: Dict[str, Any], custom_message: str = None) -> str:
        """Process match dan auto-send penawaran dengan custom message"""
        if not self.sell_offer:
            logger.warning("No sell offer set")
            return "no_offer"
        
        pm_link = bandar_post.get('pm_link')
        if not pm_link:
            logger.warning("No PM link in bandar post")
            return "no_pm_link"
        
        bandar_username = self.extract_username(pm_link)

        # Cek match logic berdasarkan game
        game = bandar_post.get('game', 'aion')
        if game == 'wow':
            is_match, reason = self.rate_matcher.check_match_wow(self.sell_offer, bandar_post)
        else:  # aion
            is_match, reason = self.rate_matcher.check_match(self.sell_offer, bandar_post)

        if not is_match:
            # Log khusus untuk rate lebih rendah
            if "Rate lebih rendah" in reason:
                logger.info(f"[RATE RENDAH] {reason} — skip PM")
            else:
                logger.info(f"No match: {reason}")
            self.tracker.add_match({
                'bandar': bandar_username,
                'server': bandar_post.get('server'),
                'rate': bandar_post.get('rate'),
                'status': 'no_match',
                'reason': reason
            })
            return "no_match"
        
        # Cek di memory
        if self.tracker.check_already_sent(bandar_username, self.sell_offer.get('server'), self.sell_offer.get('rate')):
            logger.info(f"Skip: Already sent to {bandar_username}")
            self.tracker.add_match({
                'bandar': bandar_username,
                'server': self.sell_offer.get('server'),
                'rate': self.sell_offer.get('rate'),
                'status': 'already_sent',
                'reason': 'Already sent'
            })
            return "already_sent"
        
        # Gunakan custom message dari sell_offer, atau custom_message parameter, atau AI generate
        if custom_message:
            message = custom_message
        elif self.sell_offer.get('custom_message'):
            message = self.sell_offer.get('custom_message')
        else:
            message = self.rate_matcher.generate_offer_message(self.sell_offer)
        
        # Kirim PM otomatis (async)
        try:
            await self.telegram.send_message(bandar_username, message)
            
            # Record ke memory
            self.tracker.record_sent(bandar_username, self.sell_offer.get('server'), self.sell_offer.get('rate'))
            
            self.tracker.add_match({
                'bandar': bandar_username,
                'server': self.sell_offer.get('server'),
                'rate': self.sell_offer.get('rate'),
                'status': 'sent',
                'reason': 'Auto-sent with custom message'
            })
            
            logger.info(f"Auto-sent offer to {bandar_username}")
            return "sent"
            
        except Exception as e:
            logger.error(f"Failed to send offer to {bandar_username}: {e}")
            self.tracker.add_match({
                'bandar': bandar_username,
                'server': self.sell_offer.get('server'),
                'rate': self.sell_offer.get('rate'),
                'status': 'failed',
                'reason': str(e)
            })
            return "failed"