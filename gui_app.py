#!/usr/bin/env python3
"""
Gold Seller Bot — Aplikasi GUI (single file)
Jualan gold AION 2: form offer, monitoring real-time Telegram,
log berwarna dengan label [LIVE]/[SCAN], panel rate pasar,
popup notif, dan pembatas kirim PM (max 3/session + tombol STOK HABIS).
"""
import asyncio
import logging
import os
import queue
import sys
import threading
import time
import tkinter as tk
import re
import json
from tkinter import messagebox
from typing import Dict, Any, Callable, List, Optional

# Sembunyikan console — semua output tampil di GUI / bot_gui.log
try:
    import ctypes
    ctypes.windll.kernel32.FreeConsole()
    sys.stdout = open(os.devnull, 'w')
    sys.stderr = open(os.devnull, 'w')
except Exception:
    pass

import customtkinter as ctk
import httpx
from dotenv import load_dotenv
from pyrogram import filters
from pyrogram.handlers import MessageHandler
from pyrogram.enums import ChatType

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ai.rate_matcher_simple import (
    RateMatcher, SERVER_NAMES, REGION_KEYWORDS, NAME_ALIASES,
    SEARCH_TERMS, _canonical_name,
)
from tracking.memory_tracker import MemoryTracker
from telegram.client import TelegramClient
from telegram.offer_sender import OfferSender
from telegram.channel_monitor import ChannelMonitor

logging.basicConfig(filename='bot_gui.log', level=logging.INFO,
                    format='%(asctime)s %(levelname)s %(name)s: %(message)s')
logger = logging.getLogger(__name__)

FAST_SCAN_INTERVAL = 60  # fast-scan channel prioritas tiap 1 menit (satu-satunya polling)
MAX_PM = 3               # maks PM terkirim per sesi (reset saat RESUME)
AI_MAX_PER_SCAN = 10     # maks panggilan Ollama per satu putaran scan (hemat GPU)
# Kata kunci yang menandai pesan benar-benar offer — AI tidak dipanggil untuk chat biasa
OFFER_HINT = re.compile(
    r'(wtb|wts|buy|beli|jual|rate|/m|kinah|gold|pec|up\b|-restok|restok)', re.I)


def might_be_offer(text: str) -> bool:
    """Filter murah: pesan layak diparse — mengandung 'aion', keyword WOW, atau
    penanda offer (wtb/buy/rate/dst) plus angka. Parser tetap jadi hakim akhir."""
    t = text.lower()
    # AION keywords
    if 'aion' in t or 'kinah' in t:
        return True
    # WOW keywords
    wow_keywords = ['wtb wow', 'wow', 'world of warcraft', 'anniversary', 'forever', 'hardcore', 'hc', 'midnight', 'era', 'classic', 'sod', 'mop']
    if any(kw in t for kw in wow_keywords):
        return True
    # Generic offer pattern
    return bool(OFFER_HINT.search(t) and re.search(r'\d', t))

# ===================== Monitor (async) =====================

async def get_channels(telegram_client) -> list:
    channels = []
    async for dialog in telegram_client.get_client().get_dialogs():
        chat = dialog.chat
        if chat and str(chat.type) in ('ChatType.SUPERGROUP', 'ChatType.GROUP', 'ChatType.CHANNEL'):
            channels.append({'id': chat.id, 'title': chat.title or 'Unknown'})
    return channels


