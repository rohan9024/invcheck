import fs from 'node:fs';
import path from 'node:path';
import { performance } from 'node:perf_hooks';
import { verifyInvoice } from '../typescript/dist/index.js';
const dir = path.resolve('fixtures/cases');
const files = fs.readdirSync(dir).filter(f => f.endsWith('.json')).sort();
const times = [];
for (const file of files) { const payload = JSON.parse(fs.readFileSync(path.join(dir, file))); const start = performance.now(); verifyInvoice(payload); times.push(performance.now() - start); }
times.sort((a,b) => a-b); const median = times[Math.floor(times.length/2)]; const p95 = times[Math.floor(times.length*.95)];
const out = `# TypeScript Benchmark Results\n\n- Node: ${process.version}\n- Fixtures: ${files.length}\n- Median latency (ms): ${median.toFixed(6)}\n- p95 latency (ms): ${p95.toFixed(6)}\n- Throughput (docs/sec): ${(1000 / (times.reduce((a,b)=>a+b,0)/times.length)).toFixed(2)}\n`;
fs.writeFileSync('benchmarks/RESULTS-ts.md', out); console.log(out);
