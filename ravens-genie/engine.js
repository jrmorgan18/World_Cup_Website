"use strict";

// Hoppinator's weighted answers and information gain, with one bit per fact.
// Plays inherit the venue, opponent, score, etc. from their game.
const labels = ["Yes", "Probably", "Don’t know", "Probably not", "No"];
const likelihood = [.98, .74, .5, .26, .02];

function questionsFor(bank, gameIds) {
  return bank.map(([topic, text, packed, importance]) => {
    const bits = atob(packed);
    const test = i => (bits.charCodeAt(i >> 3) >> (i & 7)) & 1;
    const matches = gameIds ? i => test(gameIds[i]) : test;
    // Player questions usually match only a handful of snaps.
    let indices;
    if (!gameIds && bits.length > 512) {
      const list = [];
      for (let i = 0; i < bits.length && list.length < 2500; i++) {
        if (!bits.charCodeAt(i)) continue;
        for (let bit = 0; bit < 8; bit++) {
          if (test(i * 8 + bit)) list.push(i * 8 + bit);
        }
      }
      if (list.length < 2500) indices = list;
    }
    return {topic, text, matches, importance, indices};
  });
}

const standard = {
  rows: games.rows, questions: questionsFor(games.questions),
  prior: Float64Array.from(games.rows, row => row[4]), limit: 12
};

async function loadPlays() {
  // A script works over both HTTPS and file://, including on a second try after a failed download.
  await new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "plays.js";
    script.onload = () => {
      script.remove();
      resolve();
    };
    script.onerror = () => {
      script.remove();
      reject(new Error("Play archive unavailable"));
    };
    document.head.append(script);
  });
  const binary = atob(window.packedPlays);
  delete window.packedPlays;
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
  const {rows, questions} = await new Response(stream).json();
  const gameIds = Uint16Array.from(rows, row => row[0]);
  return {
    rows, limit: 20,
    questions: [...questionsFor(games.questions, gameIds), ...questionsFor(questions)],
    prior: Float64Array.from(rows, row => row[3] * Math.sqrt(standard.prior[row[0]]))
  };
}

class Round {
  constructor(bank) {
    this.bank = bank;
    this.answers = [];
    this.rejected = [];
    this.weights = bank.prior.slice();
  }

  apply({question, answer}) {
    const probability = likelihood[answer];
    if (probability === .5) return;
    const {weights} = this;
    for (let i = 0; i < weights.length; i++) {
      weights[i] *= question.matches(i) ? probability : 1 - probability;
    }
  }

  answer(question, answer) {
    const entry = {question, answer};
    this.answers.push(entry);
    this.apply(entry);
  }

  reject(index) {
    this.weights[index] = 0;
    this.rejected.push({index, at: this.answers.length});
  }

  undo() {
    const entry = this.answers.pop();
    this.rejected = this.rejected.filter(g => g.at <= this.answers.length);
    this.recalculate();
    return entry;
  }

  recalculate() {
    this.weights.set(this.bank.prior);
    for (const entry of this.answers) this.apply(entry);
    for (const guess of this.rejected) this.weights[guess.index] = 0;
  }

  conflicts(index) {
    return this.answers.filter(({question, answer}) =>
      answer !== 2 && Boolean(question.matches(index)) !== (answer < 2));
  }

  next() {
    const {answers, weights, bank} = this;
    let top = 0, total = 0;
    for (let i = 0; i < weights.length; i++) {
      total += weights[i];
      if (weights[i] > weights[top]) top = i;
    }
    const lastGuess = this.rejected.at(-1);
    const ready = answers.length >= 4 && answers.length !== lastGuess?.at && weights[top] > .92 * total;
    if (ready || answers.length >= bank.limit) return {guess: top};

    // Ignore remote possibilities only while ranking questions. They can recover
    // on the next answer. Materialize the small active set as the round progresses.
    const active = [];
    const floor = weights[top] * .0001;
    let mass = 0;
    for (let i = 0; i < weights.length; i++) {
      if (weights[i] >= floor) {
        active.push(i);
        mass += weights[i];
      }
    }
    const used = new Set(answers.map(entry => entry.question));
    const ranked = [];
    for (const question of bank.questions) {
      if (used.has(question)) continue;
      let yes = 0;
      if (question.indices?.length < active.length) {
        for (const index of question.indices) {
          if (weights[index] >= floor) yes += weights[index];
        }
      } else {
        for (const index of active) {
          if (question.matches(index)) yes += weights[index];
        }
      }
      const p = yes / mass;
      if (p <= 0 || p >= 1) continue;
      let gain = -(p * Math.log2(p) + (1-p) * Math.log2(1-p)) * question.importance;
      if (answers.at(-1)?.question.topic === question.topic) gain *= .66;
      if (answers.some(e => e.answer === 2 && e.question.topic === question.topic)) gain *= .45;
      ranked.push({question, gain});
    }
    ranked.sort((a,b) => b.gain - a.gain);
    if (!ranked.length) return {guess: top};
    const threshold = answers.length < 3 ? .88 : .99;
    const pool = ranked.filter(item => item.gain >= ranked[0].gain * threshold);
    return pool[Math.floor(Math.random() * pool.length)];
  }
}