async def run_monitor(telegram_client, rate_matcher, offer_sender, channel_monitor,
                      emit: Callable, stop_event: threading.Event, gate: Dict[str, Any]):
    """emit(type, data): 'log'/'status'/'stats'/'match_result'/'market_rate'/'gate'/'stopped'
    gate: {'pause': threading.Event (set=blokir PM), 'sent': int, 'max': int}
    """
    channels = await get_channels(telegram_client)
    # Prioritas: "AION 2 | MARKET" paling awal, lalu channel lain yang ada 'aion'
    channels.sort(key=lambda c: (
        0 if c['title'].strip().lower() == 'aion 2 | market' else
        1 if 'aion' in c['title'].lower() else 2,
        c['title'].lower()))
    emit('log', {'level': 'info', 'msg': f"Ditemukan {len(channels)} channel/group "
                                     f"(prioritas: {channels[0]['title'] if channels else '-'})"})
    emit('stats', {'channels': len(channels)})

    seen_ids: Dict[int, set] = {}
    hot_ids: set = set()   # channel yang pernah menghasilkan offer/PM link
    scanned = offers_found = live_updates = 0
    live_mode = {'on': False}  # True setelah scan awal — pesan baru ditandai [LIVE]

    async def handle(text, chat_title, src='scan', ai_budget=None, cid=None, scan_only=False):
        nonlocal scanned, offers_found
        scanned += 1
        pm_link = channel_monitor.extract_pm_link(text)
        logger.info(f"handle: pm_link={pm_link}, text_preview={text[:50]}, scan_only={scan_only}")

        # Deteksi game
        game = channel_monitor.detect_game(text)
        logger.info(f"Detected game: {game} for text: {text[:50]}")

        # Extract info berdasarkan game
        if game == 'wow':
            infos = rate_matcher.extract_bandar_infos_wow(text)
            logger.info(f"WOW extract result: {len(infos)} offers")
        else:  # aion
            infos = rate_matcher.extract_bandar_infos(text)
            logger.info(f"AION extract result: {len(infos)} offers")

        # AI fallback: hanya jika pesan mirip offer, budget tersedia, dan AI tidak dimatikan
        # Skip AI untuk WOW karena WOW offer bisa valid tanpa rate (untuk market display)
        if game != 'wow':
            need_ai = (not infos or not any(b.get('min_rate') for b in infos))
            ai_ok = (need_ai and gate.get('ai', True) and ai_budget is not None
                     and ai_budget.get('left', 0) > 0 and OFFER_HINT.search(text))
            if ai_ok:
                ai_budget['left'] -= 1
                ai_infos = await rate_matcher.extract_bandar_infos_ai(text)
                if ai_infos:
                    emit('log', {'level': 'warn', 'src': src, 'msg': '(AI fallback digunakan)'})
                    infos = ai_infos

        offers_found += len(infos)
        emit('stats', {'scanned': scanned, 'offers': offers_found})

        title = str(chat_title)[:50]
        # Proses untuk rate pasar dan table meskipun tidak ada PM link
        # Tapi kalau tidak ada infos sama sekali, skip
        if not infos:
            return  # bukan offer — diam saja, tidak banjiri log
        if cid is not None:
            hot_ids.add(cid)
        emit('log', {'level': 'info', 'src': src,
                     'msg': f"[{title}] PM: {pm_link} | {len(infos)} offer"})

        # Proses semua offer untuk rate pasar, meskipun tidak ada PM link
        # Kalau tidak ada PM link, skip PM sending tapi tetap masuk rate pasar
        for info in infos:
            if stop_event.is_set():
                return

            # Deteksi game dari text
            game = channel_monitor.detect_game(text)
            post = {
                'pm_link': pm_link,
                'game': game,
                'server': info.get('server'),
                'server_name': info.get('server_name'),
                'faction': info.get('faction'),
                'min_rate': info.get('min_rate'),
                'max_rate': info.get('max_rate'),
                'quantity': info.get('quantity'),
            }

            # WOW specific fields
            if game == 'wow':
                post['realm_type'] = info.get('realm_type')
                post['region'] = info.get('region')
                post['delivery'] = info.get('delivery')

            label = info.get('server_name') or info.get('server') or '?'

            # Cek match untuk semua offer (dengan/tanpa PM link)
            sell = offer_sender.sell_offer or {}
            game = post.get('game', 'aion')

            # Pilih check match berdasarkan game
            if game == 'wow':
                # Kalau form AION 2 aktif, skip match check untuk WOW (monitoring saja)
                if sell.get('game') == 'aion':
                    is_match = False
                    reason = 'Form AION 2 aktif, WOW hanya monitoring'
                else:
                    is_match, reason = (rate_matcher.check_match_wow(sell, post)
                                       if sell else (False, 'no offer'))
            else:  # aion
                is_match, reason = (rate_matcher.check_match(sell, post)
                                   if sell else (False, 'no offer'))

            # Cek VIEW ONLY mode
            view_only = gate.get('view_only', False)
            blocked = is_match and (
                gate['pause'].is_set() or gate['sent'] >= gate['max'] or view_only)

            if blocked:
                if view_only:
                    result = 'view_only'  # Special result for VIEW ONLY
                else:
                    result = 'blocked'
            else:
                result = 'no_match'  # Default untuk tanpa PM link atau tidak match

            # Emit match_result untuk semua offer (supaya masuk table)
            emit('match_result', {'offer': post, 'result': result, 'reason': reason,
                                  'pm_link': pm_link, 'chat': title})

            # Kirim PM hanya kalau ada pm_link dan BUKAN scan_only mode
            if pm_link and not scan_only:
                if not blocked:
                    result = await offer_sender.process_match(post)
                    if result == 'sent':
                        gate['sent'] += 1
                        emit('gate', {'sent': gate['sent'], 'max': gate['max'],
                                      'paused': gate['pause'].is_set()})

                if result == 'sent':
                    emit('log', {'level': 'sent', 'src': src,
                                 'msg': f"[OK] PM TERKIRIM ke {pm_link} ({label})"})
                    await asyncio.sleep(1)  # jeda hanya setelah PM terkirim (anti flood)
                elif result == 'blocked':
                    emit('log', {'level': 'warn', 'src': src,
                                 'msg': f"[BLOCKED] Match {label} tapi PM tidak dikirim "
                                        f"(stok habis / batas {gate['max']} PM) — {pm_link}"})
                elif result == 'already_sent':
                    emit('log', {'level': 'warn', 'src': src,
                                 'msg': f"[SKIP] Sudah pernah kirim ke {pm_link}"})
                elif result == 'no_match':
                    cur = (offer_sender.sell_offer or {}).get('rate')
                    emit('log', {'level': 'market', 'src': src,
                                 'msg': f"[RATE PASAR] [{title}] {info.get('server')} {label} "
                                        f"{info.get('faction')}: {info.get('min_rate')}/M "
                                        f"(Anda: {cur}/M) — {pm_link}"})
            else:
                # Tidak ada PM link atau scan_only mode — hanya log rate pasar
                emit('log', {'level': 'market', 'src': src,
                             'msg': f"[RATE PASAR] [{title}] {info.get('server')} {label} "
                                    f"{info.get('faction')}: {info.get('min_rate')}/M — (PM: None)"})

            # Emit market rate untuk SEMUA offer (match dan no-match)
            # supaya user bisa lihat rate pasar server mereka sendiri juga
            emit('market_rate', {'offer': post, 'pm_link': pm_link, 'chat': title, 'src': src})

    client = telegram_client.get_client()

    async def scan_channels(chs, src='SCAN'):
        """Scan backlog pesan terakhir tiap channel dalam daftar chs (rate pasar only, no PM)."""
        ai_budget = {'left': AI_MAX_PER_SCAN}  # budget AI per putaran scan
        for ch in chs:
            if stop_event.is_set():
                return
            try:
                title = ch['title']
                msgs = []
                async for m in client.get_chat_history(ch['id'], limit=10):
                    msgs.append(m)
                seen = seen_ids.setdefault(ch['id'], set())
                for m in msgs:
                    if m.id in seen:
                        continue
                    seen.add(m.id)
                    if len(seen) > 1000:
                        seen.clear()
                        seen.add(m.id)
                    text = m.text or m.caption or ""
                    if text and might_be_offer(text):
                        # id belum pernah terlihat = pesan baru → label LIVE
                        src_now = 'LIVE' if live_mode['on'] else src
                        # Scan mode: hanya rate pasar, skip PM sending
                        await handle(text, title, src_now, ai_budget, cid=ch['id'], scan_only=True)
                        await asyncio.sleep(0.3)
            except Exception as e:
                logger.error(f"scan error {ch['title']}: {e}")
                emit('log', {'level': 'error', 'msg': f"Error {title}: {e}"})

    async def on_message(_, message):
        nonlocal live_updates
        try:
            chat = message.chat
            if chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP, ChatType.CHANNEL):
                return
            live_updates += 1
            logger.info(f"[LIVE-UPDATE] chat={chat.title!r} type={chat.type} "
                        f"msg_id={message.id} live_total={live_updates}")
            emit('stats', {'live': live_updates})
            text = message.text or message.caption or ""
            if not might_be_offer(text):
                return
            cid = chat.id
            seen = seen_ids.setdefault(cid, set())
            if message.id in seen:
                return
            if len(seen) > 1000:
                seen.clear()
            seen.add(message.id)
            asyncio.create_task(handle(text, chat.title or 'Unknown', 'LIVE',
                                        {'left': 1}, cid=cid))  # live: maks 1x AI per pesan
        except Exception as e:
            logger.error(f"handler error: {e}")

    client.add_handler(MessageHandler(on_message, filters.group | filters.channel))
    emit('log', {'level': 'info', 'msg': 'Real-time listener aktif'})

    # Channel prioritas untuk fast scan: yang namanya mengandung 'aion'
    market = [c for c in channels if c['title'].strip().lower() == 'aion 2 | market']
    priority = market or [c for c in channels if 'aion' in c['title'].lower()]
    priority_ids = {c['id'] for c in priority}

    try:
        # Langsung live mode — tidak scan backlog saat startup
        live_mode['on'] = True
        elapsed = 0
        while not stop_event.is_set():
            await asyncio.sleep(1)
            elapsed += 1
            # Fast scan tiap 60 detik: hanya channel prioritas
            if elapsed % FAST_SCAN_INTERVAL == 0 and priority_ids:
                emit('log', {'level': 'info',
                             'msg': f">> FAST SCAN {len(priority)} channel prioritas"})
                await scan_channels(priority)
    finally:
        emit('log', {'level': 'info', 'msg': 'Monitor berhenti'})
        emit('stopped', {})


# ===================== GUI =====================

WORLDS = sorted({_canonical_name(n) for n in SERVER_NAMES})
SERVERS = ['Asia', 'EU', 'NA', 'Oceania', 'America']
FACTIONS = ['Elyos', 'Asmodian']

