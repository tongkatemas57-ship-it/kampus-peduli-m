param([int]$Replicas=3)
. "$PSScriptRoot/common.ps1"
Dc config --quiet
Dc up -d --build --scale "backend=$Replicas" backend nginx
Dc exec -T nginx nginx -t
$ids = @(Wait-Cluster $Replicas)
Dc ps
Write-Host "Portal siap: $script:Base" -ForegroundColor Green
Write-Host "Buka browser dan jalankan scripts/smoke.ps1 untuk bukti keandalan."
