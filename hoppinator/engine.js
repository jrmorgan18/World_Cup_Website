/* The mind-reading part. No AI: a running tally of how well every player fits the answers so far,
   and a search for whichever question should split the remaining contenders best.
   Works in the browser (window.Genie) and in Node (module.exports) so it can be tested. */
(function (root) {
  "use strict";
  const UNKNOWN = 255;
  // How much each answer leans towards "yes".
  const LEAN = { yes: 1, probably: 0.74, unsure: null, probablynot: 0.26, no: 0 };
  const RULES = { full: 20, minQuestions: 5, sure: 0.93, fairlySureAfter: 30, fairlySure: 0.6, maxQuestions: 40, maxGuesses: 4, again: 5 };

  async function unpack(b64) {
    const bin = atob(b64), bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
    return new Uint8Array(await new Response(stream).arrayBuffer());
  }

  async function load(packed) {
    const [m, matrix] = await Promise.all([unpack(packed.meta), unpack(packed.matrix)]);
    const meta = JSON.parse(new TextDecoder().decode(m));
    const N = meta.n, Q = meta.questions;
    const prior = new Float64Array(N);
    let sum = 0;
    for (let i = 0; i < N; i++) sum += prior[i] = Math.exp(0.6 * meta.players[i][9]); // better-known players are likelier picks
    for (let i = 0; i < N; i++) prior[i] /= sum;
    // Per question: chance of a "yes" for each cell value, allowing for slips (q.e).
    Q.forEach((q, qi) => {
      const off = qi * N;
      let yes = 0, known = 0;
      for (let i = 0; i < N; i++) { const v = matrix[off + i]; if (v !== UNKNOWN) { yes += prior[i] * v / 100; known += prior[i]; } }
      q.p = new Float64Array(256);
      for (let v = 0; v <= 100; v++) q.p[v] = q.e + (1 - 2 * q.e) * v / 100;
      q.p[UNKNOWN] = q.e + (1 - 2 * q.e) * (known ? yes / known : 0.5);
      q.H = q.p.map(entropy);
    });
    return { meta, matrix, prior, N, Q };
  }

  function entropy(p) { return p <= 0 || p >= 1 ? 0 : -(p * Math.log2(p) + (1 - p) * Math.log2(1 - p)); }

  class Game {
    constructor(files, rng) {
      this.f = files; this.rng = rng || Math.random;
      this.log = [];          // {q, a} in order
      this.wrong = [];        // {player, at} rejected guesses
      this.w = new Float64Array(files.N);
      this.recount();
    }
    recount() {
      this.w.set(this.f.prior);
      for (const { q, a } of this.log) this.apply(q, a);
      for (const g of this.wrong) this.w[g.player] = 0;
      this.normalise();
    }
    apply(qi, a) {
      const lean = LEAN[a];
      if (lean === null) return;
      const { N, matrix, Q } = this.f, off = qi * N, w = this.w, lut = Q[qi].p.map(p => lean * p + (1 - lean) * (1 - p));
      for (let i = 0; i < N; i++) w[i] *= lut[matrix[off + i]];
    }
    normalise() {
      const w = this.w; let s = 0;
      for (let i = 0; i < w.length; i++) s += w[i];
      if (!(s > 0)) return;
      for (let i = 0; i < w.length; i++) w[i] /= s;
    }
    answer(qi, a) { this.log.push({ q: qi, a }); this.apply(qi, a); this.normalise(); }
    back() {
      const last = this.log.pop();
      this.wrong = this.wrong.filter(g => g.at <= this.log.length);
      this.recount();
      return last;
    }
    /** Correct an earlier answer without losing the ones after it. */
    change(index, a) { this.log[index].a = a; this.recount(); }
    reject(player) { this.wrong.push({ player, at: this.log.length }); this.w[player] = 0; this.normalise(); }
    top() { let b = 0; const w = this.w; for (let i = 1; i < w.length; i++) if (w[i] > w[b]) b = i; return { player: b, p: w[b] }; }
    /** Roughly how many players are still in contention. */
    contenders() { let h = 0; for (const p of this.w) if (p > 0) h -= p * Math.log(p); return Math.max(1, Math.round(Math.exp(h))); }

    next() {
      const { N, matrix, Q } = this.f, w = this.w;
      const asked = new Set(this.log.map(x => x.q)), idk = {}, group = f => (f === "first" || f === "last" || f === "born" ? "when" : f);
      const recent = this.log.slice(-2).map(x => group(Q[x.q].f));
      for (const { q, a } of this.log) {
        const f = Q[q].f;
        if (!f) continue;
        if (a === "unsure") idk[f] = (idk[f] || 0) + 1;
      }
      // Only look at players who still matter.
      const order = [], floor = this.top().p * 1e-4;
      for (let i = 0; i < N; i++) if (w[i] > floor) order.push(i);
      const ranked = [];
      for (let qi = 0; qi < Q.length; qi++) {
        if (asked.has(qi)) continue;
        const q = Q[qi], off = qi * N, p = q.p, H = q.H;
        let s = 0, py = 0, h = 0;
        for (let k = 0; k < order.length; k++) { const i = order[k], v = matrix[off + i], x = w[i]; s += x; py += x * p[v]; h += x * H[v]; }
        // Pure information gain. Weighting by how well-known a question is (q.w) cost accuracy in testing;
        // "don't know" answers are already handled by the penalty below.
        let gain = entropy(py / s) - h / s;
        if (q.f) {
          if (idk[q.f] && q.f !== "club" && q.f !== "nat") gain *= Math.pow(0.55, idk[q.f]);
          // Keep the conversation moving: rarely the same topic twice running. Era questions aren't rationed
          // beyond that, because they narrow things down better than almost anything else.
          if (recent[recent.length - 1] === group(q.f)) gain *= 0.75;
        }
        ranked.push([gain, qi]);
      }
      if (!ranked.length) return null;
      ranked.sort((a, b) => b[0] - a[0]);
      // Vary the opening so no two games start the same way; be strict later on.
      const slack = this.log.length === 0 ? 0.8 : this.log.length < 4 ? 0.93 : 0.985;
      const pool = ranked.filter(r => r[0] >= ranked[0][0] * slack);
      return pool[Math.floor(this.rng() * pool.length)][1];
    }
    /** Ready to name someone? */
    ready() {
      const n = this.log.length, { p } = this.top();
      if (n < RULES.minQuestions) return false;
      if (n >= this.f.Q.length) return true;
      // After question 20 he always gets one last shot. Survive it and you've scored.
      if (n === RULES.full && !this.wrong.some(g => g.at === n)) return true;
      const since = this.wrong.length ? n - this.wrong[this.wrong.length - 1].at : Infinity;
      if (this.wrong.length) return p >= RULES.sure || (since >= RULES.again && p >= 0.4) || since >= RULES.again * 2;
      return p >= RULES.sure || (n >= RULES.fairlySureAfter && p >= RULES.fairlySure) || n >= RULES.maxQuestions;
    }
    /** Answers that clash with the files for this player. */
    clashes(player, log = this.log) {
      const { N, matrix } = this.f;
      return log.filter(({ q, a }) => {
        const v = matrix[q * N + player], lean = LEAN[a];
        if (lean === null || v === UNKNOWN) return false;
        return lean > 0.5 ? v <= 25 : v >= 75;
      });
    }
  }
  const api = { load, Game, RULES, LEAN, UNKNOWN };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.Genie = api;
})(typeof window !== "undefined" ? window : globalThis);
