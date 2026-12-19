# Installation Instructions

## Step 1: Install Dependencies

Buka CMD atau PowerShell di Windows, lalu jalankan:

```cmd
cd "J:\bot bandar\gold-seller-bot"
pip install -r requirements.txt
```

Atau jika menggunakan PowerShell:

```powershell
cd "J:\bot bandar\gold-seller-bot"
python -m pip install -r requirements.txt
```

## Step 2: Setup Environment Variables

1. Copy file `.env.example` ke `.env`:
```cmd
copy .env.example .env
```

2. Edit file `.env` dengan text editor (Notepad/VSCode):
```
TELEGRAM_API_ID=your_api_id_here
TELEGRAM_API_HASH=your_api_hash_here
OLLAMA_ENDPOINT=http://localhost:11434
OLLAMA_MODEL=llama3
AUTO_SEND=true
LOG_LEVEL=INFO
```

3. Ganti `your_api_id_here` dan `your_api_hash_here` dengan credentials dari my.telegram.org

## Step 3: Verify Ollama

Pastikan Ollama sudah running. Buka CMD dan jalankan:
```cmd
ollama list
```

Jika model llama3 belum ada, pull dulu:
```cmd
ollama pull llama3
```

## Step 4: Run Application

Jalankan aplikasi:
```cmd
python main.py
```

First time run akan minta:
1. Phone number (nomor HP Telegram Anda)
2. Verification code (code yang dikirim ke Telegram)

## Troubleshooting

**Error: Module not found**
- Pastikan dependencies sudah di-install dengan benar
- Coba install manual: `pip install pyrogram customtkinter ollama python-dotenv httpx`

**Error: Cannot connect to Ollama**
- Pastikan Ollama sudah running di background
- Cek dengan browser: http://localhost:11434

**Error: Telegram login failed**
- Cek api_id dan api_hash di .env
- Pastikan internet connection stabil

**Error: GUI not showing**
- Pastikan customtkinter terinstall: `pip install customtkinter`
- Coba update Python ke versi terbaru