# ===================== WOW DATA =====================

REALM_TYPES_WOW = ['ANNIVERSARY', 'CLASSIC ERA', 'HARDCORE', 'FOREVER', 'All']
REGIONS_WOW = ['US', 'EU', 'All']
FACTIONS_WOW = ['Alliance', 'Horde', 'All']
DELIVERY_METHODS_WOW = ['MAIL', 'F2F', 'AH', 'GB', 'All']

# Server names WOW per realm type
SERVERS_WOW_ANNIVERSARY = ['Dreamscythe', 'Nightslayer', 'Spineshatter', 'Thunderstrike', 'Doomhowl', 'Stitches']
SERVERS_WOW_ERA = ['Whitemane', 'Firemaw', 'Pyrewood Village']
SERVERS_WOW_HARDCORE = ['Doomhowl', 'Stitches']
SERVERS_WOW_FOREVER = ['Normal PVP', 'Normal Horde', 'Normal Alliance', 'Roleplay Normal Alliance', 'All']

SERVERS_WOW = sorted(set(SERVERS_WOW_ANNIVERSARY + SERVERS_WOW_ERA + SERVERS_WOW_HARDCORE + SERVERS_WOW_FOREVER))

# ===================== AION DATA =====================

# Mapping world → faction default (berdasarkan pairing resmi NCSoft)
# Elyos servers
WORLD_FACTION_ELYOS = {
    'Siel', 'Nezekan', 'Vaizel', 'Kaisinel', 'Yustiel', 'Ariel', 'Fregion',
    'Meslamtaeda', 'Hithanya', 'Nania', 'Tahavatha', 'Luteros', 'Phernos',
    'Daminu', 'Kasaka', 'Bakarma', 'Tsenka', 'Kochi', 'Ishtar', 'Tiamat',
    'Gauss', 'Lamuatan', 'Nathara',
}
# Asmodian servers
WORLD_FACTION_ASMODIAN = {
    'Israphel', 'Zikel', 'Triniel', 'Lumiel', 'Marchutan', 'Azphel', 'Ereshkigal',
    'Beritra', 'Nemon', 'Hadala', 'Ludra', 'Ulgorn', 'Munin', 'Odar',
    'Zemurru', 'Kromede', 'Quai', 'Baba', 'Fafnir', 'Indnath', 'Agnita',
    'Atiel', 'Tassin',
}

def world_to_faction(world: str) -> str:
    """Return faction default untuk world tertentu"""
    w = _canonical_name(world)
    if w in WORLD_FACTION_ASMODIAN:
        return 'Asmodian'
    if w in WORLD_FACTION_ELYOS:
        return 'Elyos'
    return 'Elyos'  # fallback

COLORS = {
    'sent':   ('#4ade80', True),
    'match':  ('#4ade80', False),
    'market': ('#fbbf24', True),
    'error':  ('#f87171', False),
    'warn':   ('#facc15', False),
    'info':   ('#e5e7eb', False),
    'debug':  ('#9ca3af', False),
    'live':   ('#22d3ee', True),
    'scan':   ('#6b7280', False),
}
STAT_NAMES = {'scanned': 'Pesan discan', 'offers': 'Offers', 'sent': 'PM terkirim',
              'market': 'Rate pasar', 'nomatch': 'No match', 'live': 'Live updates'}


