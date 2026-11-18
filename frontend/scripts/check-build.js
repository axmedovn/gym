/**
 * Returns exit code 0 when `.next` contains a build that is newer than every
 * source/config file, otherwise exit code 1 so the launcher runs `next build`.
 */
const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const buildId = path.join(root, '.next', 'BUILD_ID');

if (!fs.existsSync(buildId)) {
  console.log('[CHECK] .next/BUILD_ID topilmadi — build kerak.');
  process.exit(1);
}

const buildTime = fs.statSync(buildId).mtimeMs;
const sourceDirs = ['src', 'public'];
const configFiles = [
  'package.json',
  'package-lock.json',
  'next.config.js',
  'next.config.mjs',
  'middleware.js',
  'middleware.ts',
  'instrumentation.ts',
  'postcss.config.js',
  'postcss.config.mjs',
  'tailwind.config.js',
  'tailwind.config.ts',
  'tsconfig.json',
  '.env.local',
  '.env.development',
  '.env.production',
];

let newestTime = 0;
let newestFile = '';

function scan(dir) {
  if (!fs.existsSync(dir)) return;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === 'node_modules' || entry.name === '.next') continue;
      scan(full);
    } else if (entry.isFile()) {
      const mtime = fs.statSync(full).mtimeMs;
      if (mtime > newestTime) {
        newestTime = mtime;
        newestFile = full;
      }
    }
  }
}

for (const dir of sourceDirs) {
  scan(path.join(root, dir));
}

for (const file of configFiles) {
  const full = path.join(root, file);
  if (!fs.existsSync(full) || !fs.statSync(full).isFile()) continue;
  const mtime = fs.statSync(full).mtimeMs;
  if (mtime > newestTime) {
    newestTime = mtime;
    newestFile = full;
  }
}

if (newestTime > buildTime) {
  console.log(`[CHECK] ${path.relative(root, newestFile)} yangiroq — build kerak.`);
  process.exit(1);
}

console.log('[CHECK] Build yangi, qayta qurish shart emas.');
process.exit(0);
