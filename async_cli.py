#!/usr/bin/env python3
"""
Gold Seller Bot - Async CLI Version
Proper async implementation for Pyrogram
"""
import sys
import os
import logging
import asyncio
from dotenv import load_dotenv

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config.settings import Settings
from tracking.memory_tracker import MemoryTracker
from ai.rate_matcher_simple import RateMatcher
from telegram.client import TelegramClient
from telegram.offer_sender import OfferSender
from telegram.channel_monitor import ChannelMonitor
from pyrogram import filters
from pyrogram.handlers import MessageHandler
from pyrogram.enums import ChatType

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def setup_offer(offer_sender):
    """Setup sell offer"""
    print("\n=== Setup Jualan ===")
    
    server = input("Server (Asia/EU/NA/Others): ").strip() or "Asia"
    server_name = input("Server Name (Lumiel/Beritra/Siel/Bakarma/Fafnir): ").strip() or "Lumiel"
    faction = input("Faction (Asmodian/Elyos): ").strip() or "Asmodian"
    
    def parse_quantity(input_str):
        """Parse quantity dengan support format 10m, 10M, 100, dll"""
        input_str = input_str.strip().lower()
        if input_str.endswith('m'):
            # 10m = 10,000,000
            num = float(input_str[:-1])
            return int(num * 1000000)
        elif input_str.endswith('k'):
            # 10k = 10,000
            num = float(input_str[:-1])
            return int(num * 1000)
        else:
            return int(float(input_str))
    
    try:
        rate = float(input("Rate per M (contoh: 5000): ").strip() or "5000")
        quantity = parse_quantity(input("Quantity (contoh: 10m untuk 10 juta): ").strip() or "200")
        pec = int(input("PEC: ").strip() or "20")
    except ValueError:
        logger.error("Invalid number format")
        return None
    
    custom_message = input("Custom message (atau kosong untuk default): ").strip()
    if not custom_message:
        custom_message = "Halo kak, saya ada stok. Minat?"
    
    offer = {
        'server': server,
        'server_name': server_name,
        'faction': faction,
        'rate': rate,
        'quantity': quantity,
        'pec': pec,
        'custom_message': custom_message
    }
    
    offer_sender.set_sell_offer(offer)
    print(f"[OK] Offer saved: {server} {server_name} {faction} @ {rate}/M, Qty: {quantity}")
    
    return offer


SCAN_INTERVAL = 300  # detik, scan ulang tiap 5 menit


