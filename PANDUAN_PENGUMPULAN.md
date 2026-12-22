# Kelompok M — Rencana eksekusi 4 jam dan video UAS

## Prioritas sesuai rubrik

| Komponen | Bobot | Bukti yang wajib disiapkan |
|---|---:|---|
| Nginx LB + k6 | 25% | 3 ID, benchmark 1 vs 3 (3x tiap skenario), tabel RPS/p95/error |
| Docker Compose + Network | 20% | docker compose ps, nginx upstream, custom app-net, backend tanpa host ports, named volume |
| Backend dan UI | 20% | CRUD kedua entitas + HTTP 400/404 + kontrol saldo |
| Jenkins | 15% | 4 stage hijau akibat GitHub webhook, PAT dipakai aman |
| Data immunity | 10% | Transaksi tersimpan sebelum/sesudah docker rm -f semua backend |
| README + video | 10% | Identitas, diagram, endpoint, benchmark aktual, video 6–8 menit |

## Jadwal 4 jam (mulai sekarang)
- 0–25 menit: extract paket, Docker Desktop start, start.ps1, cek dashboard & API; satu anggota setup repo, anggota lain mulai Jenkins.
- 25–65 menit: jalankan smoke, data demo dan benchmark; dokumentasikan bukti. Jangan benchmark bersamaan dengan build Jenkins/pekerjaan CPU berat.
- 65–130 menit: integrasikan GitHub dengan Jenkins (ci/SETUP.md), lakukan push sungguhan dari masing-masing anggota, periksa webhook dan pipeline.
- 130–165 menit: validasi README, screenshot/output, rehearsal video dan tulis script narasi berdasarkan angka aktual.
- 165–205 menit: rekam demo 6–8 menit, upload video, periksa link dapat diakses oleh dosen.
- 205–240 menit: buffer untuk debugging, git push bukti terbaru, kumpulkan tautan repository dan video melalui LMS.

Kerja paralel: Nabil mengurus deployment + pengujian; Farhan review UI, repo/CI dan perekaman. Pastikan pembagian mencerminkan kontribusi sungguhan, bukan sekadar klaim.

## Eksekusi paling cepat (PowerShell, root project)

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
powershell -ExecutionPolicy Bypass -File scripts/smoke.ps1
powershell -ExecutionPolicy Bypass -File scripts/seed-demo.ps1
powershell -ExecutionPolicy Bypass -File scripts/benchmark.ps1 -Runs 3 -Replicas 3 -PeakVUs 50
powershell -ExecutionPolicy Bypass -File scripts/start-jenkins.ps1
```

Jika seed menolak karena data sudah ada, jangan memaksa; gunakan data yang ada selama seluruh benchmark. Jika benchmark gagal threshold, jangan menghapus hasil. Baca metrik dan bottleneck. Jika waktu sempit, `-Runs 1` masih memenuhi perbandingan minimum 1 vs 3; tiga pengulangan lebih baik. Gunakan parameter dan dataset identik untuk kedua skenario.

Setelah benchmark, buka README.md. Tabel diisi otomatis dari JSON k6. Bukti di folder results. Ikuti ci/SETUP.md untuk GitHub dan webhook. **Harus ada rekam langsung:** script tidak otomatis membuat video atau mengakses LMS.

## Storyboard video demo (target 7 menit 30 detik)

| Waktu | Tampilkan dan narasikan |
|---|---|
| 00:00–00:25 | Perkenalan Kelompok M, nama/NIM, topik, tujuan: transparansi hubungan donasi dan pengeluaran. |
| 00:25–01:40 | Browser UI: tambah donasi fiktif Rp100.000 pada Bantuan Pangan; tambah pengeluaran Rp25.000; ubah pengeluaran Rp30.000; tunjukkan perubahan saldo; coba overspending (HTTP 400); hapus pengeluaran, saldo pulih. |
| 01:40–02:20 | README diagram; docker compose ps; nginx.conf upstream; tampilkan 12 health request dengan X-Handled-By. Jelaskan 3 ID berbeda dan DNS Docker. |
| 02:20–03:55 | Tunjukkan hasil aktual benchmark 1 vs 3 dari README dengan RPS, p95, error dan threshold. Jalankan LIVE satu run 70 detik via grafana/k6 dengan 3 backend. Tampilkan progress k6. Jelaskan sharing resource host, tidak mengklaim speedup bila hasil tidak mendukung. |
| 03:55–04:45 | Data immunity: catat ID/nama/nominal donasi, jalankan smoke.ps1 (atau manual docker rm -f seluruh backend dan up --scale backend=3), tunjukkan data sebelum/sesudah. |
| 04:45–06:50 | Git push perubahan nyata; tunjukkan GitHub webhook Recent Deliveries 2xx serta Jenkins build otomatis dengan stage Checkout, Syntax Test, Build Deploy, Health Check dan curl status sehat. Jika build >2 menit, percepat bagian tunggu tanpa menghilangkan bukti push dan build yang sama (jelaskan potongan waktu). |
| 06:50–07:30 | Kesimpulan berdasarkan hasil asli, keterbatasan single-host + SQLite, lokasi repo, commit kedua anggota. |

Gunakan terminal besar dan browser zoom 100–125%; jangan rekam PAT, password, secret webhook, atau data pribadi di luar identitas tim yang diperlukan. Tampilkan command sebelum hasil. Pastikan audio jelas, 6–8 menit. Unggah video ke platform yang diterima dosen, uji akses memakai jendela incognito bila link publik/unlisted.

## Checklist terakhir (jangan centang sebelum benar-benar terbukti)

- [ ] Repository GitHub yang dapat diakses dosen, lengkap source, Jenkinsfile, docker-compose.yml, README.
- [ ] Nabil dan Farhan memiliki commit relevan yang terverifikasi pada main.
- [ ] Dashboard bekerja, CRUD dua entitas, validasi saldo dan HTTP status.
- [ ] docker compose ps menunjukkan >=2 backend; header dari >=2 ID.
- [ ] results berisi bukti Data Immunity asli.
- [ ] README berisi RPS/p95/error asli 1 vs N; JSON k6 tersedia.
- [ ] Jenkins 4 stage sukses **dipicu push otomatis**; bukti GitHub delivery dan log build.
- [ ] Video 6–8 menit dapat dibuka dosen dan memuat semua lima uji.
- [ ] Kumpulkan link repo + link video lewat form LMS yang disediakan.
