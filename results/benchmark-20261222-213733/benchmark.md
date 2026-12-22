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