async def monitor_all_channels(telegram_client, channel_monitor, rate_matcher, offer_sender):
    """Monitor semua channels di Telegram (loop terus-menerus)"""
    print("\n=== Monitoring ALL Channels ===")
    print(f"Scan interval: {SCAN_INTERVAL}s | Press Ctrl+C untuk stop")
    
    # Get all dialogs (channels, groups)
    channels = []
    dialog_count = 0
    channel_count = 0
    
    async for dialog in telegram_client.get_client().get_dialogs():
        dialog_count += 1
        chat_type = dialog.chat.type if dialog.chat else 'unknown'
        chat_title = dialog.chat.title if dialog.chat else 'Unknown'
        if chat_title is None:
            chat_title = 'Unknown'
        
        # Encode untuk handle emoji/unicode
        try:
            safe_title = chat_title.encode('ascii', 'ignore').decode('ascii')
        except:
            safe_title = chat_title[:50] if chat_title else 'Unknown'
        
        logger.info(f"Dialog {dialog_count}: {chat_type} - {safe_title}")
        
        if dialog.chat and str(dialog.chat.type) in ['ChatType.SUPERGROUP', 'ChatType.CHANNEL', 'ChatType.GROUP']:
            chat = dialog.chat
            title = chat.title if chat.title else 'Unknown'
            if title is None:
                title = 'Unknown'
            channel_count += 1
            channels.append({
                'id': chat.id,
                'title': title,
                'username': chat.username if chat.username else None,
                'type': str(chat.type)
            })
    
    print(f"Total dialogs: {dialog_count}")
    print(f"Channels/Groups: {channel_count}")
    print(f"Found {len(channels)} channels/groups")
    # Show first 10 channels
    for i, ch in enumerate(channels[:10]):
        title = ch['title'] if ch['title'] else 'Unknown'
        try:
            safe_title = title.encode('ascii', 'ignore').decode('ascii')
        except:
            safe_title = title[:50] if title else 'Unknown'
        print(f"  {i+1}. {safe_title} (@{ch['username'] or 'private'})")
    if len(channels) > 10:
        print(f"  ... and {len(channels) - 10} more")
    
    # Message IDs yang sudah diproses per chat (hindari proses ulang pesan lama)
    seen_ids = {}
    scan_round = 0

    async def handle_offer_message(text, chat_title):
        """Proses satu pesan: extract offer, cek match, kirim PM"""
        pm_link = channel_monitor.extract_pm_link(text)
        bandar_infos = rate_matcher.extract_bandar_infos(text)

        # Fallback AI (Ollama) hanya kalau regex gagal total:
        # 0 offer, atau semua offer tidak punya rate
        if not bandar_infos or not any(b.get('min_rate') for b in bandar_infos):
            ai_infos = await rate_matcher.extract_bandar_infos_ai(text)
            if ai_infos:
                print("(AI fallback digunakan)")
                bandar_infos = ai_infos

        try:
            safe_title = chat_title.encode('ascii', 'ignore').decode('ascii')[:50]
        except Exception:
            safe_title = str(chat_title)[:50]

        print(f"\n[{safe_title}] PM Link: {pm_link}")
        print(f"Offers found: {len(bandar_infos)}")
        for bi in bandar_infos:
            print(f"  - {bi}")

        if pm_link and bandar_infos:
            for bandar_info in bandar_infos:
                # Check match dengan sell offer (async)
                result = await offer_sender.process_match({
                    'pm_link': pm_link,
                    'server': bandar_info.get('server'),
                    'server_name': bandar_info.get('server_name'),
                    'faction': bandar_info.get('faction'),
                    'min_rate': bandar_info.get('min_rate'),
                    'max_rate': bandar_info.get('max_rate'),
                    'quantity': bandar_info.get('quantity')
                })

                print(f"Match result ({bandar_info.get('server_name') or bandar_info.get('server')}): {result}")

                if result == 'sent':
                    print(f"[OK] PM sent to {pm_link}")
                elif result == 'already_sent':
                    print(f"[SKIP] Already sent to {pm_link}")
                else:
                    print(f"[FAIL] No match: {bandar_info.get('server')} {bandar_info.get('server_name')} rate {bandar_info.get('min_rate')}")
        else:
            print("[SKIP] No PM link or no offer found")

    # Real-time listener: proses pesan baru begitu masuk (tanpa nunggu interval)
    client = telegram_client.get_client()

    async def on_group_message(_, message):
        try:
            chat = message.chat
            if chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP, ChatType.CHANNEL):
                return
            text = message.text or message.caption or ""
            if 'aion' not in text.lower():
                return
            cid = chat.id
            seen = seen_ids.setdefault(cid, set())
            if message.id in seen:
                return
            if len(seen) > 1000:
                seen.clear()
            seen.add(message.id)
            asyncio.create_task(handle_offer_message(text, chat.title or 'Unknown'))
        except Exception as e:
            logger.error(f"Error handling incoming message: {e}")

    client.add_handler(MessageHandler(on_group_message, filters.group | filters.channel))
    print("Real-time listener aktif: pesan baru langsung diproses")

    while True:
        scan_round += 1
        print(f"\n========== SCAN #{scan_round} ==========")

        # Monitor each channel
        for ch in channels:
            try:
                # Encode untuk handle emoji/unicode
                title = ch['title'] if ch['title'] else 'Unknown'
                try:
                    safe_title = title.encode('ascii', 'ignore').decode('ascii')
                except:
                    safe_title = title[:50] if title else 'Unknown'
                
                logger.info(f"Getting messages from {safe_title} (ID: {ch['id']})")
                
                # Get messages dari channel
                messages = []
                async for msg in telegram_client.get_client().get_chat_history(ch['id'], limit=10):
                    messages.append(msg)
                
                chat_seen = seen_ids.setdefault(ch['id'], set())
                new_messages = [m for m in messages if m.id not in chat_seen]
                
                if new_messages:
                    print(f"{safe_title}: {len(new_messages)} pesan baru")
                
                for i, msg in enumerate(new_messages):
                    chat_seen.add(msg.id)
                    # batasi ukuran set
                    if len(chat_seen) > 1000:
                        chat_seen.clear()
                        chat_seen.add(msg.id)
                    
                    text = msg.text or msg.caption or ""
                    if not text:
                        continue
                    
                    # Filter hanya pesan yang mengandung "AION" atau "AION 2"
                    text_lower = text.lower()
                    if 'aion' not in text_lower and 'aion 2' not in text_lower:
                        continue  # Skip pesan yang tidak mengandung AION
                    
                    # Encode untuk handle emoji/unicode
                    try:
                        safe_text = text[:100].encode('ascii', 'ignore').decode('ascii')
                    except:
                        safe_text = text[:100]
                    
                    print(f"\n[{safe_title}] Message: {safe_text}...")
                
                    # Proses pesan (sudah difilter mengandung 'aion' di atas)
                    await handle_offer_message(text, safe_title)
                    
                    await asyncio.sleep(1)  # Delay between messages
            
            except Exception as e:
                logger.error(f"Error monitoring {ch['title']}: {e}")
                continue
        
        print(f"\n=== Scan #{scan_round} selesai. Tidur {SCAN_INTERVAL}s... ===")
        await asyncio.sleep(SCAN_INTERVAL)


async def main():
    """Main async entry point"""
    # Load .env
    load_dotenv()
    
    logger.info("Setting up Gold Seller Bot...")
    
    # Setup components
    settings = Settings()
    tracker = MemoryTracker()
    rate_matcher = RateMatcher()
    
    api_id = int(os.getenv("TELEGRAM_API_ID", 0))
    api_hash = os.getenv("TELEGRAM_API_HASH", "")
    
    telegram_client = TelegramClient(api_id, api_hash)
    telegram_client.initialize()
    
    offer_sender = OfferSender(telegram_client, tracker, rate_matcher)
    channel_monitor = ChannelMonitor(telegram_client, rate_matcher, tracker, offer_sender)
    
    logger.info("Components initialized")
    
    # Setup offer
    offer = await setup_offer(offer_sender)
    if not offer:
        return
    
    # Start Telegram client (async)
    print("\nStarting Telegram client...")
    await telegram_client.start()
    
    # Monitor all channels
    try:
        await monitor_all_channels(telegram_client, channel_monitor, rate_matcher, offer_sender)
    except KeyboardInterrupt:
        print("\nStopped by user")
    finally:
        await telegram_client.stop()


if __name__ == "__main__":
    asyncio.run(main())