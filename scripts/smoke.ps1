param([int]$Replicas=3)
. "$PSScriptRoot/common.ps1"
$dir = "results/smoke-" + (Get-Date -Format "yyyyMMdd-HHmmss")
New-Item -ItemType Directory -Force $dir | Out-Null
Start-Transcript -Path "$dir/evidence.txt"
try {
    Dc up -d --scale "backend=$Replicas" backend nginx
    $script:Base = Get-Base
    Dc ps
    $ids = @(Wait-Cluster $Replicas)
    Assert ($ids.Count -eq $Replicas) "Tepat $Replicas ID backend melalui Nginx"
    1..12 | ForEach-Object { curl.exe -si "$script:Base/health" | Select-String -Pattern "HTTP/|X-Handled-By|served_by_container_id" }
    $day=Get-Date -Format "yyyy-MM-dd"
    $marker="Uji ketahanan $(Get-Date -Format HHmmss)"
    $before=Invoke-Api GET /summary
    $d=Invoke-Api POST /donations @{donor=$marker; amount=100000; fund_id=1; date=$day; note="Data demo UAS"}
    $donation=$d.item.id
    $e=Invoke-Api POST /expenses @{purpose="Paket sembako demo"; amount=25000; fund_id=1; date=$day; note=$marker}
    $expense=$e.item.id
    Assert ((Invoke-Api GET "/donations/$donation").item.amount -eq 100000) "POST dan GET donasi"
    Assert ((Invoke-Api GET "/expenses/$expense").item.amount -eq 25000) "POST dan GET pengeluaran"
    $u=Invoke-Api PUT "/expenses/$expense" @{purpose="Paket sembako demo"; amount=30000; fund_id=1; date=$day; note=$marker}
    Assert ($u.item.amount -eq 30000) "PUT pengeluaran"
    $after=Invoke-Api GET /summary
    Assert ($after.balance -eq ($before.balance+70000)) "Saldo donasi-pengeluaran akurat"
    $blocked=$false
    try { Invoke-Api POST /expenses @{purpose="Uji melebihi saldo"; amount=1000000000000; fund_id=1; date=$day} | Out-Null }
    catch { if ([int]$_.Exception.Response.StatusCode -eq 400) { $blocked=$true } else {throw} }
    Assert $blocked "Overspending ditolak HTTP 400"
    $gone=Invoke-Api DELETE "/expenses/$expense"
    Assert ($gone.deleted_id -eq $expense) "DELETE pengeluaran"
    Write-Host "Transaksi sebelum penghapusan backend:"
    (Invoke-Api GET "/donations/$donation").item | ConvertTo-Json
    $old=@(docker compose ps -q backend)
    if($old.Count -lt 2){throw "Minimal dua replika diperlukan."}
    Write-Host "Menghapus semua container backend secara paksa: $old"
    docker rm -f $old
    if($LASTEXITCODE -ne 0){throw "docker rm -f gagal"}
    Dc up -d --scale "backend=$Replicas" backend nginx
    $new=@(Wait-Cluster $Replicas)
    $retained=Invoke-Api GET "/donations/$donation"
    Write-Host "Transaksi setelah backend dibuat ulang:"
    $retained.item | ConvertTo-Json
    Assert ($retained.item.donor -eq $marker -and $retained.item.amount -eq 100000) "Data immunity: transaksi utuh setelah seluruh backend dihapus"
    Assert ((Invoke-Api GET /summary).balance -eq ($before.balance+100000)) "Saldo tetap konsisten setelah backend dibuat ulang"
    # Bersihkan hanya transaksi yang dibuat oleh tes ini.
    $del=Invoke-Api DELETE "/donations/$donation"
    Assert ($del.deleted_id -eq $donation) "DELETE donasi dan cleanup data uji"
    Dc ps
    $volume=@(docker volume ls --filter name=social-charity-data)
    $volume | Write-Host
    Write-Host "Bukti tersimpan di $dir/evidence.txt"
} finally { Stop-Transcript }
