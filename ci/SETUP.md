# Setup GitHub + Jenkins (Windows/Docker Desktop)

## 1. Repositori GitHub dan commit dua anggota

Buat repository **kampus-peduli-m** melalui https://github.com/new, pilih private/public menurut aturan dosen, jangan centang initial README karena source sudah ada. Jika private, beri dosen akses sesuai instruksi LMS. Buka terminal PowerShell di root folder paket.

Usulan kontribusi (jangan memalsukan commit atau memakai nama/akun teman):

**Nabil**, setelah memeriksa dan menyesuaikan backend/Compose:

```powershell
git init -b main
git add backend nginx docker-compose.yml tests scripts .gitignore .dockerignore .env.example
git commit -m "Implement transactional donation API, Docker scaling and k6"
git add frontend README.md PANDUAN_PENGUMPULAN.md ci Jenkinsfile results/.gitkeep
git commit -m "Integrate web interface and CI pipeline"
git remote add origin https://github.com/USERNAME/kampus-peduli-m.git
git push -u origin main
```

Ganti USERNAME dengan nama akun. Jika GitHub meminta autentikasi, gunakan browser/Git Credential Manager atau GitHub CLI. Jangan masukkan token ke URL Git. Jika belum ada git identity, set nama dan email milik akun sendiri (`git config user.name "..."`, `git config user.email "..."`).

**Farhan**: dari akun GitHub Nabil: Settings → Collaborators → undang Farhan (Farhan menerima undangan). Farhan clone repo, review/kerjakan perbaikan frontend atau CI (misal aksesibilitas form, perbaiki petunjuk dan verifikasi pipeline), uji sendiri, commit dari akun sendiri ke main atau PR yang di-merge ke main:

```powershell
git clone https://github.com/USERNAME/kampus-peduli-m.git
cd kampus-peduli-m
# Lakukan perubahan relevan yang benar-benar dikerjakan.
git add frontend ci README.md
git commit -m "Improve UI and document verified Jenkins configuration"
git push origin main
```

Setelah kontribusi teman, jalankan `git pull --rebase` di komputer Nabil sebelum commit berikut.

## 2. Nyalakan Jenkins lokal

Saat benchmark belum/sudah berjalan, hindari build Jenkins bersamaan dengan pengukuran k6. Jalankan:
```powershell
powershell -ExecutionPolicy Bypass -File scripts/start-jenkins.ps1
docker compose --env-file ci/.env -f ci/docker-compose.jenkins.yml ps
```
Build pertama bergantung internet dan dapat memerlukan beberapa menit. Jenkins hanya dipublikasikan di loopback localhost:8081. Docker socket memberi Jenkins kendali tinggi pada Docker host; khusus perangkat tepercaya dan project sendiri. Jangan menjalankan job dari repositori tak tepercaya.

1. Buka http://127.0.0.1:8081. Ambil initial admin password (jangan direkam):
   ```powershell
   docker compose --env-file ci/.env -f ci/docker-compose.jenkins.yml exec -T jenkins cat /var/jenkins_home/secrets/initialAdminPassword
   ```
2. Unlock Jenkins → Install suggested plugins (plugin Pipeline, GitHub, Git sudah disiapkan dalam image; bila perlu Manage Jenkins → Plugins → pastikan aktif). Buat admin user/password sendiri. Jangan menonaktifkan security. Set Jenkins URL lokal http://localhost:8081.
3. Uji Jenkins dapat mengakses Docker Desktop:
   ```powershell
   docker compose --env-file ci/.env -f ci/docker-compose.jenkins.yml exec -T jenkins docker version
   docker compose --env-file ci/.env -f ci/docker-compose.jenkins.yml exec -T jenkins docker compose version
   ```

## 3. PAT untuk checkout dan job

Di GitHub, Settings → Developer settings → Personal access tokens → Fine-grained tokens. Buat token dengan expiration pendek, hanya repository kelompok, repository Contents: Read-only (dan Metadata default). Untuk repo organization ikuti aturan owner. Jika checkout memakai PAT classic, gunakan cakupan minimum yang diperlukan; untuk private repo classic biasanya repo. Jangan catat PAT di file, video atau Git.

Jenkins → Manage Jenkins → Credentials → System → Global credentials → Add Credentials:
- Kind: Username with password
- Username: username GitHub sendiri
- Password: PAT
- ID: github-kampus-peduli

