# 📸 Cara Ganti Foto Produk

## 🎯 Sistem Penamaan Sederhana

Foto diberi nama sesuai **ID produk** di `products.json`:

```
images/
├── 1.jpg    → Produk ID 1 (Tenda Camping Premium)
├── 2.jpg    → Produk ID 2 (Tenda Glamping Luxury)
├── 3.jpg    → Produk ID 3 (Tenda Event Pro)
├── 4.jpg    → Produk ID 4 (Tenda Portable Quick)
├── 5.jpg    → Produk ID 5 (Tenda Family Large)
└── 6.jpg    → Produk ID 6 (Tenda Dome Sport)
```

---

## 📝 Langkah Ganti Foto:

### 1. Siapkan Foto
- Resize foto ke ukuran sekitar 400x300 pixel (opsional tapi direkomendasikan)
- Simpan dalam format JPG atau PNG

### 2. Rename File
Ganti nama file sesuai ID produk:
- Foto untuk produk pertama → `1.jpg`
- Foto untuk produk kedua → `2.jpg`
- Dan seterusnya...

### 3. Masukkan ke Folder
Letakkan file foto ke folder `images/`

### 4. Selesai!
Refresh website - foto otomatis muncul

---

## 🔗 Cara Cocokkan Foto dengan Produk

Buka `products.json` dan lihat:

```json
{
  "id": 1,                    // ← ID 1
  "nama": "Tenda Camping Premium",
  "foto": "images/1.jpg",     // ← Pakai file 1.jpg
  ...
}
```

**Aturan sederhana:**
- ID 1 → file `1.jpg`
- ID 2 → file `2.jpg`
- ID 3 → file `3.jpg`
- dst.

---

## ➕ Cara Tambah Produk Baru dengan Foto

### 1. Tambah di `products.json`:
```json
{
  "id": 7,                    // ← ID baru (7)
  "nama": "Nama Produk Baru",
  "foto": "images/7.jpg",     // ← Pakai file 7.jpg
  "deskripsi": "Deskripsi...",
  "harga": 1000000,
  "spesifikasi": ["Spesifikasi 1", "Spesifikasi 2"],
  "whatsapp": "6281234567890"
}
```

### 2. Simpan foto sebagai `7.jpg` di folder `images/`

### 3. Refresh website - foto otomatis muncul!

---

## ❓ FAQ

**Q: Format foto apa yang boleh?**
A: JPG, JPEG, PNG, atau format gambar web lainnya.

**Q: Ukuran foto berapa?**
A: Bebas, tapi disarankan 400x300 pixel atau rasio 4:3.

**Q: Bisa pakai nama file lain?**
A: Bisa! Ubah di `products.json`:
```json
"foto": "images/nama-foto-anda.jpg"
```

**Q: Foto tidak muncul?**
A: Cek:
- File foto ada di folder `images/`
- Nama file sesuai dengan yang di `products.json`
- Case sensitive (huruf besar/kecil berpengaruh)

**Q: Bisa pakai URL online?**
A: Bisa! Ganti dengan URL:
```json
"foto": "https://url-foto-anda.jpg"
```

---

## 💡 Tips

- **Backup foto** - simpan foto asli di tempat lain
- **Kompres foto** - pakai TinyPNG atau tools lain untuk kecilkan ukuran
- **Rename batch** - kalau banyak foto, bisa rename sekaligus dengan file manager
- **Test dulu** - upload 1-2 foto dulu untuk test

---

## 🚀 Contoh Praktis

**Scenario:** Anda mau ganti foto produk ID 3

1. Buka folder `images/`
2. Hapus file `3.jpg` yang lama (kalau ada)
3. Simpan foto baru sebagai `3.jpg`
4. Refresh browser → foto baru muncul otomatis!

**Selesai! Tidak perlu edit apa-apa lagi.** ✅
