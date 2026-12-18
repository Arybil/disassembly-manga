// Piccoma tile-order oracle.
// stdin : {"jobs":[{"seed":"<seed>","n":1395}, ...]}
// stdout: {"<seed>|<n>":[perm...], ...}
// shuffle == Piccoma viewer shuffleSeed.shuffle(range(n), seed):
//   Fisher-Yates, floor(rnd()*pool.length), splice out.
const seedrandom = require('./vendor/seedrandom.js');
let data = '';
process.stdin.on('data', d => (data += d));
process.stdin.on('end', () => {
  const jobs = JSON.parse(data).jobs;
  const out = {};
  for (const { seed, n } of jobs) {
    const rnd = seedrandom(seed);
    const pool = [...Array(n).keys()];
    const res = [];
    for (let i = 0; i < n; i++) {
      const h = Math.floor(rnd() * pool.length);
      res.push(pool.splice(h, 1)[0]);
    }
    out[seed + '|' + n] = res;
  }
  process.stdout.write(JSON.stringify(out));
});