Jenkins → New Item → nama kampus-peduli-m → Pipeline → OK.
- Pipeline definition: **Pipeline script from SCM**.
- SCM: Git.
- Repository URL: URL HTTPS repo GitHub, tanpa token.
- Credentials: github-kampus-peduli.
- Branch Specifier: `*/main`
- Script Path: `Jenkinsfile`
- Build Triggers: **GitHub hook trigger for GITScm polling** (Jenkinsfile juga mendefinisikan trigger).
- Save, lalu **Build Now** sekali untuk bootstrap/register trigger. Pastikan 4 stage hijau, console menunjukkan unit test dan curl health berhasil.

## 4. Webhook otomatis dari GitHub (penting untuk 15%)

GitHub tidak dapat menghubungi localhost. Gunakan tunnel HTTPS sementara hanya ke relay khusus webhook yang memverifikasi signature HMAC-SHA256. **Jangan** mengekspos port admin 8081 atau Docker socket ke publik. Jika kelompok punya Jenkins publik HTTPS yang telah diamankan, gunakan URL server tersebut dan lewati tunnel.

```powershell
docker compose --env-file ci/.env -f ci/docker-compose.jenkins.yml --profile tunnel up -d tunnel
docker compose --env-file ci/.env -f ci/docker-compose.jenkins.yml logs --tail=80 tunnel
```

Cari URL HTTPS acak yang berakhiran .trycloudflare.com. URL bersifat sementara dan berubah saat tunnel direstart. Untuk mengambil secret yang dibuat start-jenkins.ps1, buka ci/.env secara lokal **tanpa screen recording**; salin nilai setelah WEBHOOK_SECRET= ke formulir GitHub (jangan kirim lewat chat atau commit).

Di repository GitHub → Settings → Webhooks → Add webhook:
- Payload URL: `https://<subdomain>.trycloudflare.com/github-webhook/`
- Content type: application/json
- Secret: nilai WEBHOOK_SECRET dari ci/.env
- SSL verification: Enable
- Events: Just the push event
- Active: dicentang, Add webhook.

Cek Recent Deliveries: ping harus berhasil (2xx). Jika gagal, cek log tunnel dan relay, secret serta URL. Apabila tunnel tidak dapat dibuat karena kebijakan jaringan, pakai endpoint HTTPS Jenkins yang disediakan dosen atau relay resmi yang disetujui. Jangan menyatakan hasil webhook berhasil hanya karena Build Now sukses.

## 5. Pembuktian otomatis

Setelah pipeline awal sukses, ubah README atau perubahan kecil yang bermakna, commit, dan push main (bukti harus perubahan nyata):
```powershell
git pull --rebase
git add README.md results
git commit -m "Document measured k6 results and evidence"
git push origin main
```

Pada layar video, tunjukkan commit push, Github Webhooks > Recent Deliveries (push, HTTP 2xx), Jenkins build baru yang dimulai oleh GitHub push, keempat stage dan health result. `docker compose ps` harus menunjukkan minimal dua backend. Pastikan uji benchmark sudah selesai sebelum Jenkins menurunkan jumlah replica menjadi dua.

## 6. Troubleshooting singkat

- Pipeline fail saat docker socket: pastikan Docker Desktop Linux containers, service Jenkins berjalan dan perintah docker version dari Jenkins berhasil.
- Git checkout error: periksa URL, branch main dan akses PAT. Simpan secret hanya di Credentials Manager Jenkins.
- Webhook 403: signature secret berbeda/kosong; cek ci/.env dan secret pada GitHub. Jika ci/.env diganti, jalankan Compose up -d --force-recreate webhook.
- Webhook 502: Jenkins belum siap. Tunggu atau periksa log.
- Webhook 2xx namun tidak build: cek GitHub job trigger, URL repo dan branch pada job; jalankan Build Now sekali dahulu, lalu push commit baru.
- Health fail: docker compose logs nginx backend; pastikan port tidak konflik.
- Hentikan tunnel setelah video (tidak menghentikan portal):
  ```powershell
  docker compose --env-file ci/.env -f ci/docker-compose.jenkins.yml stop tunnel
  ```
  Nonaktifkan webhook yang URL-nya sementara; revoke PAT setelah penilaian bila tidak lagi dibutuhkan.
