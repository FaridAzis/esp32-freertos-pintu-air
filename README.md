# Simulasi Sistem Kendali Pintu Air Otomatis Berbasis ESP32 dan FreeRTOS

Proyek Ujian Akhir Semester – Komputasi Tersebar  
Muhammad Farid Azis  
Magister Teknologi Informasi, Universitas Gadjah Mada

## Gambaran sistem

Potensiometer menyimulasikan ketinggian air. ESP32 membaca ADC 12 bit, menentukan status air, mengendalikan LED dan servo SG90, serta mengirimkan sampel pemantauan ke laptop. Server Flask menerima data melalui Wi-Fi/HTTP dan menyajikannya pada web dashboard.

| Status | ADC | LED | Target sudut servo |
| --- | --- | --- | --- |
| NORMAL | 0–1399 | Hijau | 0° (0%) |
| WASPADA | 1400–2799 | Kuning | 45° (50%) |
| BAHAYA | 2800–4095 | Merah | 90° (100%) |

## Arsitektur FreeRTOS

```mermaid
flowchart TD
    P[Potensiometer B10K] --> T1[Task 1 - Sensor]
    T1 --> Q1[Q1 - Nilai ADC]
    Q1 --> T2[Task 2 - Analisis dan Aktuator]
    T2 --> A[LED dan Servo SG90]
    T2 --> Q2[Q2 - Shared Queue]
    Q2 --> T3[Task 3 - Pemantauan Lokal]
    Q2 --> T4[Task 4 - Komunikasi Nirkabel]
    T3 -->|USB| S[Serial Monitor]
    T4 -->|Wi-Fi / HTTP POST| F[Flask - Web Dashboard]
```

- Task 1 – Sensor (prioritas 2): membaca ADC dengan jeda 200 ms, mengisi Q1.
- Task 2 – Analisis dan Aktuator (prioritas 2): menerima ADC dari Q1, menentukan status, mengendalikan LED dan servo, lalu mengisi Q2.
- Task 3 – Pemantauan Lokal (prioritas 1): menerima paket Q2, menampilkan data melalui Serial Monitor, lalu menunggu 600 ms.
- Task 4 – Komunikasi Nirkabel (prioritas 1): ketika Wi-Fi terhubung, menerima paket Q2 dan mengirim JSON melalui HTTP POST; jeda 1.000 ms setelah percobaan pengiriman.

Q1 dan Q2 masing-masing berkapasitas satu pesan. Q1 membawa nilai ADC, sedangkan Q2 membawa nomor paket, ADC, status, dan target sudut servo. Kedua Queue menggunakan `xQueueOverwrite()` untuk menyimpan nilai terbaru. Task 3 dan Task 4 menggunakan `xQueueReceive()` pada Q2 yang sama. Setiap paket hanya dapat diambil oleh satu task. Penerima ditentukan oleh kesiapan task dan penjadwalan FreeRTOS, bukan nilai ADC atau urutan bergantian. Paket yang belum diambil dapat tergantikan oleh paket terbaru. Pengendalian aktuator dilakukan sebelum paket masuk Q2.

## Perangkat dan wiring

| Komponen | Sambungan |
| --- | --- |
| Potensiometer B10K | Wiper GPIO 34; ujung 3,3 V dan GND |
| LED merah | GPIO 25, resistor seri |
| LED kuning | GPIO 26, resistor seri |
| LED hijau | GPIO 27, resistor seri |
| Servo SG90 | Sinyal GPIO 32; daya adaptor DC 5 V/3 A |

ESP32 memperoleh daya melalui USB laptop. Hubungkan GND adaptor servo dan GND ESP32. Wi-Fi menggunakan radio internal ESP32.

## Struktur proyek

```text
UAS_Komputasi_Tersebar/
├── program/
│   └── program.ino
├── server/
│   ├── app.py
│   ├── requirements.txt
│   ├── static/
│   ├── templates/
│   └── tests/test_api.py
├── docs/                  # Foto dan bukti pengujian
├── README.md
└── .gitignore
```

## Cara menjalankan

Unduh repositori melalui **Code → Download ZIP**, atau jalankan:

```bash
git clone https://github.com/FaridAzis/esp32-freertos-pintu-air.git
cd esp32-freertos-pintu-air
```

### 1. Server Flask

Diperlukan Python 3 dan akses untuk menginstal dependensi. Dari direktori proyek:

