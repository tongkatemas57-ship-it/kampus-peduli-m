# Kampus Peduli â€” Portal Donasi & Kas Baksos Kampus

**Tugas Besar UAS Cloud Computing & Containerization** Â· Kelompok M Â· Telkom University

## Tim

| Nama | NIM | Rancangan pembagian peran |
|---|---|---|
| Nabil Wiryawan | 101012300383 | Backend REST API, SQLite, Docker/Nginx, k6 dan analisis hasil |
| FARHAN FAIZAL PIHERIN | 1101213403 | Frontend, integrasi UI, Jenkins CI/CD, dokumentasi dan video |

Jumlah anggota dua orang telah mendapat persetujuan dosen berdasarkan keterangan kelompok. Pembagian peran di atas adalah usulan; sesuaikan dengan kontribusi aktual sebelum pengumpulan. Riwayat commit harus dibuat oleh masing-masing anggota melalui akun GitHub sendiri.

## Tujuan dan lingkup

Kampus Peduli adalah aplikasi akademik untuk mencatat donasi masuk dan penyaluran dana bantuan per pos. Sistem menghitung transparansi total masuk, total keluar, dan saldo tersisa dengan transaksi database konsisten. Pengguna dapat mencatat, membaca, memperbarui, mencari, memfilter, serta menghapus kedua jenis transaksi tanpa reload halaman. Nominal disimpan sebagai integer rupiah (bukan floating point). Ini adalah prototipe pencatatan, bukan platform pembayaran; semua data demo fiktif. Jangan gunakan untuk transaksi finansial sungguhan tanpa autentikasi, otorisasi, audit log, TLS, dan kajian keamanan produksi.

## Arsitektur

```mermaid
flowchart LR
    B[Browser pengguna] -->|HTTP 8080| N[Nginx L7 + HTML CSS JS]
    K[Grafana k6 container] -->|HTTP internal| N
    N -->|Round robin: backend:5000| A1[Python API replica 1]
    N -->|Round robin| A2[Python API replica 2]
    N -->|Round robin| A3[Python API replica N]
    A1 --> V[(Named volume social-charity-data / SQLite)]
    A2 --> V
    A3 --> V
    subgraph APP["Docker custom bridge: app-net"]
      N
      A1
      A2
      A3
      K
    end
    G[GitHub main] -->|Push webhook| J[Jenkins pipeline]
    J -->|Build & scale deploy| APP
```

- **Gateway Nginx:** satu port host (8080 secara default) untuk UI statis dan REST API. Nginx menerapkan round robin default. Upstream `backend:5000` menggunakan Docker Embedded DNS `127.0.0.11`, shared upstream zone dan resolusi ulang setiap 2 detik (Nginx OSS 1.28). Tidak ada IP backend yang di-hardcode. Hanya Nginx dan API berada di jalur publik aplikasi.
- **Python API:** menggunakan `http.server.ThreadingHTTPServer` (diperbolehkan panduan UAS), tanpa dependensi pip. Tidak ada port host pada backend, sehingga jumlah replika bebas. Setiap respons API menyertakan hostname kontainer dalam JSON dan header `X-Handled-By` yang diteruskan Nginx.
- **Storage:** seluruh replika berbagi SQLite pada Docker named volume `social-charity-data`. SQLite menggunakan WAL, foreign key, dan `BEGIN IMMEDIATE` sehingga pemeriksaan saldo dan perubahan data berada dalam satu transaksi write lock lintas proses. Volume bukan container/service database terpisah; memenuhi pola storage JSON/SQLite di panduan.
- **Relasi:** setiap transaksi terhubung ke satu pos dana (fund). Donasi menambah saldo pos; pengeluaran mengurangi saldo pos. Pengeluaran lintas pos atau pengubahan/penghapusan donasi yang menyebabkan saldo negatif ditolak (400).
- **Health:** endpoint /health membaca database. Backend healthcheck dan Nginx healthcheck didefinisikan di Compose.
- **CI:** Jenkins memakai project Compose bernama tetap `kampus-peduli-m` agar deployment dari lokasi workspace Jenkins memperbarui klaster yang sama. Frontend dan Nginx config disalin saat build, bukan bind-mount dari Jenkins container.

```mermaid
erDiagram
    FUNDS ||--o{ DONATIONS : menerima
    FUNDS ||--o{ EXPENSES : menyalurkan
    FUNDS {
      int id PK
      string name
    }
    DONATIONS {
      int id PK
      int fund_id FK
      string donor
      int amount
      date date
      string note
    }
    EXPENSES {
      int id PK
      int fund_id FK
      string purpose
      int amount
      date date
      string note
    }
```

Saldo pos = SUM(donasi.amount) - SUM(pengeluaran.amount), dan harus >= 0. Saldo global = jumlah saldo seluruh pos. Tidak ada saldo yang di-hardcode atau disimpan sebagai angka ganda.