def parse_qty(text: str) -> int:
    s = text.strip().lower().replace('.', '').replace(',', '')
    if s.endswith('m'):
        return int(float(s[:-1]) * 1000000)
    if s.endswith('k'):
        return int(float(s[:-1]) * 1000)
    return int(float(s))


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode('dark')
        self.title('Gold Seller Bot — AION 2 & WOW')
        self.geometry('960x950')
        self.minsize(800, 750)

        self.eq = queue.Queue()
        self.stop_event = threading.Event()
        self.monitoring = False
        self.stats = {k: 0 for k in STAT_NAMES}
        self.gate: Optional[Dict[str, Any]] = None
        self.market_rates = []  # untuk hitung rata-rata rate pasar
        self.market_by_server = {}  # {server_key: [rate data]} untuk filter per server
        self.table_data = {
            'aion': {'match': [], 'low_rate': [], 'no_match': []},
            'wow': {'match': [], 'low_rate': [], 'no_match': []}
        }  # table data storage per game

        self._build()
        self.after(100, self._poll)
        self.protocol('WM_DELETE_WINDOW', self._close)

    def _build(self):
        # ---- Game selector ----
        game_sel = ctk.CTkFrame(self)
        game_sel.pack(fill='x', padx=10, pady=(10, 4))
        self.v_game = tk.StringVar(value='AION 2')
        ctk.CTkLabel(game_sel, text='Game:', width=50, anchor='e').pack(side='left', padx=8)
        self.menu_game = ctk.CTkOptionMenu(game_sel, values=['AION 2', 'WOW'],
                                            variable=self.v_game, width=150,
                                            command=self._on_game_change)
        self.menu_game.pack(side='left', padx=4)

        # ---- Form offer AION 2 ----
        self.form_aion = ctk.CTkFrame(self)
        self.form_aion.pack(fill='x', padx=10, pady=(0, 4))

        ctk.CTkLabel(self.form_aion, text='JUALAN SAYA (AION 2)', font=('', 14, 'bold')).grid(
            row=0, column=0, columnspan=6, sticky='w', padx=8, pady=(8, 2))

        # Row 1: Server, World, Faction
        self.v_server = tk.StringVar(value='Asia')
        ctk.CTkLabel(self.form_aion, text='Server', width=70, anchor='e').grid(row=1, column=0, padx=(8, 2), pady=5, sticky='e')
        ctk.CTkOptionMenu(self.form_aion, values=SERVERS, variable=self.v_server, width=100).grid(row=1, column=1, padx=(2, 12), sticky='w')

        self.v_world = tk.StringVar(value='Lumiel')
        ctk.CTkLabel(self.form_aion, text='World', width=70, anchor='e').grid(row=1, column=2, padx=(8, 2), pady=5, sticky='e')
        self.menu_world = ctk.CTkOptionMenu(self.form_aion, values=WORLDS, variable=self.v_world, width=140, command=self._on_world_change).grid(row=1, column=3, padx=(2, 12), sticky='w')

        self.v_faction = tk.StringVar(value='Asmodian')
        ctk.CTkLabel(self.form_aion, text='Faction', width=70, anchor='e').grid(row=1, column=4, padx=(8, 2), pady=5, sticky='e')
        ctk.CTkOptionMenu(self.form_aion, values=FACTIONS, variable=self.v_faction, width=110).grid(row=1, column=5, padx=(2, 12), sticky='w')

        # Row 2: Rate, Qty, PEC
        self.v_rate = tk.StringVar(value='5000')
        ctk.CTkLabel(self.form_aion, text='Rate /M', width=70, anchor='e').grid(row=2, column=0, padx=(8, 2), pady=5, sticky='e')
        ctk.CTkEntry(self.form_aion, textvariable=self.v_rate, width=90).grid(row=2, column=1, padx=(2, 12), sticky='w')

        self.v_qty = tk.StringVar(value='10m')
        ctk.CTkLabel(self.form_aion, text='Qty', width=70, anchor='e').grid(row=2, column=2, padx=(8, 2), pady=5, sticky='e')
        ctk.CTkEntry(self.form_aion, textvariable=self.v_qty, width=90).grid(row=2, column=3, padx=(2, 12), sticky='w')

        self.v_pec = tk.StringVar(value='10')
        ctk.CTkLabel(self.form_aion, text='PEC', width=70, anchor='e').grid(row=2, column=4, padx=(8, 2), pady=5, sticky='e')
        ctk.CTkEntry(self.form_aion, textvariable=self.v_pec, width=90).grid(row=2, column=5, padx=(2, 12), sticky='w')

        # Row 3: Pesan PM
        self.v_msg = tk.StringVar(value='')
        ctk.CTkLabel(self.form_aion, text='Pesan PM', width=70, anchor='e').grid(row=3, column=0, padx=(8, 2), pady=5, sticky='e')
        ctk.CTkEntry(self.form_aion, textvariable=self.v_msg, width=560).grid(row=3, column=1, columnspan=5, padx=(2, 12), sticky='w')
        ctk.CTkLabel(self.form_aion, text='(kosong = template default)', text_color='#9ca3af',
                     font=('', 10)).grid(row=3, column=6, sticky='w', padx=4)

        # ---- Form offer WOW (hidden by default) ----
        self.form_wow = ctk.CTkFrame(self)
        # Pack later berdasarkan game selection

        ctk.CTkLabel(self.form_wow, text='JUALAN SAYA (WOW)', font=('', 14, 'bold')).grid(
            row=0, column=0, columnspan=6, sticky='w', padx=8, pady=(8, 2))

        # Row 1: Realm Type, Region, Server
        self.v_realm_type = tk.StringVar(value='All')
        ctk.CTkLabel(self.form_wow, text='Realm Type', width=70, anchor='e').grid(row=1, column=0, padx=(8, 2), pady=5, sticky='e')
        ctk.CTkOptionMenu(self.form_wow, values=REALM_TYPES_WOW, variable=self.v_realm_type, width=120).grid(row=1, column=1, padx=(2, 12), sticky='w')

        self.v_region_wow = tk.StringVar(value='All')
        ctk.CTkLabel(self.form_wow, text='Region', width=70, anchor='e').grid(row=1, column=2, padx=(8, 2), pady=5, sticky='e')
        ctk.CTkOptionMenu(self.form_wow, values=REGIONS_WOW, variable=self.v_region_wow, width=80).grid(row=1, column=3, padx=(2, 12), sticky='w')

        self.v_server_wow = tk.StringVar(value='All')
        ctk.CTkLabel(self.form_wow, text='Server', width=70, anchor='e').grid(row=1, column=4, padx=(8, 2), pady=5, sticky='e')
        ctk.CTkOptionMenu(self.form_wow, values=SERVERS_WOW, variable=self.v_server_wow, width=140).grid(row=1, column=5, padx=(2, 12), sticky='w')

        # Row 2: Faction, Delivery, Rate
        self.v_faction_wow = tk.StringVar(value='All')
        ctk.CTkLabel(self.form_wow, text='Faction', width=70, anchor='e').grid(row=2, column=0, padx=(8, 2), pady=5, sticky='e')
        ctk.CTkOptionMenu(self.form_wow, values=FACTIONS_WOW, variable=self.v_faction_wow, width=110).grid(row=2, column=1, padx=(2, 12), sticky='w')

        self.v_delivery = tk.StringVar(value='All')
        ctk.CTkLabel(self.form_wow, text='Delivery', width=70, anchor='e').grid(row=2, column=2, padx=(8, 2), pady=5, sticky='e')
        ctk.CTkOptionMenu(self.form_wow, values=DELIVERY_METHODS_WOW, variable=self.v_delivery, width=110).grid(row=2, column=3, padx=(2, 12), sticky='w')

        self.v_rate_wow = tk.StringVar(value='3000')
        ctk.CTkLabel(self.form_wow, text='Rate /g', width=70, anchor='e').grid(row=2, column=4, padx=(8, 2), pady=5, sticky='e')
        ctk.CTkEntry(self.form_wow, textvariable=self.v_rate_wow, width=90).grid(row=2, column=5, padx=(2, 12), sticky='w')

        # Row 3: Qty, Pesan PM
        self.v_qty_wow = tk.StringVar(value='500k')
        ctk.CTkLabel(self.form_wow, text='Qty (g)', width=70, anchor='e').grid(row=3, column=0, padx=(8, 2), pady=5, sticky='e')
        ctk.CTkEntry(self.form_wow, textvariable=self.v_qty_wow, width=90).grid(row=3, column=1, padx=(2, 12), sticky='w')

        self.v_msg_wow = tk.StringVar(value='')
        ctk.CTkLabel(self.form_wow, text='Pesan PM', width=70, anchor='e').grid(row=3, column=2, padx=(8, 2), pady=5, sticky='e')
        ctk.CTkEntry(self.form_wow, textvariable=self.v_msg_wow, width=560).grid(row=3, column=3, columnspan=3, padx=(2, 12), sticky='w')
        ctk.CTkLabel(self.form_wow, text='(kosong = template default)', text_color='#9ca3af',
                     font=('', 10)).grid(row=3, column=6, sticky='w', padx=4)

        # ---- Tombol ----
        btns = ctk.CTkFrame(self, fg_color='transparent')
        btns.pack(fill='x', padx=10, pady=4)

        self.btn_start = ctk.CTkButton(btns, text='START MONITORING', width=190,
                                       fg_color='#16a34a', command=self._start)
        self.btn_start.pack(side='left', padx=5)
        self.btn_stop = ctk.CTkButton(btns, text='STOP', width=100,
                                      fg_color='#dc2626', state='disabled', command=self._stop)
        self.btn_stop.pack(side='left', padx=5)
        self.btn_stock = ctk.CTkButton(btns, text='STOK HABIS', width=110,
                                       fg_color='#d97706', state='disabled',
                                       command=self._toggle_stock)
        self.btn_stock.pack(side='left', padx=5)

        self.btn_g2g = ctk.CTkButton(btns, text='Cek G2G', width=90,
                                      fg_color='#8b5cf6', command=self._check_g2g)
        self.btn_g2g.pack(side='left', padx=5)

        self.lbl_pm = ctk.CTkLabel(btns, text=f'PM: 0/{MAX_PM}', text_color='#9ca3af')
        self.lbl_pm.pack(side='left', padx=8)

        self.v_popup = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(btns, text='Popup notif', variable=self.v_popup).pack(side='left', padx=12)
        self.v_ai = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(btns, text='AI fallback', variable=self.v_ai).pack(side='left', padx=4)

        self.lbl_status = ctk.CTkLabel(btns, text='● Belum jalan', text_color='#9ca3af')
        self.lbl_status.pack(side='right', padx=8)
        ctk.CTkButton(btns, text='Clear Log', width=90, fg_color='#374151',
                      command=self._clear_log).pack(side='right', padx=4)
        self.lbl_view_only_status = ctk.CTkLabel(btns, text='', text_color='#3b82f6')
        self.lbl_view_only_status.pack(side='right', padx=8)

        # ---- Baris kedua tombol (VIEW ONLY) ----
        btns2 = ctk.CTkFrame(self, fg_color='transparent')
        btns2.pack(fill='x', padx=10, pady=4)

        self.v_view_only = tk.BooleanVar(value=False)
        self.btn_view_only = ctk.CTkButton(btns2, text='VIEW ONLY: OFF', width=150,
                                            fg_color='#374151', hover_color='#4b5563',
                                            command=self._toggle_view_only)
        self.btn_view_only.pack(side='left', padx=5)
        ctk.CTkLabel(btns2, text='Mode monitoring tanpa kirim PM', text_color='#9ca3af',
                     font=('', 10)).pack(side='left', padx=4)

        # ---- Statistik ----
        stats = ctk.CTkFrame(self)
        stats.pack(fill='x', padx=10, pady=4)
        self.stat_lbl = {}
        for i, key in enumerate(STAT_NAMES):
            f = ctk.CTkFrame(stats, fg_color='transparent')
            f.pack(side='left', expand=True, fill='x', padx=8, pady=6)
            v = ctk.CTkLabel(f, text='0', font=('', 20, 'bold'), text_color='#60a5fa')
            v.pack()
            n = ctk.CTkLabel(f, text=STAT_NAMES[key], font=('', 11), text_color='#9ca3af')
            n.pack()
            self.stat_lbl[key] = v

        # ---- Rate Pasar ----
        mkt = ctk.CTkFrame(self)
        mkt.pack(fill='x', padx=10, pady=(0, 4))
        ctk.CTkLabel(mkt, text='RATE PASAR', font=('', 11, 'bold'),
                     text_color='#fbbf24').pack(side='left', padx=8, pady=(4, 0))

        # Filter dropdown
        self.v_market_filter = tk.StringVar(value='All')
        filter_opts = ['All'] + WORLDS
        self.menu_market_filter = ctk.CTkOptionMenu(mkt, values=filter_opts,
                                                      variable=self.v_market_filter,
                                                      width=140,
                                                      command=self._on_market_filter_change)
        self.menu_market_filter.pack(side='left', padx=8)

        self.lbl_avg_market = ctk.CTkLabel(mkt, text='Avg: -',
                                           font=('', 10), text_color='#9ca3af')
        self.lbl_avg_market.pack(side='right', padx=8)
        self.marketw = tk.Text(mkt, bg='#1e1e2e', fg='#e5e7eb', font=('Consolas', 10),
                               height=4, wrap='none', state='disabled',
                               relief='flat', padx=8, pady=4)
        self.marketw.tag_configure('market', foreground='#fbbf24')
        self.marketw.tag_configure('drop', foreground='#ef4444', font=('Consolas', 10, 'bold'))
        self.marketw.pack(fill='x', padx=4, pady=(0, 4))

        # ---- Table Matches (2 tab utama: AION 2 / WOW, masing-masing 3 sub-tab) ----
        table_frame = ctk.CTkFrame(self)
        table_frame.pack(fill='both', expand=True, padx=10, pady=(4, 4))

        # Game tab switcher (AION 2 / WOW)
        game_tab_bar = ctk.CTkFrame(table_frame, fg_color='transparent')
        game_tab_bar.pack(fill='x', padx=4, pady=(4, 0))

        self.current_game_tab = tk.StringVar(value='aion')
        game_tabs = [
            ('AION 2', 'aion', '#4ade80'),
            ('WOW', 'wow', '#8b5cf6')
        ]

        for label, tab_id, color in game_tabs:
            initial_color = color if tab_id == 'aion' else '#374151'
            btn = ctk.CTkButton(game_tab_bar, text=label, width=120, height=30,
                               fg_color=initial_color,
                               hover_color=color,
                               command=lambda t=tab_id: self._switch_game_tab(t))
            btn.pack(side='left', padx=2)
            setattr(self, f'btn_game_tab_{tab_id}', btn)

        # Status tab switcher (MATCH / RATE RENDAH / NO MATCH)
        status_tab_bar = ctk.CTkFrame(table_frame, fg_color='transparent')
        status_tab_bar.pack(fill='x', padx=4, pady=(4, 0))

        self.current_status_tab = tk.StringVar(value='match')
        status_tabs = [
            ('MATCH', 'match', '#4ade80'),
            ('RATE RENDAH', 'low_rate', '#fbbf24'),
            ('NO MATCH', 'no_match', '#9ca3af')
        ]

        for label, tab_id, color in status_tabs:
            initial_color = color if tab_id == 'match' else '#374151'
            btn = ctk.CTkButton(status_tab_bar, text=label, width=120, height=30,
                               fg_color=initial_color,
                               hover_color=color,
                               command=lambda t=tab_id: self._switch_status_tab(t))
            btn.pack(side='left', padx=2)
            setattr(self, f'btn_status_tab_{tab_id}', btn)

        # Table container
        table_container = ctk.CTkFrame(table_frame)
        table_container.pack(fill='both', expand=True, padx=4, pady=4)

        from tkinter import ttk
        self.table = ttk.Treeview(table_container, columns=('time', 'server', 'world', 'faction', 'rate', 'username'),
                                   show='headings', height=8)
        self.table.heading('time', text='Waktu')
        self.table.heading('server', text='Server')
        self.table.heading('world', text='World')
        self.table.heading('faction', text='Faction')
        self.table.heading('rate', text='Rate')
        self.table.heading('username', text='Username')

        self.table.column('time', width=60)
        self.table.column('server', width=50)
        self.table.column('world', width=80)
        self.table.column('faction', width=60)
        self.table.column('rate', width=80)
        self.table.column('username', width=150)

        sb_table = ttk.Scrollbar(table_container, command=self.table.yview)
        self.table.configure(yscrollcommand=sb_table.set)
        self.table.pack(side='left', fill='both', expand=True)
        sb_table.pack(side='right', fill='y')

        # ---- Log ----
        logf = ctk.CTkFrame(self)
        logf.pack(fill='both', expand=True, padx=10, pady=(4, 10))
        self.logw = tk.Text(logf, bg='#1e1e2e', fg='#e5e7eb', font=('Consolas', 10),
                            wrap='word', insertbackground='white', state='disabled',
                            relief='flat', padx=8, pady=8)
        sb = tk.Scrollbar(logf, command=self.logw.yview)
        self.logw.configure(yscrollcommand=sb.set)
        self.logw.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        for lv, (color, bold) in COLORS.items():
            self.logw.tag_configure(lv, foreground=color,
                                    font=('Consolas', 10, 'bold') if bold else ('Consolas', 10))

    # ---- Offer ----
    def _offer(self) -> Dict[str, Any]:
        game = self.v_game.get()
        if game == 'AION 2':
            return {
                'game': 'aion',
                'server': self.v_server.get(),
                'server_name': self.v_world.get(),
                'faction': self.v_faction.get(),
                'rate': float(self.v_rate.get().replace('.', '').replace(',', '') or 0),
                'quantity': parse_qty(self.v_qty.get()),
                'pec': parse_qty(self.v_pec.get()),
                'custom_message': self.v_msg.get().strip(),
            }
        else:  # WOW
            return {
                'game': 'wow',
                'realm_type': self.v_realm_type.get(),
                'region': self.v_region_wow.get(),
                'server_name': self.v_server_wow.get(),
                'faction': self.v_faction_wow.get(),
                'delivery': self.v_delivery.get(),
                'rate': float(self.v_rate_wow.get().replace('.', '').replace(',', '') or 0),
                'quantity': parse_qty(self.v_qty_wow.get()),
                'custom_message': self.v_msg_wow.get().strip(),
            }

    # ---- Start/Stop ----
    def _start(self):
        try:
            offer = self._offer()
        except Exception as e:
            messagebox.showerror('Offer tidak valid', str(e))
            return
        self.stop_event.clear()
        self.gate = {'pause': threading.Event(), 'sent': 0, 'max': MAX_PM,
                     'ai': self.v_ai.get(), 'view_only': self.v_view_only.get()}
        self.monitoring = True
        self.btn_start.configure(state='disabled')
        self.btn_stop.configure(state='normal')
        self.btn_stock.configure(state='normal', text='STOK HABIS', fg_color='#d97706')
        self.lbl_pm.configure(text=f'PM: 0/{MAX_PM}')
        view_only_text = ' (VIEW ONLY)' if self.v_view_only.get() else ''
        self.lbl_status.configure(text=f'● Menghubungkan...{view_only_text}', text_color='#fbbf24')
        self._log(f"Offer: {offer['server']} {offer['server_name']} {offer['faction']} "
                  f"@{offer['rate']}/M qty {offer['quantity']} pec {offer['pec']} "
                  f"| Max PM: {MAX_PM}", 'info')
        threading.Thread(target=self._worker, daemon=True).start()

    def _stop(self):
        self.stop_event.set()
        self.btn_stop.configure(state='disabled')
        self.lbl_status.configure(text='● Menghentikan...', text_color='#fbbf24')
        self._log('Menghentikan monitor...', 'warn')

    def _on_world_change(self, value):
        """Auto-fill faction saat world berubah"""
        faction = world_to_faction(value)
        self.v_faction.set(faction)

    def _on_game_change(self, value):
        """Switch antar game (AION 2 / WOW)"""
        if value == 'AION 2':
            self.form_aion.pack(fill='x', padx=10, pady=(0, 4))
            self.form_wow.pack_forget()
        else:  # WOW
            self.form_aion.pack_forget()
            self.form_wow.pack(fill='x', padx=10, pady=(0, 4))

    def _on_market_filter_change(self, value):
        """Filter panel rate pasar berdasarkan server"""
        self._refresh_market_display()

    def _switch_game_tab(self, game_id):
        """Switch antar game (AION 2 / WOW)"""
        self.current_game_tab.set(game_id)
        self._update_table_columns(game_id)
        self._refresh_table()

    def _update_table_columns(self, game_id):
        """Update kolom table berdasarkan game yang aktif"""
        # Clear table
        for item in self.table.get_children():
            self.table.delete(item)

        # Define columns berdasarkan game
        if game_id == 'aion':
            columns = ('time', 'server', 'world', 'faction', 'rate', 'username')
            headings = {'time': 'Waktu', 'server': 'Server', 'world': 'World',
                       'faction': 'Faction', 'rate': 'Rate', 'username': 'Username'}
            widths = {'time': 60, 'server': 50, 'world': 80, 'faction': 60, 'rate': 80, 'username': 150}
        else:  # wow
            columns = ('time', 'realm', 'region', 'server', 'faction', 'delivery', 'rate', 'username')
            headings = {'time': 'Waktu', 'realm': 'Realm', 'region': 'Region',
                       'server': 'Server', 'faction': 'Faction', 'delivery': 'Delivery',
                       'rate': 'Rate', 'username': 'Username'}
            widths = {'time': 60, 'realm': 80, 'region': 50, 'server': 100, 'faction': 60,
                      'delivery': 60, 'rate': 80, 'username': 150}

        # Update table columns
        self.table.configure(columns=columns)
        for col, text in headings.items():
            self.table.heading(col, text=text)
        for col, width in widths.items():
            self.table.column(col, width=width)

    def _switch_status_tab(self, status_id):
        """Switch antar status tab (MATCH / RATE RENDAH / NO MATCH)"""
        self.current_status_tab.set(status_id)
        self._refresh_table()

    def _refresh_table(self):
        """Refresh table berdasarkan game tab dan status tab yang aktif"""
        game_id = self.current_game_tab.get()
        status_id = self.current_status_tab.get()

        # Update game tab button colors
        game_colors = {'aion': '#4ade80', 'wow': '#8b5cf6'}
        for tid, color in game_colors.items():
            btn = getattr(self, f'btn_game_tab_{tid}')
            if tid == game_id:
                btn.configure(fg_color=color)
            else:
                btn.configure(fg_color='#374151')

        # Update status tab button colors
        status_colors = {'match': '#4ade80', 'low_rate': '#fbbf24', 'no_match': '#9ca3af'}
        for tid, color in status_colors.items():
            btn = getattr(self, f'btn_status_tab_{tid}')
            if tid == status_id:
                btn.configure(fg_color=color)
            else:
                btn.configure(fg_color='#374151')

        # Clear table
        for item in self.table.get_children():
            self.table.delete(item)

        # Load data berdasarkan game dan status
        data = self.table_data.get(game_id, {}).get(status_id, [])
        for row in data:
            self.table.insert('', 'end', values=row)

    def _add_table_row(self, game_id, status_id, time, server, world, faction, rate, username, delivery='-'):
        """Tambah row ke table tertentu (di atas paling baru)"""
        if game_id not in self.table_data:
            self.table_data[game_id] = {'match': [], 'low_rate': [], 'no_match': []}
        if status_id not in self.table_data[game_id]:
            self.table_data[game_id][status_id] = []

        # Insert di index 0 (paling baru di atas)
        if game_id == 'wow':
            # WOW: time, realm_type, region, server, faction, delivery, rate, username
            self.table_data[game_id][status_id].insert(0, (time, server, world, faction, delivery, rate, username))
        else:  # aion
            # AION: time, server, world, faction, rate, username
            self.table_data[game_id][status_id].insert(0, (time, server, world, faction, rate, username))

        # Limit 50 rows per tab (hapus dari akhir)
        if len(self.table_data[game_id][status_id]) > 50:
            self.table_data[game_id][status_id].pop()

        # Refresh table jika game dan status tab aktif
        if self.current_game_tab.get() == game_id and self.current_status_tab.get() == status_id:
            self._refresh_table()

    def _refresh_market_display(self):
        """Refresh panel rate pasar sesuai filter"""
        filter_val = self.v_market_filter.get()
        self.marketw.configure(state='normal')
        self.marketw.delete('1.0', 'end')

        # Ambil data sesuai filter
        if filter_val == 'All':
            data = self.market_by_server
        else:
            # Filter berdasarkan world name atau game
            data = {k: v for k, v in self.market_by_server.items()
                    if filter_val.lower() in k.lower()}

        # Hitung rata-rata dari data yang ditampilkan
        all_rates = []
        has_wow = False
        has_aion = False
        for server_key, server_data in data.items():
            all_rates.extend(server_data.get('rates', []))
            if 'WOW' in server_key:
                has_wow = True
            if 'AION' in server_key:
                has_aion = True

        if all_rates:
            avg = sum(all_rates) / len(all_rates)
            if has_wow and not has_aion:
                self.lbl_avg_market.configure(text=f'Avg: {avg:.0f}/g ({len(all_rates)})')
            elif has_aion and not has_wow:
                self.lbl_avg_market.configure(text=f'Avg: {avg:.0f}/M ({len(all_rates)})')
            else:
                self.lbl_avg_market.configure(text=f'Avg: {avg:.0f} ({len(all_rates)})')
        else:
            self.lbl_avg_market.configure(text='Avg: -')

        # Tampilkan data
        for server_data in data.values():
            for line_data in server_data.get('lines', []):
                self.marketw.insert('end', line_data['line'], line_data.get('tag', 'market'))

        self.marketw.configure(state='disabled')

    def _check_g2g(self):
        """Buka browser ke G2G dengan filter sesuai offer"""
        offer = self._offer()
        server = offer.get('server', '').lower()
        world = offer.get('server_name', '').lower()
        faction = offer.get('faction', '').lower()

        # Mapping server/region ke nama di G2G URL
        region_map = {
            'asia': 'asia',
            'eu': 'europe',
            'na': 'north-america',
            'oceania': 'oceania',
            'america': 'latin-america'
        }
        region = region_map.get(server, 'asia')

        # URL G2G untuk AION 2 gold
        base_url = "https://www.g2g.com/search/aion-2-gold"
        params = f"?service={region}"
        if world:
            params += f"&server={world}"

        full_url = base_url + params

        import webbrowser
        webbrowser.open(full_url)
        self._log(f'Buka G2G: {full_url}', 'info')

    def _toggle_stock(self):
        if not self.gate:
            return
        if self.gate['pause'].is_set():
            # RESUME / restok — counter PM direset
            self.gate['pause'].clear()
            self.gate['sent'] = 0
            self.btn_stock.configure(text='STOK HABIS', fg_color='#d97706')
            self.lbl_pm.configure(text=f'PM: 0/{MAX_PM}')
            self._log('RESUME: PM aktif lagi, counter direset (stok baru)', 'info')
        else:
            self.gate['pause'].set()
            self.btn_stock.configure(text='RESUME / RESTOK', fg_color='#16a34a')
            self._log('STOK HABIS: PM diblokir, monitoring & rate pasar tetap jalan', 'warn')

    def _toggle_view_only(self):
        """Toggle VIEW ONLY mode"""
        current = self.v_view_only.get()
        new_state = not current
        self.v_view_only.set(new_state)

        if new_state:
            self.btn_view_only.configure(text='VIEW ONLY: ON', fg_color='#3b82f6', hover_color='#2563eb')
            self.lbl_view_only_status.configure(text='(VIEW ONLY)')
            self._log('VIEW ONLY aktif — monitoring tanpa kirim PM', 'info')
        else:
            self.btn_view_only.configure(text='VIEW ONLY: OFF', fg_color='#374151', hover_color='#4b5563')
            self.lbl_view_only_status.configure(text='')
            self._log('VIEW OFF — PM akan dikirim normal', 'info')

        # Update gate jika monitoring sedang jalan
        if self.gate is not None:
            self.gate['view_only'] = new_state

    def _worker(self):
        asyncio.run(self._async_main())

    async def _async_main(self):
        tc = None
        try:
            load_dotenv()
            api_id = int(os.getenv('TELEGRAM_API_ID', 0))
            api_hash = os.getenv('TELEGRAM_API_HASH', '')
            if not api_id or not api_hash:
                raise RuntimeError('TELEGRAM_API_ID/HASH kosong — cek file .env')

            tc = TelegramClient(api_id, api_hash)
            tc.initialize()
            rm = RateMatcher()
            tr = MemoryTracker()
            os_ = OfferSender(tc, tr, rm)
            cm = ChannelMonitor(tc, rm, tr, os_)
            os_.set_sell_offer(self._offer())
            await tc.start()

            view_only_text = ' (VIEW ONLY)' if self.gate.get('view_only', False) else ''
            self.eq.put(('status', {'text': f'● Monitoring aktif{view_only_text}', 'color': '#4ade80'}))
            await run_monitor(tc, rm, os_, cm, self._emit, self.stop_event, self.gate)
        except Exception as e:
            logger.exception('worker error')
            self.eq.put(('log', {'level': 'error', 'msg': f'Worker error: {e}'}))
            self.eq.put(('status', {'text': '● Error', 'color': '#f87171'}))
        finally:
            try:
                if tc:
                    await tc.stop()
            except Exception:
                pass
            self.eq.put(('stopped', {}))

    def _emit(self, t, d):
        self.eq.put((t, d))

    # ---- Events ----
    def _poll(self):
        try:
            while True:
                t, d = self.eq.get_nowait()
                self._event(t, d)
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _event(self, t, d):
        if t == 'log':
            self._log(d['msg'], d.get('level', 'info'), d.get('src'))
        elif t == 'status':
            self.lbl_status.configure(text=d['text'], text_color=d.get('color', '#e5e7eb'))
        elif t == 'stats':
            for k, v in d.items():
                if k in self.stats:
                    self.stats[k] = v
                    self.stat_lbl[k].configure(text=str(v))
        elif t == 'gate':
            self.lbl_pm.configure(text=f"PM: {d['sent']}/{d['max']}")
            if d['sent'] >= d['max'] and not d['paused']:
                self._log(f"Batas {d['max']} PM tercapai — PM baru diblokir "
                          f"(scan & rate pasar tetap jalan)", 'warn')
        elif t == 'match_result':
            r = d.get('result')
            o = d.get('offer') or {}
            game_id = o.get('game', 'aion')  # Default aion

            if r == 'sent':
                self.stats['sent'] += 1
                self.stat_lbl['sent'].configure(text=str(self.stats['sent']))
                self._popup('PM TERKIRIM', d)

                # Tambah ke table MATCH sesuai game
                if game_id == 'aion':
                    self._add_table_row(
                        'aion', 'match',
                        time.strftime('%H:%M'),
                        o.get('server', '-'),
                        o.get('server_name', '-'),
                        o.get('faction', '-'),
                        f"{o.get('min_rate', '-')}/M",
                        d.get('pm_link', '-')
                    )
                else:  # wow
                    self._add_table_row(
                        'wow', 'match',
                        time.strftime('%H:%M'),
                        o.get('realm_type', '-'),
                        o.get('region', '-'),
                        o.get('server_name', '-'),
                        o.get('faction', '-'),
                        f"{o.get('min_rate', '-')}/g",
                        d.get('pm_link', '-'),
                        o.get('delivery', '-')
                    )
            elif r == 'view_only':
                # VIEW ONLY mode: match tapi tidak kirim PM
                self.stats['sent'] += 1  # Tetap count sebagai match
                self.stat_lbl['sent'].configure(text=str(self.stats['sent']))

                # Tambah ke table MATCH sesuai game
                if game_id == 'aion':
                    self._add_table_row(
                        'aion', 'match',
                        time.strftime('%H:%M'),
                        o.get('server', '-'),
                        o.get('server_name', '-'),
                        o.get('faction', '-'),
                        f"{o.get('min_rate', '-')}/M",
                        d.get('pm_link', '-')
                    )
                else:  # wow
                    self._add_table_row(
                        'wow', 'match',
                        time.strftime('%H:%M'),
                        o.get('realm_type', '-'),
                        o.get('region', '-'),
                        o.get('server_name', '-'),
                        o.get('faction', '-'),
                        f"{o.get('min_rate', '-')}/g",
                        d.get('pm_link', '-'),
                        o.get('delivery', '-')
                    )
            elif r == 'no_match':
                self.stats['nomatch'] += 1
                self.stat_lbl['nomatch'].configure(text=str(self.stats['nomatch']))

                # Tambah ke table (RATE RENDAH atau NO MATCH) sesuai game
                reason = d.get('reason', '')

                if 'Rate lebih rendah' in reason:
                    status_id = 'low_rate'
                else:
                    status_id = 'no_match'

                # Debug log
                self._log(f"Adding to table: game_id={game_id}, status_id={status_id}, server={o.get('server')}, world={o.get('server_name')}", 'info')

                if game_id == 'aion':
                    self._add_table_row(
                        'aion', status_id,
                        time.strftime('%H:%M'),
                        o.get('server', '-'),
                        o.get('server_name', '-'),
                        o.get('faction', '-'),
                        f"{o.get('min_rate', '-')}/M",
                        d.get('pm_link', '-')
                    )
                else:  # wow
                    self._add_table_row(
                        'wow', status_id,
                        time.strftime('%H:%M'),
                        o.get('realm_type', '-'),
                        o.get('region', '-'),
                        o.get('server_name', '-'),
                        o.get('faction', '-'),
                        f"{o.get('min_rate', '-')}/g",
                        d.get('pm_link', '-'),
                        o.get('delivery', '-')
                    )
        elif t == 'market_rate':
            self.stats['market'] += 1
            self.stat_lbl['market'].configure(text=str(self.stats['market']))
            o = d.get('offer') or {}
            rate = o.get('min_rate')
            game_id = o.get('game', 'aion')

            # Simpan data per server: {server_key: {'rates': [], 'lines': []}}
            if game_id == 'wow':
                server_key = f"WOW {o.get('realm_type','-')} {o.get('region','-')} {o.get('server_name','-')} {o.get('faction','-')}"
            else:  # aion
                server_key = f"AION {o.get('server','-')} {o.get('server_name','-')} {o.get('faction','-')}"

            if server_key not in self.market_by_server:
                self.market_by_server[server_key] = {'rates': [], 'lines': []}

            # Batasi 50 rate per server untuk avg
            if rate:
                self.market_by_server[server_key]['rates'].append(rate)
                if len(self.market_by_server[server_key]['rates']) > 50:
                    self.market_by_server[server_key]['rates'].pop(0)

            # Cek turun drastis
            tag = 'market'
            if rate and len(self.market_by_server[server_key]['rates']) > 3:
                prev_avg = sum(self.market_by_server[server_key]['rates'][:-1]) / (len(self.market_by_server[server_key]['rates']) - 1)
                if rate < prev_avg * 0.8:
                    tag = 'drop'  # merah, bold

            # Format line berdasarkan game
            if game_id == 'wow':
                line = (f"{time.strftime('%H:%M')}  [{d.get('chat','-')[:20]}] WOW "
                        f"{o.get('realm_type','-')} {o.get('region','-')} {o.get('server_name','-')} "
                        f"{o.get('faction','-')} {o.get('delivery','-')} = "
                        f"{o.get('min_rate','-')}/g  {d.get('pm_link','-')}\n")
            else:  # aion
                line = (f"{time.strftime('%H:%M')}  [{d.get('chat','-')[:20]}] AION "
                        f"{o.get('server','-')} {o.get('server_name','-')} {o.get('faction','-')} = "
                        f"{o.get('min_rate','-')}/M  {d.get('pm_link','-')}\n")

            # Simpan line untuk display (limit 20 per server)
            self.market_by_server[server_key]['lines'].append({'line': line, 'tag': tag})
            if len(self.market_by_server[server_key]['lines']) > 20:
                self.market_by_server[server_key]['lines'].pop(0)

            # Refresh display sesuai filter
            self._refresh_market_display()
            # Tidak popup untuk rate pasar — hanya popup saat PM terkirim
        elif t == 'stopped':
            self.monitoring = False
            self.btn_start.configure(state='normal')
            self.btn_stop.configure(state='disabled')
            self.btn_stock.configure(state='disabled')
            self.lbl_status.configure(text='● Berhenti', text_color='#9ca3af')

    def _log(self, msg, level='info', src=None):
        self.logw.configure(state='normal')
        self.logw.insert('end', f"[{time.strftime('%H:%M:%S')}] ", 'debug')
        if src in ('LIVE', 'SCAN'):
            self.logw.insert('end', f"[{src}] ", src.lower())
        self.logw.insert('end', f"{msg}\n", level if level in COLORS else 'info')
        self.logw.see('end')
        self.logw.configure(state='disabled')

    def _clear_log(self):
        for w in (self.logw, self.marketw):
            w.configure(state='normal')
            w.delete('1.0', 'end')
            w.configure(state='disabled')

    # ---- Popup ----
    def _popup(self, title, d):
        if not self.v_popup.get():
            return
        o = d.get('offer') or {}
        color = '#4ade80' if 'TERKIRIM' in title else '#fbbf24'
        win = ctk.CTkToplevel(self)
        win.title(title)
        win.geometry('400x190')
        win.attributes('-topmost', True)
        win.configure(fg_color='#1e1e2e')
        ctk.CTkLabel(win, text=title, font=('', 15, 'bold'),
                     text_color=color).pack(pady=(12, 6))
        txt = (f"World : {o.get('server','-')} {o.get('server_name','-')} {o.get('faction','-')}\n"
               f"Rate  : {o.get('min_rate','-')}/M   Qty: {o.get('quantity','-')}\n"
               f"PEC   : {o.get('pec','-')}\n"
               f"PM    : {d.get('pm_link','-')}\n"
               f"Chat  : {d.get('chat','-')}")
        ctk.CTkLabel(win, text=txt, justify='left', font=('Consolas', 11),
                     text_color='#e5e7eb').pack(padx=15)
        ctk.CTkButton(win, text='Tutup', width=100, fg_color='#374151',
                      command=win.destroy).pack(pady=10)
        win.after(15000, lambda: win.winfo_exists() and win.destroy())

    def _close(self):
        self.stop_event.set()
        self.destroy()


if __name__ == '__main__':
    try:
        ctk.set_appearance_mode('dark')
        App().mainloop()
    except Exception as e:
        try:
            messagebox.showerror('GUI Error', f'{e}\n\nLihat bot_gui.log untuk detail.')
        except Exception:
            pass
        raise
