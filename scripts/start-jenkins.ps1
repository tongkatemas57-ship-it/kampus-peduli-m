. "$PSScriptRoot/common.ps1"
if (!(Test-Path ci/.env)) {
    $bytes=New-Object byte[] 32
    $rng=[System.Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($bytes)
    $rng.Dispose()
    $secret=([BitConverter]::ToString($bytes)).Replace("-","").ToLower()
    "WEBHOOK_SECRET=$secret" | Set-Content ci/.env -Encoding ASCII
}
docker compose --env-file ci/.env -f ci/docker-compose.jenkins.yml up -d --build
if($LASTEXITCODE -ne 0){throw "Gagal menyalakan Jenkins. Lihat output di atas."}
Write-Host "Tunggu Jenkins selesai start: http://127.0.0.1:8081"
Write-Host "Ambil initial password: docker compose --env-file ci/.env -f ci/docker-compose.jenkins.yml exec -T jenkins cat /var/jenkins_home/secrets/initialAdminPassword"
Write-Host "Secret webhook tersimpan di ci/.env. Jangan bagikan secret/password/PAT atau rekam dalam video."
