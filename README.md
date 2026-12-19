# Gold Seller Bot

Aplikasi GUI Desktop untuk penjual gold game AION2. Bot akan memonitor channel bandar lain dan mengirim penawaran otomatis saat rate yang mereka cari cocok dengan jualan Anda.

## Fitur

- ✅ Input jualan (server, rate, faction, quantity)
- ✅ **Pesan otomatis custom** - tulis pesan sendiri untuk auto-send
- ✅ **Auto-detect SEMUA group** Telegram Anda (tidak perlu add manual)
- ✅ **Auto-send otomatis** saat match dengan server dan rate
- ✅ AI filter untuk match rate (menggunakan Ollama)
- ✅ **Direct message** - kirim pesan langsung ke username
- ✅ In-memory tracking (1x per bandar)
- ✅ Refresh tracking untuk fresh start
- ✅ GUI modern dengan CustomTkinter
- ✅ Single-line message format untuk akurasi PM link

## Requirements

- Python 3.8+
- Ollama (dengan model llama3 atau lainnya)
- Telegram API credentials (dari my.telegram.org)

## Installation

1. Clone atau download project ini

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Setup Ollama:
```bash
# Install Ollama dari ollama.ai
# Pull model
ollama pull llama3
```

4. Setup Telegram API:
- Buka https://my.telegram.org
- Login dengan nomor HP Telegram Anda
- Buat "New Application"
- Copy `api_id` dan `api_hash`

5. Setup environment:
```bash
# Copy .env.example ke .env
cp .env.example .env

# Edit .env dengan credentials Anda
TELEGRAM_API_ID=your_api_id
TELEGRAM_API_HASH=your_api_hash
OLLAMA_ENDPOINT=http://localhost:11434
OLLAMA_MODEL=llama3
```

## Usage

1. Jalankan aplikasi:
```bash
python main.py
```

2. Login ke Telegram (first time only):
- Masukkan phone number
- Masukkan code yang dikirim ke Telegram

3. Setup jualan:
- Masukkan server, rate, faction, quantity
- **Tulis pesan otomatis** di kolom "Pesan Otomatis" (misal: "Halo kak, saya ada stok. Minat?")
- Klik "Save Offer"

4. **Start Monitoring (Auto-Detect ALL Groups)**:
- Klik tombol **"Start Monitoring"** di menu bar
- Bot akan otomatis monitor **SEMUA group** Telegram Anda
- Tidak perlu add channel manual lagi

5. **Auto-Send Otomatis**:
- Saat ada pesan di group yang **match** dengan server dan rate Anda
- Bot akan **otomatis PM** ke bandar dengan pesan yang Anda tulis
- Cek panel kanan untuk melihat status (sent/skipped)

6. **Direct Message (Manual)**:
- Ketik username di kolom "@username"
- Edit pesan di text box
- Klik "Kirim" untuk kirim langsung

7. Refresh tracking:
- Klik "Refresh Tracking" untuk fresh start
- Tracking akan di-reset dan bisa kirim ke semua bandar lagi

## Risks

⚠️ **PERINGATAN**: Automated messaging dapat menyebabkan akun di-ban oleh Telegram.

**Gunakan akun cadangan**, bukan akun utama.

**Best practices:**
- Limit jumlah penawaran per hari (max 10-15)
- Jangan monitor terlalu banyak channel sekaligus
- Monitor untuk warning/error
- Siap dengan kemungkinan ban

## Structure

```
gold-seller-bot/
├── main.py                  # Entry point
├── gui/                     # GUI components
├── telegram/                # Telegram client
├── ai/                      # AI integration (Ollama)
├── tracking/                # In-memory tracking
├── config/                  # Settings
└── requirements.txt
```

## Troubleshooting

**Ollama connection failed:**
- Pastikan Ollama sudah running
- Cek endpoint: http://localhost:11434
- Pastikan model sudah di-pull

**Telegram login failed:**
- Cek api_id dan api_hash
- Pastikan internet connection stabil

**No matches found:**
- Cek kriteria jualan
- Cek apakah channel sudah benar
- Lihat logs untuk debug

## License

Use at your own risk. Developer tidak bertanggung jawab atas akun yang di-ban Telegram.