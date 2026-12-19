import logging
import re
import json
from typing import Dict, Any, Tuple, List

logger = logging.getLogger(__name__)

# Semua nama world AION 2 (106 server, nama berulang antar region)
# Sumber: aion2.wiki.fextralife.com/Servers
SERVER_NAMES = [
    # Advanced Access (EU/NA East/NA West/Asia/Latin America)
    'Kaisinel', 'Yustiel', 'Ariel', 'Fregion', 'Meslamtaeda', 'Hithanya',
    'Vaizel', 'Siel', 'Nezekan', 'Israphel', 'Zikel', 'Triniel',
    'Lumiel', 'Marchutan', 'Azphel', 'Ereshkigal', 'Beritra', 'Nemon',
    # Europe Launch Elyos
    'Nania', 'Tahavatha', 'Tahabata', 'Luteros', 'Phernos', 'Daminu',
    'Kasaka', 'Bakarma', 'Tsenka', 'Kochi', 'Ishtar', 'Tiamat',
    'Gauss', 'Lamuatan', 'Nathara',
    # Europe Launch Asmodian
    'Hadala', 'Ludra', 'Ulgorn', 'Munin', 'Odar', 'Zemurru',
    'Kromede', 'Quai', 'Baba', 'Fafnir', 'Indnath', 'Agnita',
    'Atiel', 'Tassin',
]

# ===================== WOW DATA =====================

REALM_TYPES_WOW = ['ANNIVERSARY', 'CLASSIC ERA', 'HARDCORE', 'FOREVER']
REGIONS_WOW = ['US', 'EU']
FACTIONS_WOW = ['Alliance', 'Horde']
DELIVERY_METHODS_WOW = ['MAIL', 'F2F', 'AH', 'GB']

SERVERS_WOW_ANNIVERSARY = ['Dreamscythe', 'Nightslayer', 'Spineshatter', 'Thunderstrike', 'Doomhowl', 'Stitches']
SERVERS_WOW_ERA = ['Whitemane', 'Firemaw', 'Pyrewood Village']
SERVERS_WOW_HARDCORE = ['Doomhowl', 'Stitches']
SERVERS_WOW_FOREVER = ['Normal PVP', 'Normal Horde', 'Normal Alliance', 'Roleplay Normal Alliance']

SERVERS_WOW = sorted(set(SERVERS_WOW_ANNIVERSARY + SERVERS_WOW_ERA + SERVERS_WOW_HARDCORE + SERVERS_WOW_FOREVER))

# ===================== AION DATA =====================

# Alias typo/variasi ejaan -> nama world resmi
NAME_ALIASES = {
    'bakarna': 'Bakarma', 'bakaran': 'Bakarma', 'bakarma': 'Bakarma',
    'vaizhel': 'Vaizel', 'vaizel': 'Vaizel',
    'kromed': 'Kromede', 'krumede': 'Kromede', 'kromede': 'Kromede',
    'israpel': 'Israphel', 'izraphel': 'Israphel', 'israfel': 'Israphel',
    'israphel': 'Israphel',
    'nezekam': 'Nezekan', 'nezekan': 'Nezekan',
    'azphel': 'Azphel', 'azphell': 'Azphel',
    'kaisinel': 'Kaisinel', 'kaisenel': 'Kaisinel', 'kaisinell': 'Kaisinel',
    'kaisinel': 'Kaisinel',
    'yustiel': 'Yustiel', 'yustyel': 'Yustiel',
    'meshlamtaeda': 'Meslamtaeda', 'meslamtaeda': 'Meslamtaeda',
    'hitania': 'Hithanya', 'hithanya': 'Hithanya',
    'fregion': 'Fregion',
    'marchutan': 'Marchutan', 'marcutan': 'Marchutan',
    'beritra': 'Beritra',
    'fafnir': 'Fafnir', 'fafnel': 'Fafnir',
    'nemon': 'Nemon', 'nemom': 'Nemon',
    'ludra': 'Ludra', 'ludhra': 'Ludra',
    'zikel': 'Zikel',
    'triniel': 'Triniel', 'trinel': 'Triniel',
    'siel': 'Siel', 'sielle': 'Siel',
    'lumiel': 'Lumiel', 'lumielle': 'Lumiel',
    'ariel': 'Ariel', 'ariele': 'Ariel',
    'atiel': 'Atiel',
    'ulgorn': 'Ulgorn', 'ulgor': 'Ulgorn',
    'indnath': 'Indnath', 'indnat': 'Indnath',
    'agnita': 'Agnita', 'tassin': 'Tassin',
    'nania': 'Nania', 'luteros': 'Luteros', 'phernos': 'Phernos',
    'daminu': 'Daminu', 'kasaka': 'Kasaka', 'tsenka': 'Tsenka',
    'kochi': 'Kochi', 'ishtar': 'Ishtar', 'tiamat': 'Tiamat',
    'lamuatan': 'Lamuatan', 'nathara': 'Nathara',
    'tahavatha': 'Tahavatha', 'tahabata': 'Tahavatha',
    'hadala': 'Hadala', 'munin': 'Munin', 'odar': 'Odar',
    'zemurru': 'Zemurru', 'quai': 'Quai', 'baba': 'Baba',
    'ereshkigal': 'Ereshkigal',
}