```bash
cd server
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Folder `.venv` dibuat secara lokal dan tidak disertakan dalam repositori. Instalasi dependensi cukup dilakukan pada penggunaan pertama. Untuk menjalankan kembali server pada macOS, dari direktori proyek gunakan:

```bash
cd server
source .venv/bin/activate
python app.py
```

Hentikan server dengan `Control + C`.

Pada Windows, aktivasi virtual environment melalui `.venv\Scripts\activate` di Command Prompt, dan gunakan `py -3` untuk membuat environment jika diperlukan.

Server mendengarkan pada port 8080. Hubungkan laptop dan ESP32 ke jaringan Wi-Fi yang sama. Pastikan firewall laptop mengizinkan akses lokal ke port 8080. Pada macOS, alamat IP laptop dapat diperiksa melalui `ipconfig getifaddr en0`.

### 2. Arduino IDE

1. Pasang board package ESP32 dari Espressif Systems dan library ESP32Servo.
2. Buka `program/program.ino`, pilih ESP32 Dev Module dan port perangkat.
3. Sesuaikan `ssid`, `password`, dan `url` dengan jaringan yang digunakan. URL berbentuk `http://IP_LAPTOP:8080/api/data`.
4. Verify dan Upload, lalu buka Serial Monitor pada 115200 baud.
5. Pastikan paket `[USB]`, `[Wi-Fi]` dan respons HTTP 201 muncul.

### 3. Dashboard

- Monitoring: http://localhost:8080/
- Komunikasi Antartask: http://localhost:8080/komunikasi

ESP32 mengirim JSON ke `POST /api/data`. Dashboard membaca data melalui `GET /api/data`. Server menyimpan hingga 60 sampel terakhir di RAM dan menghitung rata-rata ADC. Informasi Queue merupakan snapshot yang dikirim ESP32, bukan pengamatan langsung setiap saat.

## Pengujian

Putar potensiometer pada tiga rentang ADC dan amati LED, servo, Serial Monitor, serta dashboard. Bandingkan nomor paket USB dan Wi-Fi untuk melihat mekanisme Shared Queue. Untuk menguji gangguan komunikasi server, hentikan Flask sementara, amati log USB dan kegagalan HTTP, lalu jalankan kembali Flask dengan IP dan port yang sama. Periksa apakah HTTP 201 kembali muncul tanpa mengunggah ulang program.

Uji API otomatis (dijalankan dari folder `server` dengan virtual environment aktif):

```bash
python -m unittest discover -s tests -v
```

## Dokumentasi pengujian aktual — 7 Desember 2026

### Rangkaian prototipe

![Rangkaian ESP32, potensiometer, LED, servo, dan adaptor](docs/rangkaian.png)

### Dashboard Monitoring

![Monitoring aktual](docs/monitoring.png)

### Komunikasi Antartask

![Diagram komunikasi pada dashboard aktual](docs/komunikasi-antartask.png)

### Shared Queue dan pengiriman data

![Serial Monitor saat komunikasi berjalan normal](docs/serial-normal.png)

Pada cuplikan, paket 39, 42, 45 dan 48 diambil oleh Task 3. Paket 44 diambil oleh Task 4 dan diterima server dengan respons HTTP 201.

### Gangguan dan pemulihan komunikasi server

![Serial Monitor saat komunikasi server pulih](docs/serial-pemulihan.png)

Percobaan pengiriman paket 804 gagal (-1), sedangkan paket 810 berhasil diterima server (HTTP 201). Log USB tetap berjalan. Pengujian ini menunjukkan pemulihan komunikasi server, bukan pemulihan otomatis ketika alamat IP berubah.

## Batasan

Nilai ketinggian air bersifat relatif dalam simulasi. Sudut servo adalah target perintah, bukan posisi terukur. Debit, curah hujan, dan kapasitas saluran hilir tidak dimodelkan. Serial Monitor dan dashboard dapat menerima sampel berbeda. Jika alamat IP laptop berubah, URL server pada program harus disesuaikan. Data riwayat server berada di RAM dan hilang ketika server dihentikan. Flask digunakan pada jaringan lokal untuk demonstrasi, bukan layanan produksi publik.

## Catatan pengumpulan

Kode program dan tampilan dashboard dipertahankan sebagaimana versi pengujian. Konfigurasi jaringan di dalam program perlu disesuaikan pada lingkungan lain. Jangan mengunggah konfigurasi Wi-Fi pribadi ke repositori publik. Virtual environment dan cache tidak disertakan; dependensi dibuat kembali menggunakan requirements.txt.
