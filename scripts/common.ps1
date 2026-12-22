# Run from the project root. No administrator privileges required by scripts.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw "Docker CLI tidak ditemukan. Buka Docker Desktop." }
docker info --format '{{.ServerVersion}}' | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Docker Engine belum siap. Buka Docker Desktop dan tunggu hingga Running." }
$script:Base = "http://127.0.0.1:8080"
# Query Compose's actual published port after deployment.
function Get-Base {
    $published = docker compose port nginx 80
    if ($LASTEXITCODE -ne 0) { throw "Port gateway tidak dapat diketahui." }
    $port = ($published | Select-Object -First 1) -replace '^.*:', ''
    return "http://127.0.0.1:$port"
}
function Invoke-Api([string]$Method,[string]$Path,$Body=$null) {
    if ($null -eq $Body) {
        return Invoke-RestMethod -Method $Method -Uri "$script:Base$Path" -TimeoutSec 15
    }
    return Invoke-RestMethod -Method $Method -Uri "$script:Base$Path" -ContentType "application/json" -Body ($Body | ConvertTo-Json -Compress) -TimeoutSec 15
}
function Wait-Cluster([int]$Expected) {
    $script:Base = Get-Base
    for ($attempt = 1; $attempt -le 45; $attempt++) {
        try {
            $ids = @()
            for ($i=0; $i -lt [Math]::Max(12,4*$Expected); $i++) {
                $r = Invoke-WebRequest -UseBasicParsing -Uri "$script:Base/health" -TimeoutSec 5
                $id = [string]($r.Headers["X-Handled-By"] | Select-Object -First 1)
                if ($id) { $ids += $id }
            }
            $unique=@($ids | Sort-Object -Unique)
            if ($unique.Count -eq $Expected) {
                Write-Host "Routing: $($unique -join ', ')" -ForegroundColor Green
                return $unique
            }
        } catch { }
        Start-Sleep -Seconds 2
    }
    throw "Gateway tidak menampilkan tepat $Expected replica. Periksa docker compose ps dan logs nginx backend."
}
function Assert([bool]$Condition,[string]$Message) {
    if (-not $Condition) { throw "FAIL: $Message" }
    Write-Host "PASS: $Message" -ForegroundColor Green
}
function Dc {
    & docker compose @args
    if ($LASTEXITCODE -ne 0) { throw "docker compose $args gagal (exit $LASTEXITCODE)" }
}