# Semua term pencarian (nama resmi + alias), mapped ke nama kanonik
SEARCH_TERMS = sorted(
    set(SERVER_NAMES) | set(NAME_ALIASES.keys()),
    key=len, reverse=True)


def _canonical_name(term: str):
    return NAME_ALIASES.get(term.lower(), term)


REGION_KEYWORDS = {
    'asia': 'Asia',
    'eu': 'EU',
    'na': 'NA',
    'oceania': 'Oceania',
    'america': 'America',
    'east': 'NA',
    'west': 'NA',
}


def parse_indonesian_number(text: str) -> float:
    """Parse Indonesian number format (5.000 = 5000, 5,000 = 5000, 6.000 = 6000)"""
    try:
        cleaned = text.replace('.', '').replace(',', '')
        return float(cleaned)
    except:
        return 0.0


class RateMatcher:
    """Match jualan user dengan yang bandar cari (regex-based, fast)"""

    def __init__(self, ollama_client=None):
        self.ollama = ollama_client

    def extract_bandar_infos_wow(self, message: str) -> List[Dict[str, Any]]:
        """Extract info WOW dari postingan bandar"""
        try:
            message = message.encode('utf-8', 'ignore').decode('utf-8', 'ignore')
            lower_raw = message.lower()
            results = []

            # Pattern 1: Format lengkap dengan rate (format baru - lebih fleksibel)
            # Contoh: "Forever Roleplay PvP Horde US 40g rate 5.056/g via F2F"
            # Contoh: "HC Skull Rock Horde Hardcore 2.000g rate 368/g via MAIL"
            # Contoh: "SOD Penance Alliance 1.020g rate 99/g via MAIL"
            # Contoh: "MOP Mankrik Horde 2.553.700g rate 1/g via MAIL"
            pattern = re.compile(
                r'(WTB|Anniv|Forever|HC|SOD|MOP|ERA|HARDCORE|CLASSIC|MIDNIGHT)?\s*'
                r'([A-Za-z][A-Za-z0-9\s]+?)\s+'  # Server/realm name (sampai sebelum faction/region)
                r'(Alliance|Horde)\s+'
                r'(US|EU)?\s*'  # Region optional
                r'(\d[\d.,]+)g?\s*'
                r'rate\s+(\d[\d.,]+)\s*/g?\s*'
                r'(via|by)?\s*'
                r'(MAIL|F2F|AH|GB|MAIL/AH|MAIL/F2F)?',
                re.IGNORECASE
            )

            for match in pattern.finditer(message):
                realm_type = match.group(1) or 'Unknown'
                server = match.group(2).strip() if match.group(2) else 'Unknown'
                faction = match.group(3) or 'Unknown'
                region = match.group(4) or 'Unknown'
                quantity_str = match.group(5).replace('.', '').replace(',', '')
                rate_str = match.group(6).replace('.', '').replace(',', '')
                delivery = match.group(8) or 'Unknown'

                try:
                    rate = float(rate_str)
                except:
                    rate = 0.0

                logger.info(f"WOW extract: realm={realm_type}, server={server}, faction={faction}, region={region}, rate={rate}")

                info = {
                    'game': 'wow',
                    'realm_type': realm_type,
                    'region': region,
                    'server_name': server,
                    'faction': faction,
                    'min_rate': rate,
                    'max_rate': rate,
                    'delivery': delivery,
                }
                results.append(info)

            # Pattern 2: Format lama untuk backward compatibility
            if not results:
                pattern2 = re.compile(
                    r'(ANNIVERSARY|ERA|HARDCORE|FOREVER|CLASSIC|MIDNIGHT|Anniv|Forever|Midnight|WTB)?\s*'
                    r'(US|EU)?\s*'
                    r'([A-Za-z][A-Za-z0-9\s\']+)?:?\s*'
                    r'(Alliance|Horde)?\s*'
                    r'[-→]?\s*(\d[\d.,]+)\s*(?:\([^)]+\))?\s*/g?\s*'
                    r'(Via|via)?\s*'
                    r'(MAIL|F2F|AH|GB)?',
                    re.IGNORECASE
                )
                for match in pattern2.finditer(message):
                    realm_type = match.group(1) or 'Unknown'
                    region = match.group(2) or 'Unknown'
                    server = match.group(3).strip() if match.group(3) else 'Unknown'
                    faction = match.group(4) or 'Unknown'
                    rate_str = match.group(5).replace('.', '').replace(',', '')
                    try:
                        rate = float(rate_str)
                    except:
                        rate = 0.0
                    delivery = match.group(7) or 'Unknown'

                    info = {
                        'game': 'wow',
                        'realm_type': realm_type,
                        'region': region,
                        'server_name': server,
                        'faction': faction,
                        'min_rate': rate,
                        'max_rate': rate,
                        'delivery': delivery,
                    }
                    results.append(info)

            return results

        except Exception as e:
            logger.error(f"Failed to extract WOW info: {e}")
            return []
    
    def extract_bandar_info(self, message: str) -> Dict[str, Any]:
        """Extract info dari postingan bandar menggunakan regex (first offer only)"""
        infos = self.extract_bandar_infos(message)
        return infos[0] if infos else {}

    def extract_bandar_infos(self, message: str):
        """Extract SEMUA offer dalam satu pesan (multi-offer post).

        Strategi:
        1. Name-anchored: setiap kemunculan nama world = 1 offer.
           Region dicari di sekitar nama (sebelum/sesudah, max 40 char),
           jadi format "EU Kromede" dan "Kromede [EU]" sama-sama jalan.
        2. Nameless fallback: offer tanpa nama world (misal "EU - 98m rate 8k")
           diambil dari segment region seperti sebelumnya.
        """
        try:
            # buang karakter aneh (surrogate/emoji rusak) yang bikin regex error
            message = message.encode('utf-8', 'ignore').decode('utf-8', 'ignore')
            lower_raw = message.lower()
            region_re = re.compile(r'\b(asia|eu|na|oceania|america|east|west)\b')
            split_re = re.compile(r'\b(asia|eu|na|oceania|east|west)\b')
            region_matches = [(m.start(), m.end()) for m in region_re.finditer(lower_raw)]
            results = []

            # === 1) Name-anchored offers ===
            name_matches = []
            for term in SEARCH_TERMS:
                for m in re.finditer(r'\b' + re.escape(term.lower()) + r'\b', lower_raw):
                    name_matches.append((m.start(), _canonical_name(term)))
            name_matches.sort(key=lambda x: x[0])

            for i, (pos, name) in enumerate(name_matches):
                next_pos = name_matches[i + 1][0] if i + 1 < len(name_matches) else len(message)
                # PRIORITAS: East/West = NA (cek dulu sebelum region lain)
                eastwest_window = lower_raw[max(0, pos - 30):next_pos]
                if re.search(r'\b(east|west)\b', eastwest_window):
                    # East/West hanya ada di NA
                    prefix = 'NA '
                    block = prefix + message[pos:next_pos]
                    info = self._extract_single(block)
                    info['server'] = 'NA'
                else:
                    # region TERDEKAT dengan nama (sebelum <=40 char atau di dalam blok)
                    # menangani "EU Kromede" (region depan) dan "Kromede [EU]" (region belakang)
                    best = None
                    for rs, re_ in region_matches:
                        if re_ <= pos and pos - re_ <= 40:
                            d = pos - re_
                            if best is None or d < best[0]:
                                best = (d, lower_raw[rs:re_])
                        elif rs >= pos and rs < next_pos:
                            d = rs - pos
                            if best is None or d < best[0]:
                                best = (d, lower_raw[rs:re_])
                    prefix = (best[1] + ' ') if best else ''
                    block = prefix + message[pos:next_pos]
                    info = self._extract_single(block)
                    if best:
                        info['server'] = REGION_KEYWORDS[best[1]]
                # faction terdekat dengan nama (dua arah, max 40 char)
                # Support typo: asmodion -> Asmodian
                faction_window = lower_raw[max(0, pos - 40):next_pos]
                best_f = None
                faction_map = {'asmodian': 'Asmodian', 'asmodion': 'Asmodian', 'elyos': 'Elyos'}
                for fm in re.finditer(r'\b(asmodian|asmodion|elyos)\b', faction_window):
                    d = abs((max(0, pos - 40) + fm.start()) - pos)
                    if best_f is None or d < best_f[0]:
                        best_f = (d, faction_map[fm.group(1)])
                if best_f:
                    info['faction'] = best_f[1]
                if self._is_offer(info):
                    info['game'] = 'aion'
                    results.append(info)

            # === 1.5) Handle "ALL" offers (tanpa nama world tapi ada ALL) ===
            # Hanya tambahkan jika tidak ada world name valid yang terextract
            if not any(r.get('server_name') for r in results):
                all_match = re.search(r'\ball\b', lower_raw)
                if all_match:
                    # Extract info dari text dengan "ALL"
                    info = self._extract_single(message)
                    info['server_name'] = 'ALL'
                    info['game'] = 'aion'
                    if self._is_offer(info):
                        results.append(info)

            # === 2) Nameless offers (tanpa nama world) ===
            positions = [m.start() for m in split_re.finditer(lower_raw)]
            nameless_results = []
            if positions:
                def segment_text(start, end):
                    seg = message[start:end]
                    stripped = seg.lstrip().lower()
                    if stripped.startswith('east') or stripped.startswith('west'):
                        # East/West = NA, tidak perlu cari region lain
                        seg = 'NA ' + seg
                    else:
                        prefix = ''
                        for rs, re_ in reversed(region_matches):
                            if re_ <= start and start - re_ <= 30:
                                prefix = lower_raw[rs:re_] + ' '
                                break
                        seg = prefix + seg
                    return seg

                segments = [segment_text(0, positions[0])]
                for i, pos in enumerate(positions):
                    end = positions[i + 1] if i + 1 < len(positions) else len(message)
                    segments.append(segment_text(pos, end))

                last_server = None
                for seg in segments:
                    info = self._extract_single(seg)
                    if 'server' not in info and last_server:
                        info['server'] = last_server
                    if info.get('server'):
                        last_server = info['server']
                    nameless_results.append(info)
            else:
                nameless_results.append(self._extract_single(message))

            for info in nameless_results:
                # hanya simpan offer TANPA nama world yang punya rate/qty,
                # supaya tidak duplikat dengan name-anchored results
                if not (self._is_offer(info)
                        and 'server_name' not in info
                        and (info.get('min_rate') or info.get('quantity'))):
                    continue
                # skip kalau isinya sama persis dengan named offer (server+rate+qty)
                dup = any(
                    r.get('server') == info.get('server')
                    and r.get('min_rate') == info.get('min_rate')
                    and r.get('quantity') == info.get('quantity')
                    and r.get('server_name')
                    for r in results
                )
                if not dup:
                    results.append(info)

            return results

        except Exception as e:
            logger.error(f"Failed to extract bandar infos: {e}")
            return []

    @staticmethod
    def _is_offer(info: Dict[str, Any]) -> bool:
        """Cek apakah hasil extract benar-benar berisi offer (bukan preamble/obrolan)"""
        if not info:
            return False
        # WOW offer bisa tanpa rate (untuk market display)
        # AION offer wajib punya nama world DAN rate (atau server_name='ALL' untuk wildcard)
        game = info.get('game', 'aion')
        if game == 'wow':
            # WOW: wajib punya server_name (realm/region/server/faction)
            return bool(info.get('server_name'))
        else:
            # AION: wajib punya nama world DAN rate
            # "ALL" dianggap valid sebagai server_name (wildcard)
            server_name = info.get('server_name')
            has_valid_name = bool(server_name) and server_name != 'Unknown'
            has_rate = bool(info.get('min_rate') or info.get('max_rate'))
            return has_valid_name and has_rate

    async def extract_bandar_infos_ai(self, message: str) -> List[Dict[str, Any]]:
        """Fallback AI (Ollama) — dipanggil HANYA kalau regex gagal total.

        Hasil AI tetap divalidasi ketat: wajib nama world yang dikenal + rate.
        Return list of offer dicts, atau [] kalau AI gagal/hasil tidak valid.
        """
        try:
            import httpx

            names_list = ', '.join(SERVER_NAMES)
            prompt = (
                "You extract AION 2 gold trading offers (WTB/buy requests) from Telegram posts.\n"
                "Output ONLY a JSON array, no explanation, no markdown.\n"
                "Each element: {\"server\":\"Asia\"|\"EU\"|\"NA\"|\"Oceania\"|\"America\","
                "\"server_name\":\"<exact world name>\",\"faction\":\"Elyos\"|\"Asmodian\","
                "\"min_rate\":<number>,\"max_rate\":<number>,\"quantity\":<gold units>,\"pec\":<gold units>}\n"
                "Rules:\n"
                "- server_name MUST be one of these exact names: " + names_list + "\n"
                "- Rates are per 1M gold (e.g. 9k/m = 9000, 6.000/M = 6000).\n"
                "- quantity/pec in absolute gold units (100M = 100000000, 10m pecahan = 10000000).\n"
                "- If a field is unknown use null. Ignore non-AION games (WOW, etc).\n"
                "- One JSON object per offer; a post may contain many offers.\n\n"
                "Post:\n" + message[:4000]
            )

            async with httpx.AsyncClient(timeout=90) as client:
                resp = await client.post(
                    'http://localhost:11434/api/generate',
                    json={
                        'model': 'qwen3:8b',
                        'prompt': prompt,
                        'stream': False,
                        'options': {'temperature': 0.1, 'num_predict': 2000},
                    })
            raw = resp.json().get('response', '')
            logger.info(f"Ollama raw response ({len(raw)} chars)")

            # qwen3 kadang output <think>...</think> lalu JSON — ambil bagian JSON saja
            raw = re.sub(r'<think>.*?</think>', '', raw, flags=re.DOTALL).strip()
            m = re.search(r'\[.*\]', raw, flags=re.DOTALL)
            if not m:
                logger.warning("Ollama: tidak ada JSON array di response")
                return []
            data = json.loads(m.group(0))
            if not isinstance(data, list):
                return []

            return self._validate_ai_offers(data)

        except Exception as e:
            logger.warning(f"Ollama fallback gagal: {e}")
            return []

    def _validate_ai_offers(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Validasi & normalisasi hasil AI — buang yang tidak valid"""
        valid = []
        name_map = {t.lower(): _canonical_name(t) for t in SEARCH_TERMS}
        region_map = {k.lower(): v for k, v in REGION_KEYWORDS.items()}
        region_map.update({'tw': 'Asia', 'taiwan': 'Asia', 'asia east': 'Asia',
                           'na east': 'NA', 'na west': 'NA', 'east': 'NA', 'west': 'NA'})

        for item in data:
            if not isinstance(item, dict):
                continue
            sname = str(item.get('server_name') or '').strip()
            canonical = name_map.get(sname.lower())
            if not canonical:
                continue  # nama world tidak dikenal -> buang

            rate = item.get('min_rate')
            try:
                rate = float(rate)
            except (TypeError, ValueError):
                continue  # wajib ada rate
            if not (100 <= rate <= 50000):
                continue

            info = {
                'server_name': canonical,
                'min_rate': rate,
                'max_rate': float(item.get('max_rate') or rate),
            }

            server = str(item.get('server') or '').strip()
            if server.lower() in region_map:
                info['server'] = region_map[server.lower()]

            faction = str(item.get('faction') or '').strip().lower()
            if faction in ('elyos', 'asmodian', 'asmodion'):
                info['faction'] = 'Asmodian' if faction in ('asmodian', 'asmodion') else 'Elyos'

            for key in ('quantity', 'pec'):
                val = item.get(key)
                try:
                    val = float(val)
                    if val > 0:
                        info[key] = int(val)
                except (TypeError, ValueError):
                    pass

            valid.append(info)

        logger.info(f"Ollama fallback: {len(valid)} offer valid dari {len(data)} hasil AI")
        return valid

    def _extract_single(self, message: str) -> Dict[str, Any]:
        """Extract info dari SATU blok teks offer"""
        try:
            text = message.replace('\n', ' ').replace('\r', ' ')
            text_lower = text.lower()
            
            result = {}
            
            # Extract server (earliest mention wins)
            best_server = None
            for keyword, server in REGION_KEYWORDS.items():
                m = re.search(r'\b' + keyword + r'\b', text_lower)
                if m and (best_server is None or m.start() < best_server[1]):
                    best_server = (server, m.start())
            if best_server:
                result['server'] = best_server[0]
            
            # Extract server name (earliest mention in text wins, alias->kanonik)
            best_name = None
            for term in SEARCH_TERMS:
                m = re.search(r'\b' + re.escape(term.lower()) + r'\b', text_lower)
                if m and (best_name is None or m.start() < best_name[1]):
                    best_name = (_canonical_name(term), m.start())
            if best_name:
                result['server_name'] = best_name[0]
            result['_server_pos'] = best_name[1] if best_name else None

            # Special case: jika ada kata "ALL" sebagai world dan tidak ada world name valid, gunakan ALL
            if not best_name:
                all_match = re.search(r'\ball\b', text_lower)
                if all_match:
                    result['server_name'] = 'ALL'
                    result['_server_pos'] = all_match.start()
            
            # Extract faction (nearest to server name, else earliest)
            # Support typo: asmodion -> Asmodian
            faction_regex = r'\b(asmodian|asmodion|elyos)\b'
            faction_map = {'asmodian': 'Asmodian', 'asmodion': 'Asmodian', 'elyos': 'Elyos'}
            faction_matches = []
            for m in re.finditer(faction_regex, text_lower):
                faction_matches.append((m.start(), faction_map[m.group(1)]))
            if faction_matches:
                pos = result.get('_server_pos')
                if pos is not None:
                    faction_matches.sort(key=lambda x: abs(x[0] - pos))
                else:
                    faction_matches.sort(key=lambda x: x[0])
                result['faction'] = faction_matches[0][1]
            
            # Extract rate (k-suffix handled first to avoid 'rate 9k/m' -> 9)
            rate_patterns = [
                (r'rate\s*[:\-]?\s*(\d+(?:[.,]\d+)*)\s*(k)?', True),
                (r'(\d+(?:[.,]\d+)?)\s*k\s*/\s*m', True),
                (r'(\d+(?:[.,]\d+)*)\s*/\s*m', False),
                (r'(\d+(?:[.,]\d+)?)\s*k\b', True),
            ]
            
            for pattern, is_k in rate_patterns:
                match = re.search(pattern, text_lower)
                if match:
                    num_str = match.group(1)
                    # k multiplier: group(2)=='k' (rate pattern) atau pattern memang k-rate
                    has_k = (match.re.groups >= 2 and match.group(2) == 'k') or \
                            (is_k and match.re.groups < 2)
                    try:
                        if has_k:
                            # k-rate: treat single separator as decimal (6.5k -> 6.5, 6,4k -> 6.4)
                            if re.match(r'^\d{1,3}[.,]\d{1,2}$', num_str):
                                rate = float(num_str.replace(',', '.')) * 1000
                            else:
                                rate = float(num_str.replace('.', '').replace(',', '')) * 1000
                        else:
                            # plain rate: Indonesian thousand separators (6.000 -> 6000, 6,500 -> 6500)
                            rate = float(num_str.replace('.', '').replace(',', ''))
                        result['min_rate'] = rate
                        result['max_rate'] = rate
                        break
                    except:
                        pass
            
            # If no rate, try any number in range 100-10000
            if 'min_rate' not in result:
                rate_with_m = re.findall(r'(\d+(?:[.,]\d+)*)\s*/\s*m', text_lower)
                for num_str in rate_with_m:
                    try:
                        num = float(num_str.replace('.', '').replace(',', ''))
                        if 100 <= num <= 10000:
                            result['min_rate'] = num
                            result['max_rate'] = num
                            break
                    except:
                        pass
                
                if 'min_rate' not in result:
                    all_numbers = re.findall(r'\d+(?:[.,]\d+)*', text_lower)
                    for num_str in all_numbers:
                        try:
                            num = float(num_str.replace('.', '').replace(',', ''))
                            if 100 <= num <= 10000:
                                result['min_rate'] = num
                                result['max_rate'] = num
                                break
                        except:
                            pass
            
            # Extract quantity — skip angka yang didahului pec/pecahan/dp
            # (itu PEC, bukan quantity). Cek konteks tepat sebelum angka.
            qty_match = None
            for pattern in [r'need\s*(\d+)\s*m', r'(\d+)\s*m\s*rate', r'(\d+)\s*m\b']:
                for qm in re.finditer(pattern, text_lower):
                    ctx = text_lower[max(0, qm.start() - 15):qm.start()]
                    if re.search(r'(?:pecahan|pec|dp|dan)\s*$', ctx):
                        continue
                    qty_match = qm
                    break
                if qty_match:
                    break
            if qty_match:
                try:
                    result['quantity'] = int(qty_match.group(1)) * 1000000
                except:
                    pass

            # Fallback: quantity TANPA suffix M, misal "Siel Elyos 100 rate 9k"
            # atau "need 100 gold". Angka <1000 diasumsikan jutaan (100 -> 100M).
            if 'quantity' not in result:
                qty_fb = re.search(
                    r'(?:need|wtb|buy|cari|mau|open|slot)\s+(?:gold|kinah|item)?\s*(\d+(?:[.,]\d+)*)',
                    text_lower)
                if not qty_fb:
                    # angka tepat sebelum kata 'rate' atau '@' ("100 rate 9k", "100 @ 9k")
                    qty_fb = re.search(r'(\d+(?:[.,]\d+)*)\s*(?=\s*(?:rate|@))', text_lower)
                if qty_fb:
                    try:
                        qty = float(qty_fb.group(1).replace('.', '').replace(',', ''))
                        result['quantity'] = int(qty * 1000000) if qty < 1000 else int(qty)
                    except:
                        pass
            
            # Extract PEC — toleran separator (pec.20m, pec:20m, pecahan 20/M, dp 10m)
            # Ambil angka PERTAMA setelah keyword pec/pecahan/dp.
            # Angka <1000 dianggap jutaan (20 -> 20M); tanpa suffix M pun tetap terbaca.
            pec_match = re.search(
                r'\b(?:pecahan|pec|dp)\b\D{0,4}?(\d+(?:[.,]\d+)?)\s*(?:m|jt|juta)?\b',
                text_lower)
            if pec_match:
                try:
                    pec_val = float(pec_match.group(1).replace('.', '').replace(',', ''))
                    result['pec'] = int(pec_val * 1000000) if pec_val < 1000 else int(pec_val)
                except:
                    pass
            
            result.pop('_server_pos', None)
            logger.info(f"Extracted bandar info (regex): {result}")
            return result
            
        except Exception as e:
            logger.error(f"Failed to extract bandar info: {e}")
            return {}
    
    def check_match(self, sell_offer: Dict[str, Any], bandar_post: Dict[str, Any]) -> Tuple[bool, str]:
        """Cek apakah jualan cocok dengan yang bandar cari (rule-based)"""
        try:
            # Match server (case-insensitive)
            sell_server = (sell_offer.get('server') or '').lower()
            bandar_server = (bandar_post.get('server') or '').lower()
            if sell_server != bandar_server:
                return False, f"Server tidak cocok: {sell_offer.get('server')} vs {bandar_post.get('server')}"
            
            # Match server name (case-insensitive)
            # Cek world KECUALI bandar tulis "ALL" atau bandar tidak punya world
            sell_server_name = (sell_offer.get('server_name') or '').lower()
            bandar_server_name = (bandar_post.get('server_name') or '').lower()
            # Kalau bandar punya world spesifik (bukan ALL), harus sama
            if bandar_server_name and bandar_server_name != 'all':
                if sell_server_name != bandar_server_name:
                    return False, f"Server name tidak cocok: {sell_offer.get('server_name')} vs {bandar_post.get('server_name')}"
            
            # Match faction (case-insensitive)
            sell_faction = (sell_offer.get('faction') or '').lower()
            bandar_faction = (bandar_post.get('faction') or '').lower()
            if sell_faction != bandar_faction:
                return False, f"Faction tidak cocok: {sell_offer.get('faction')} vs {bandar_post.get('faction')}"
            
            # Match rate — deal jalan kalau rate yang BANDAR BAYAR >= rate yang USER MINTA.
            # Rate bandar lebih tinggi = makin untung untuk user -> tetap match.
            user_rate = sell_offer.get('rate', 0)
            min_rate = bandar_post.get('min_rate', 0)
            max_rate = bandar_post.get('max_rate', float('inf'))

            if max_rate == min_rate:
                # Fixed rate bandar
                if user_rate > min_rate:
                    return False, f"Rate lebih rendah: minta {user_rate} > bayar {min_rate}"
            else:
                # Range rate bandar — cukup ada overlap di atas rate user
                if user_rate > max_rate:
                    return False, f"Rate lebih rendah: minta {user_rate} > max {max_rate}"
            
            # Quantity check dihapus — biarkan PM terkirim walau stok kurang (nego manual di chat)
            # if user_qty < bandar_qty:
            #     return False, f"Quantity tidak cukup: {user_qty} < {bandar_qty}"

            return True, "Cocok semua kriteria"

        except Exception as e:
            logger.error(f"Failed to check match: {e}")
            return False, f"Error: {str(e)}"

    def check_match_wow(self, sell_offer: Dict[str, Any], bandar_post: Dict[str, Any]) -> Tuple[bool, str]:
        """Cek match untuk WOW"""
        try:
            # Match realm type (case-insensitive)
            sell_realm = (sell_offer.get('realm_type') or '').lower()
            bandar_realm = (bandar_post.get('realm_type') or '').lower()
            if sell_realm != 'all' and sell_realm != bandar_realm:
                return False, f"Realm type tidak cocok: {sell_offer.get('realm_type')} vs {bandar_post.get('realm_type')}"

            # Match region (case-insensitive)
            sell_region = (sell_offer.get('region') or '').lower()
            bandar_region = (bandar_post.get('region') or '').lower()
            if sell_region != 'all' and sell_region != bandar_region:
                return False, f"Region tidak cocok: {sell_offer.get('region')} vs {bandar_post.get('region')}"

            # Match server (case-insensitive)
            sell_server = (sell_offer.get('server_name') or '').lower()
            bandar_server = (bandar_post.get('server_name') or '').lower()
            if bandar_server and bandar_server != 'all':
                if sell_server != bandar_server:
                    return False, f"Server tidak cocok: {sell_offer.get('server_name')} vs {bandar_post.get('server_name')}"

            # Match faction (case-insensitive)
            sell_faction = (sell_offer.get('faction') or '').lower()
            bandar_faction = (bandar_post.get('faction') or '').lower()
            if sell_faction != 'all' and sell_faction != bandar_faction:
                return False, f"Faction tidak cocok: {sell_offer.get('faction')} vs {bandar_post.get('faction')}"

            # Match delivery (case-insensitive)
            sell_delivery = (sell_offer.get('delivery') or '').lower()
            bandar_delivery = (bandar_post.get('delivery') or '').lower()
            if sell_delivery != 'all' and sell_delivery != bandar_delivery:
                return False, f"Delivery tidak cocok: {sell_offer.get('delivery')} vs {bandar_post.get('delivery')}"

            # Match rate
            user_rate = sell_offer.get('rate', 0)
            bandar_rate = bandar_post.get('min_rate', 0)
            if user_rate > bandar_rate:
                return False, f"Rate lebih rendah: minta {user_rate} > bayar {bandar_rate}"

            return True, "Cocok semua kriteria WOW"

        except Exception as e:
            logger.error(f"Failed to check match WOW: {e}")
            return False, f"Error: {str(e)}"
    
    def generate_offer_message(self, sell_offer: Dict[str, Any]) -> str:
        """Generate pesan penawaran (template)"""
        return f"""Halo kak, saya ada stok gold untuk {sell_offer.get('server')} {sell_offer.get('server_name')} ({sell_offer.get('faction')}).
Rate: {sell_offer.get('rate')}/M
Quantity: {sell_offer.get('quantity')}M
Pec: {sell_offer.get('pec')}M

Minat? PM ya kak. Terima kasih 🙏"""