> Satu host Docker bukan high availability tingkat server: jika host atau volume rusak, semua replika terdampak. Scale manual bukan autoscaling. SQLite merupakan pilihan yang sesuai untuk proyek single-host ringan, bukan penyimpanan multi-host.

## Cara menjalankan (Windows, Docker Desktop)

1. Buka Docker Desktop, pastikan **Linux containers** dan engine aktif. Gunakan VS Code atau PowerShell pada folder root.
2. Jalankan:

```powershell
docker version
docker compose version
docker compose config --quiet
docker compose up -d --build --scale backend=3
docker compose ps
curl.exe -i http://localhost:8080/health
```

Atau satu perintah:
```powershell
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

Buka http://localhost:8080. Jika 8080 sudah dipakai, salin .env.example menjadi .env dan ubah HOST_PORT (contoh 8083); skrip menggunakan port aktual Compose. Jangan mematikan container project lain dengan sembarangan.

Opsional, untuk data contoh yang **jelas fiktif** (jalankan hanya jika kas masih kosong):
```powershell
powershell -ExecutionPolicy Bypass -File scripts/seed-demo.ps1
```

## API dan validasi

| Method | Endpoint | Fungsi | Normal |
|---|---|---|---:|
| GET | /health | Health + ID replika | 200 |
| GET | /funds | Pos bantuan dan saldo | 200 |
| GET | /summary | Total donasi, pengeluaran, saldo dan rincian pos | 200 |
| GET | /donations | Daftar donasi | 200 |
| GET | /donations/{id} | Detail donasi | 200 |
| POST | /donations | Tambah donasi | 201 |
| PUT / PATCH | /donations/{id} | Ubah donasi (lengkap/parsial) | 200 |
| DELETE | /donations/{id} | Hapus donasi bila saldo tetap aman | 200 |
| GET | /expenses | Daftar pengeluaran | 200 |
| GET | /expenses/{id} | Detail pengeluaran | 200 |
| POST | /expenses | Tambah pengeluaran jika saldo cukup | 201 |
| PUT / PATCH | /expenses/{id} | Ubah pengeluaran | 200 |
| DELETE | /expenses/{id} | Hapus pengeluaran | 200 |

Payload contoh donasi:
```json
{"fund_id":1,"donor":"Donatur Demo","amount":100000,"date":"2026-12-22","note":"Data fiktif"}
```

Pengeluaran menggunakan `purpose` sebagai pengganti `donor`. Jenis pos dana: 1 Bantuan Pangan, 2 Pendidikan, 3 Darurat & Kesehatan. Validasi: nama/tujuan tidak kosong, nominal integer 1 sampai 10^12, tanggal ISO yang valid, pos tersedia, catatan maksimal 500 karakter, saldo tiap pos tidak boleh negatif. JSON tidak valid atau saldo kurang: **400**, ID tidak ditemukan: **404**, metode tidak didukung: **405**, storage sementara gagal: **503**.

## Uji sintaks dan fungsional

```powershell
docker compose run --rm --no-deps backend python -m py_compile app.py test_app.py
docker compose run --rm --no-deps backend python -m unittest -v test_app
```

Test suite menguji CRUD lengkap, validasi input, ID/replika, saldo per pos, concurrency write lock, penyimpanan setelah inisialisasi ulang, dan endpoint tidak dikenal. Test memakai database sementara, bukan kas demo. Tujuh test lulus pada pengujian Python lokal selama pengembangan; jalankan lagi pada Docker saat demo.

## Uji load balancing dan data immunity

```powershell
powershell -ExecutionPolicy Bypass -File scripts/smoke.ps1
```

Skrip menampilkan multi-ID lewat header Nginx, menguji tambah/ubah/hapus dan penolakan saldo kurang, menghapus semua backend project ini dengan `docker rm -f`, membuatnya ulang, memverifikasi donasi dan saldo utuh, lalu membersihkan transaksi yang dibuat oleh tes. Hasil tercatat pada results/smoke-*/evidence.txt. Tidak menghapus volume.

Manual:
```powershell
1..12 | ForEach-Object { curl.exe -si http://localhost:8080/health | Select-String "X-Handled-By" }
docker compose up -d --scale backend=3
docker compose ps
docker volume ls --filter name=social-charity-data
```

Jangan menjalankan `docker compose down -v` selama pengujian persistensi. Gunakan `docker compose down` untuk berhenti tanpa menghapus named volume.

## Benchmark Grafana k6: 1 vs 3 replika

Metode: jalankan Grafana k6 container dalam app-net, menggunakan gateway http://nginx, bukan langsung ke backend. Workload read-only terdiri dari /summary, /donations, /expenses setiap iterasi dan jeda 50 ms. Profil VU: 0â†’20 dalam 10s, 20â†’50 dalam 20s, steady 50 selama 30s, 50â†’0 dalam 10s. Setiap skenario memakai workload dan dataset sama, host dan versi image sama, warm-up lima request, serta jeda 6 detik antar-run. Default tiga pengulangan per skenario; median per metrik dilaporkan. Jangan jalankan workload berat lain, edit data, atau jalankan Jenkins secara bersamaan dengan benchmark.

```powershell
# Durasi sekitar 8â€“10 menit di luar pull image.
powershell -ExecutionPolicy Bypass -File scripts/benchmark.ps1 -Runs 3 -Replicas 3 -PeakVUs 50
```

Untuk demo live satu run:
```powershell
docker compose up -d --scale backend=3
docker compose run --rm -e REPLICAS=3 -e PEAK_VUS=50 -e REPORT_PATH=/results/live-demo.json k6 run /scripts/stress_test.js
```

Target: p(95) < 300 ms, HTTP error rate < 1%, pemeriksaan respons 100%. RPS dihitung oleh k6 sebagai requests per detik, bukan jumlah VU. Exit nonzero akibat threshold dicatat tanpa membuang hasil. Benchmark otomatis mengisi tabel di bawah dari output nyata serta menyimpan CSV, JSON dan transcript.

<!-- BENCHMARK_START -->
Hasil aktual Grafana k6: benchmark-20261222-213733. VU maksimum 50, 3 pengulangan per skenario, ramp 10/20/30/10 detik.

| Replika | Run | RPS | p95 (ms) | Error (%) | Checks (%) | Exit k6 |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 645.21 | 65.75 | 0.00 | 100.00 | 0 |
| 1 | 2 | 632.88 | 67.93 | 0.00 | 100.00 | 0 |
| 1 | 3 | 607.70 | 75.79 | 0.00 | 100.00 | 0 |
| 3 | 1 | 725.05 | 48.40 | 0.00 | 100.00 | 0 |
| 3 | 2 | 713.03 | 48.32 | 0.00 | 100.00 | 0 |
| 3 | 3 | 720.40 | 48.41 | 0.00 | 100.00 | 0 |

**Median per metrik**

| Replika | RPS | p95 (ms) | Error (%) | Checks (%) | Run lulus |
|---:|---:|---:|---:|---:|---:|
| 1 | 632.88 | 67.93 | 0.00 | 100.00 | 3/3 |
| 3 | 720.40 | 48.40 | 0.00 | 100.00 | 3/3 |

- Perubahan throughput: 13.83%. Speedup: 1.14x; scaling efficiency: 37.94%.
- Penurunan p95 (nilai negatif berarti latency meningkat): 28.74%.
- Perubahan error (N minus baseline): 0.00 poin persentase.
- Target setiap run: p95 < 300 ms, error < 1%, checks 100%. Exit nonzero dilaporkan, tidak dibuang.
- Interpretasi: host tunggal berbagi CPU, RAM dan storage SQLite. Scaling tidak selalu memberi peningkatan linear; hasil di atas hanya berlaku untuk workload dan lingkungan ini.
- Bukti: [hasil mentah dan konfigurasi eksperimen](results/benchmark-20261222-213733/).
<!-- BENCHMARK_END -->

## CI/CD Jenkins + GitHub

Lihat [panduan Jenkins dan GitHub](ci/SETUP.md). Pipeline mendefinisikan empat stage wajib:
1. Checkout SCM dari branch main.
2. Syntax & Integrity Test (Compose config, Python compile dan 7 unit tests; gagal menghentikan deploy).
3. Build & Scale Deploy (build image, backend minimal 2 replica).
4. Health Check Verification (curl -f ke endpoint Nginx, dengan retry kesiapan).

Jenkinsfile mendaftarkan trigger `githubPush()`. Status eksekusi aktual dan webhook perlu diverifikasi di Jenkins/GitHub lokal kelompok. Jangan menyatakan webhook berhasil jika belum ada bukti push dan build otomatis. Jangan commit PAT, credential, atau password.

## Evidence dan video

Gunakan [panduan eksekusi dan storyboard](PANDUAN_PENGUMPULAN.md). Bukti wajib: CRUD/UI, header X-Handled-By, pengujian 1 vs N k6, hapus paksa backend dan data utuh, pipeline otomatis yang dipicu GitHub webhook, serta commit relevan dari setiap anggota. README ini bukan pengganti video 6â€“8 menit.

## Referensi

- Panduan Tugas Besar UAS Cloud Computing & Containerization, dosen CSO (PDF kelas), hlm. 1â€“5.
- Modul Praktikum NGINX Docker k6 Revisi (materi kelas), khususnya prosedur verifikasi routing dan metode benchmark.
- Docker Compose networking: https://docs.docker.com/compose/how-tos/networking/
- Docker Volumes: https://docs.docker.com/engine/storage/volumes/
- Nginx upstream module: https://nginx.org/en/docs/http/ngx_http_upstream_module.html
- SQLite transactions: https://www.sqlite.org/lang_transaction.html
- k6 options dan summary: https://grafana.com/docs/k6/latest/using-k6/k6-options/reference/
- Jenkins GitHub plugin: https://plugins.jenkins.io/github/


CI/CD webhook relay uses an ngrok HTTPS tunnel for local demonstrations.
