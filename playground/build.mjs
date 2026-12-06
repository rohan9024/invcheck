import { copyFile, mkdir } from 'node:fs/promises';
await mkdir('dist', { recursive: true });
await Promise.all([copyFile('index.html', 'dist/index.html'), copyFile('app.js', 'dist/app.js')]);
console.log('invcheck playground static build complete');
