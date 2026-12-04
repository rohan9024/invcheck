import json, platform, statistics, time
from pathlib import Path
import invcheck

cases = [json.loads(p.read_text()) for p in sorted((Path(__file__).parents[1] / 'fixtures' / 'cases').glob('*.json'))]
times = []
for payload in cases:
    start = time.perf_counter_ns(); invcheck.verify(payload); times.append((time.perf_counter_ns() - start) / 1_000_000)
times.sort()
def percentile(p): return times[min(len(times)-1, int(len(times)*p))]
out = f"# Benchmark Results\n\n- Runtime: Python {platform.python_version()}\n- Platform: {platform.platform()}\n- Fixtures: {len(cases)}\n- Median latency (ms): {statistics.median(times):.6f}\n- p95 latency (ms): {percentile(.95):.6f}\n- Throughput (docs/sec): {1000 / statistics.mean(times):.2f}\n"
(Path(__file__).parent / 'RESULTS.md').write_text(out, encoding='utf-8')
print(out)
