import logging
from datetime import datetime
from typing import Set, List, Dict, Any

logger = logging.getLogger(__name__)


class MemoryTracker:
    """In-memory tracking system (no database)"""
    
    def __init__(self):
        """Initialize in-memory tracking"""
        self.sent_bandars: Set[tuple] = set()  # (bandar_username, server, rate)
        self.matches_list: List[Dict[str, Any]] = []
        self.sent_count: int = 0
        self.start_time: datetime = datetime.now()
    
    def check_already_sent(self, bandar_username: str, server: str, rate: float) -> bool:
        """Cek apakah sudah pernah kirim ke bandar ini"""
        key = (bandar_username, server, rate)
        return key in self.sent_bandars
    
    def record_sent(self, bandar_username: str, server: str, rate: float):
        """Record bahwa sudah kirim ke bandar ini"""
        key = (bandar_username, server, rate)
        self.sent_bandars.add(key)
        self.sent_count += 1
        logger.info(f"Recorded sent to {bandar_username} for {server} rate {rate}")
    
    def add_match(self, match_data: Dict[str, Any]):
        """Add match ke list"""
        match_data['timestamp'] = datetime.now().isoformat()
        self.matches_list.append(match_data)
        logger.info(f"Added match: {match_data.get('server', 'Unknown')} rate {match_data.get('rate', 0)}")
    
    def refresh_tracking(self):
        """Reset semua tracking (fresh start)"""
        self.sent_bandars.clear()
        self.matches_list.clear()
        self.sent_count = 0
        self.start_time = datetime.now()
        logger.info("Tracking refreshed - fresh start")
    
    def get_stats(self) -> Dict[str, int]:
        """Get statistics"""
        return {
            'sent_count': self.sent_count,
            'matches_count': len(self.matches_list),
            'unique_bandars': len(self.sent_bandars),
            'session_duration': str(datetime.now() - self.start_time)
        }
    
    def get_matches(self) -> List[Dict[str, Any]]:
        """Get all matches"""
        return self.matches_list.copy()
    
    def get_sent_bandars(self) -> Set[tuple]:
        """Get all sent bandars"""
        return self.sent_bandars.copy()