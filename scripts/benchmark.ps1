param([ValidateRange(1,10)][int]$Runs=3,[ValidateRange(2,8)][int]$Replicas=3,[ValidateRange(1,1000)][int]$PeakVUs=50)
. "$PSScriptRoot/common.ps1"
$runName = "benchmark-" + (Get-Date -Format "yyyyMMdd-HHmmss")
$dir = "results/$runName"
New-Item -ItemType Directory -Force $dir | Out-Null
$all = @()
Start-Transcript -Path "$dir/experiment.txt"
try {
    docker version
    docker compose version
    docker compose run --rm k6 version
    if($LASTEXITCODE -ne 0){throw "Tidak dapat menjalankan image grafana/k6"}
    docker info --format '{{.OperatingSystem}} | CPUs={{.NCPU}} | Memory={{.MemTotal}}'
    foreach($n in @(1,$Replicas)){
        Dc up -d --scale "backend=$n" backend nginx
        $script:Base=Get-Base
        $ids=@(Wait-Cluster $n)
        Dc ps
        docker stats --no-stream
        $snapshot=Invoke-Api GET /summary
        $snapshot | ConvertTo-Json -Depth 8 | Set-Content "$dir/data-$n.json"
        for($i=1;$i -le $Runs;$i++){
            $label="replicas-$n-run-$i"
            Write-Host "=== $label | VU maksimum $PeakVUs ===" -ForegroundColor Cyan
            1..5 | ForEach-Object { Invoke-Api GET /summary | Out-Null }
            docker compose run --rm -e "PEAK_VUS=$PeakVUs" -e "REPLICAS=$n" -e "REPORT_PATH=/results/$runName/$label.json" k6 run /scripts/stress_test.js
            $exit=$LASTEXITCODE
            if(!(Test-Path "$dir/$label.json")){throw "File k6 tidak tercipta. Exit code $exit."}
            $j=Get-Content "$dir/$label.json" -Raw | ConvertFrom-Json
            if($null -eq $j.rps -or $null -eq $j.p95_ms -or $null -eq $j.error_rate -or $null -eq $j.check_rate){throw "Metrik tidak lengkap."}
            $all += [PSCustomObject]@{Replicas=$n;Run=$i;RPS=[double]$j.rps;P95=[double]$j.p95_ms;ErrorPct=100*[double]$j.error_rate;ChecksPct=100*[double]$j.check_rate;Exit=$exit}
            if($exit -ne 0){Write-Warning "Threshold atau test tidak lolos (exit $exit); data tetap dilaporkan."}
            Start-Sleep -Seconds 6
        }
    }
    $all | Export-Csv "$dir/raw-results.csv" -NoTypeInformation
    function Median($values) {
        $s=@($values | Sort-Object);$count=$s.Count
        if($count%2 -eq 1){return [double]$s[[int][Math]::Floor($count/2)]}
        return ([double]$s[$count/2-1]+[double]$s[$count/2])/2
    }
    function F([double]$x){return $x.ToString("0.00",[Globalization.CultureInfo]::InvariantCulture)}
    $med=@()
    foreach($n in @(1,$Replicas)){
        $g=@($all | Where-Object {$_.Replicas -eq $n})
        $med += [pscustomobject]@{Replicas=$n;RPS=(Median $g.RPS);P95=(Median $g.P95);Error=(Median $g.ErrorPct);Checks=(Median $g.ChecksPct);Passed=@($g | Where-Object {$_.Exit -eq 0}).Count}
    }
    $med | Format-Table
    $a=$med[0];$b=$med[1]
    $lines=@(
        "Hasil aktual Grafana k6: $runName. VU maksimum $PeakVUs, $Runs pengulangan per skenario, ramp 10/20/30/10 detik.",
        "",
        "| Replika | Run | RPS | p95 (ms) | Error (%) | Checks (%) | Exit k6 |",
        "|---:|---:|---:|---:|---:|---:|---:|"
    )
    foreach($i in $all){$lines += "| $($i.Replicas) | $($i.Run) | $(F $i.RPS) | $(F $i.P95) | $(F $i.ErrorPct) | $(F $i.ChecksPct) | $($i.Exit) |"}
    $lines += @("","**Median per metrik**","","| Replika | RPS | p95 (ms) | Error (%) | Checks (%) | Run lulus |","|---:|---:|---:|---:|---:|---:|")
    foreach($i in $med){$lines += "| $($i.Replicas) | $(F $i.RPS) | $(F $i.P95) | $(F $i.Error) | $(F $i.Checks) | $($i.Passed)/$Runs |"}
    $lines += @("")
    if($a.RPS -gt 0){
        $speed=$b.RPS/$a.RPS
        $lines += "- Perubahan throughput: $(F (100*($b.RPS-$a.RPS)/$a.RPS))%. Speedup: $(F $speed)x; scaling efficiency: $(F (100*$speed/$Replicas))%."
    }
    if($a.P95 -gt 0){$lines += "- Penurunan p95 (nilai negatif berarti latency meningkat): $(F (100*($a.P95-$b.P95)/$a.P95))%."}
    $lines += "- Perubahan error (N minus baseline): $(F ($b.Error-$a.Error)) poin persentase."
    $lines += "- Target setiap run: p95 < 300 ms, error < 1%, checks 100%. Exit nonzero dilaporkan, tidak dibuang."
    $lines += "- Interpretasi: host tunggal berbagi CPU, RAM dan storage SQLite. Scaling tidak selalu memberi peningkatan linear; hasil di atas hanya berlaku untuk workload dan lingkungan ini."
    $lines += "- Bukti: [hasil mentah dan konfigurasi eksperimen]($dir/)."
    $block=$lines -join [Environment]::NewLine
    $block | Set-Content "$dir/benchmark.md" -Encoding UTF8
    $readme=Get-Content README.md -Raw
    $pattern='(?s)(<!-- BENCHMARK_START -->).*?(<!-- BENCHMARK_END -->)'
    $replacement="<!-- BENCHMARK_START -->"+[Environment]::NewLine+$block+[Environment]::NewLine+"<!-- BENCHMARK_END -->"
    $readme=[regex]::Replace($readme,$pattern,[System.Text.RegularExpressions.MatchEvaluator]{param($m) $replacement})
    Set-Content README.md $readme -Encoding UTF8
    Write-Host "README dan $dir/benchmark.md diperbarui dengan data aktual." -ForegroundColor Green
} finally { Stop-Transcript }
