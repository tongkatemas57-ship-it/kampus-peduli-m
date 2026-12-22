. "$PSScriptRoot/common.ps1"
$script:Base=Get-Base
$summary=Invoke-Api GET /summary
if($summary.donated -ne 0 -or $summary.spent -ne 0) { throw "Data sudah ada. Seed dihentikan agar tidak menggandakan transaksi." }
$day=Get-Date -Format yyyy-MM-dd
@(
    @{donor="Donatur Demo A"; amount=1500000; fund_id=1; date=$day; note="Data fiktif untuk demonstrasi"},
    @{donor="Donatur Demo B"; amount=600000; fund_id=2; date=$day; note="Data fiktif untuk demonstrasi"},
    @{donor="Donatur Demo C"; amount=800000; fund_id=3; date=$day; note="Data fiktif untuk demonstrasi"},
    @{donor="Donatur Demo D"; amount=250000; fund_id=1; date=$day; note="Data fiktif untuk demonstrasi"}
) | ForEach-Object { Invoke-Api POST /donations $_ | Out-Null }
@(
    @{purpose="Paket sembako (demo)"; amount=650000; fund_id=1; date=$day; note="Data fiktif untuk demonstrasi"},
    @{purpose="Alat tulis (demo)"; amount=200000; fund_id=2; date=$day; note="Data fiktif untuk demonstrasi"}
) | ForEach-Object { Invoke-Api POST /expenses $_ | Out-Null }
Invoke-Api GET /summary | ConvertTo-Json -Depth 5
