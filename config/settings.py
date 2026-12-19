import json
import os
import logging
from typing import Dict, Any
from dotenv import load_dotenv

logger = logging.getLogger(__name__)


class Settings:
    """Settings manager"""
    
    def __init__(self, config_path: str = "config/config.json"):
        self.config_path = config_path
        load_dotenv()  # Load .env file
        self.config = self.load_config()
    
    def load_config(self) -> Dict[str, Any]:
        """Load config dari file"""
        try:
            if os.path.exists(self.config_path):
                with open(self.config_path, 'r') as f:
                    return json.load(f)
            else:
                logger.warning(f"Config file not found: {self.config_path}")
                return self.get_default_config()
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            return self.get_default_config()
    
    def get_default_config(self) -> Dict[str, Any]:
        """Get default config"""
        return {
            "app_name": "Gold Seller Bot",
            "version": "1.0.0",
            "auto_send": True,
            "log_level": "INFO",
            "gui_theme": "dark",
            "ollama": {
                "endpoint": "http://localhost:11434",
                "model": "qwen3:8b",
                "temperature": 0.7,
                "max_tokens": 300
            },
            "telegram": {
                "session_name": "gold_seller_session",
                "timeout": 30
            }
        }
    
    def save_config(self):
        """Save config ke file"""
        try:
            os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
            with open(self.config_path, 'w') as f:
                json.dump(self.config, f, indent=2)
            logger.info(f"Config saved to {self.config_path}")
        except Exception as e:
            logger.error(f"Failed to save config: {e}")
    
    def get(self, key: str, default=None):
        """Get config value"""
        keys = key.split('.')
        value = self.config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
        return value if value is not None else default
    
    def set(self, key: str, value: Any):
        """Set config value"""
        keys = key.split('.')
        config = self.config
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        config[keys[-1]] = value
        self.save_config()