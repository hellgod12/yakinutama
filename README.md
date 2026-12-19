# YAKINUTAMA - Website Tenda Modern

Website e-commerce sederhana untuk jualan tenda dengan animasi keren dan integrasi WhatsApp.

## 📁 Struktur File

- `index.html` - Halaman utama website
- `style.css` - Stylesheet untuk tampilan dan animasi
- `script.js` - JavaScript untuk interaksi dan render produk
- `products.json` - **File data produk (edit ini untuk tambah/ubah produk)**

## 🛠 Cara Menambah/Mengubah Produk

Buka file `products.json` dan edit sesuai format berikut:

```json
{
  "id": 1,
  "nama": "Nama Produk",
  "foto": "images/1.jpg",
  "deskripsi": "Deskripsi produk",
  "harga": 1000000,
  "spesifikasi": [
    "Spesifikasi 1",
    "Spesifikasi 2"
  ],
  "whatsapp": "6281234567890"
}
```

### Penjelasan Field:
- `id`: Nomor unik untuk setiap produk (1, 2, 3, ...)
- `nama`: Nama produk yang ditampilkan
- `foto`: Nama file foto di folder `images/` (contoh: `images/1.jpg`) - beri nama sesuai ID
- `deskripsi`: Deskripsi singkat produk
- `harga`: Harga dalam angka (tanpa titik atau Rp)
- `spesifikasi`: Array spesifikasi produk
- `whatsapp`: Nomor WhatsApp untuk pemesanan

### 📸 Cara Ganti Foto (MUDAH!):
**Sistem Super Sederhana:** Beri nama file sesuai ID produk
- ID 1 → simpan foto sebagai `images/1.jpg`
- ID 2 → simpan foto sebagai `images/2.jpg`
- ID 3 → simpan foto sebagai `images/3.jpg`

**Tidak perlu edit JSON untuk ganti foto!** Cukup:
1. Simpan foto dengan nama sesuai ID
2. Masukkan ke folder `images/`
3. Refresh website - otomatis muncul!

Lihat panduan lengkap di file **`CARA_GANTI_FOTO.md`**

### Contoh Menambah Produk Baru:

1. Buka `products.json`
2. Copy blok produk terakhir
3. Paste di bawahnya
4. Ubah `id` (naik 1 angka, misal dari 6 jadi 7)
5. Ubah `foto` jadi `images/7.jpg`
6. Ubah data lain (nama, deskripsi, harga, spesifikasi)
7. Simpan foto sebagai `7.jpg` di folder `images/`
8. Save file dan refresh website

### Contoh Menghapus Produk:

1. Buka `products.json`
2. Hapus blok produk yang ingin dihapus
3. Save file

## 📺 Cara Pasang Google Ads

### 1. Buat Akun Google AdSense
- Kunjungi https://adsense.google.com
- Buat akun dan verifikasi website

### 2. Dapatkan Kode Ads
- Setelah disetujui, dapatkan `data-ad-client` (ca-pub-XXXXXXXXXXXXXXXX)
- Buat ad unit dan dapatkan `data-ad-slot`

### 3. Update File `index.html`

**Langkah A: Uncomment Google Ads Script di `<head>`**
```html
<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-XXXXXXXXXXXXXXXX"
     crossorigin="anonymous"></script>
```
Ganti `ca-pub-XXXXXXXXXXXXXXXX` dengan data-ad-client Anda.

**Langkah B: Uncomment Script di sebelum `</body>`**
```html
<script>
    (adsbygoogle = window.adsbygoogle || []).push({});
</script>
```

**Langkah C: Update Slot Ads di HTML**
Cari bagian `<!-- Google Ads Slot -->` dan uncomment kode ads:
```html
<ins class="adsbygoogle"
     style="display:block"
     data-ad-client="ca-pub-XXXXXXXXXXXXXXXX"
     data-ad-slot="XXXXXXXXXX"
     data-ad-format="horizontal"></ins>
```

### 4. Hapus Placeholder
Setelah ads aktif, hapus baris `<p class="ads-placeholder">...</p>` dari CSS dan HTML.

## 🎨 Fitur Website

- ✅ Animated gradient background
- ✅ Typing animation di hero section
- ✅ 3D card hover effect
- ✅ Scroll progress bar
- ✅ Floating particles
- ✅ Parallax scrolling
- ✅ Loading animation
- ✅ Mouse trail effect
- ✅ Responsive design (mobile friendly)
- ✅ Smooth scroll navigation
- ✅ WhatsApp integration
- ✅ Google Ads ready slots

## 🚀 Cara Menjalankan

### Opsi 1: Menggunakan Live Server (VS Code)
1. Install extension "Live Server" di VS Code
2. Klik kanan di `index.html`
3. Pilih "Open with Live Server"

### Opsi 2: Menggunakan Python
```bash
python -m http.server 8000
```
Lalu buka http://localhost:8000

### Opsi 3: Menggunakan Node.js
```bash
npx serve
```
Lalu buka http://localhost:3000

### Opsi 4: Buka Langsung
Klik dua kali file `index.html` untuk membuka di browser

## 📝 Catatan Penting

- Pastikan `products.json` valid JSON (gunakan validator jika perlu)
- Harga ditulis dalam angka biasa (contoh: 850000, bukan 850.000)
- Foto bisa pakai URL online atau file lokal di folder yang sama
- Untuk foto lokal, simpan di folder dan masukkan nama file (contoh: "tenda1.jpg")
- Nomor WhatsApp gunakan format 62 (contoh: 6281234567890)

## 🆘 Troubleshooting

**Produk tidak muncul:**
- Cek console browser (F12) untuk error
- Pastikan `products.json` valid JSON
- Pastikan file berada di folder yang sama

**Google Ads tidak muncul:**
- Pastikan data-ad-client dan data-ad-slot benar
- Cek apakah akun AdSense sudah disetujui
- Tunggu beberapa menit untuk ads aktif

**Animasi tidak berjalan:**
- Pastikan JavaScript tidak diblok oleh browser
- Cek console untuk error
- Pastikan semua file tersedia

## 📞 Kontak

Untuk pertanyaan atau bantuan, hubungi via WhatsApp di website.
