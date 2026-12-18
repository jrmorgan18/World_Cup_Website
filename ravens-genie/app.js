"use strict";

const get = id => document.getElementById(id);
const board = get("board");
const modal = get("modal");
const content = get("content");
const storageKey = "ravens-genie.record.v1";
let record = {wins: [], genie: 0};
let localOnly = false;
try {
  const saved = JSON.parse(localStorage.getItem(storageKey));
  if (Array.isArray(saved?.wins) && Number.isInteger(saved.genie)) record = saved;
} catch { localOnly = true; }

let playBank, loadingPlays, round, current, phase;
const isPlay = () => round.bank !== standard;
const modeName = () => isPlay() ? "Superfan" : "Guess the Game";

function score() {
  get("fan").textContent = record.wins.length;
  get("bird").textContent = record.genie;
}

function button(text, style, action) {
  const element = document.createElement("button");
  element.className = style;
  element.textContent = text;
  element.onclick = action;
  return element;
}

function showModal(title) {
  get("dialogTitle").textContent = title;
  content.replaceChildren();
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
}

function note(text, parent = content, style = "") {
  const p = document.createElement("p");
  p.className = style;
  p.textContent = text;
  parent.append(p);
  return p;
}

function home() {
  modal.close();
  phase = "home";
  round = null;
  document.body.classList.remove("playing");
  board.replaceChildren(get("menu").content.cloneNode(true));
  get("game").onclick = () => start(standard);
  const superfan = get("superfan");
  superfan.onclick = async () => {
    if (playBank) return start(playBank);
    const target = superfan.querySelector("small");
    if (!window.DecompressionStream) {
      target.textContent = "Open in an updated browser to play";
      return;
    }
    phase = "loading";
    target.textContent = "Opening the play archive…";
    superfan.disabled = true;
    try {
      loadingPlays ??= loadPlays();
      playBank = await loadingPlays;
    } catch {
      loadingPlays = null;
      target.textContent = "Archive unavailable · Tap to retry";
      superfan.disabled = false;
      return;
    }
    if (target.isConnected && phase === "loading") start(playBank);
  };
}

function leave() {
  if (!round || phase === "result" || !round.answers.length) return home();
  showModal("Leave this round?");
  note("This round won’t count toward the score.");
  content.append(button("Keep playing", "primary purple", () => modal.close()),
                 button("Choose a mode", "primary gold", home));
}

function start(bank) {
  round = new Round(bank);
  document.body.classList.add("playing");
  advance();
}

function bubble(kicker, title, style = "") {
  board.innerHTML = '<div class="bubble"><div class="eyebrow"></div><h2></h2></div>';
  const box = board.firstChild;
  box.firstChild.textContent = kicker;
  box.lastChild.className = style;
  box.lastChild.textContent = title;
  return box;
}

function group(style, ...buttons) {
  const row = document.createElement("div");
  row.className = style;
  row.append(...buttons);
  board.append(row);
  return row;
}

function advance() {
  current = round.next();
  if (current.guess !== undefined) renderGuess();
  else renderQuestion();
  board.focus({preventScroll:true});
}

function renderQuestion() {
  phase = "question";
  const count = round.answers.length + 1;
  const box = bubble(modeName() + " · " + count + " of " + round.bank.limit, current.question.text, "question");
  const progress = document.createElement("progress");
  progress.max = round.bank.limit;
  progress.value = count;
  progress.setAttribute("aria-label", "Question number");
  box.append(progress);
  const colors = ["purple", "", "", "", "gold"];
  group("choices", ...labels.map((text, i) => button(text, "answer " + colors[i], () => answer(i))));
  links();
}

function answer(i) {
  round.answer(current.question, i);
  advance();
}

function back() {
  if (!round.answers.length) return;
  current = round.undo();
  renderQuestion();
}

function links() {
  const row = group("links");
  if (round.answers.length) row.append(button("↶ Back", "", back), button("My answers", "", review));
  row.append(button("Change mode", "", leave));
}

function review() {
  showModal("My answers");
  const selects = round.answers.map(({question, answer}, index) => {
    const label = document.createElement("label");
    label.className = "row";
    label.textContent = (index + 1) + ". " + question.text;
    const select = document.createElement("select");
    labels.forEach((text, i) => select.add(new Option(text, i)));
    select.value = answer;
    label.append(select);
    content.append(label);
    return select;
  });
  content.append(button("Save answers", "primary purple", () => {
    modal.close();
    if (!selects.some((select,i) => +select.value !== round.answers[i].answer)) return;
    selects.forEach((select,i) => { round.answers[i].answer = +select.value; });
    round.recalculate();
    advance();
  }));
}

function describe(index) {
  const play = isPlay() ? playBank.rows[index] : null;
  const [title, date, scoreline] = games.rows[play ? play[0] : index];
  const day = new Date(date + "T12:00").toLocaleDateString("en-US", {month:"short",day:"numeric",year:"numeric"});
  const details = day + " · " + scoreline;
  return {title, details, play: play ? play[1] + " · " + play[2] : ""};
}

function showPick(box, pick) {
  note(pick.details, box, "details");
  if (pick.play) note(pick.play, box, "playText");
}

function renderGuess() {
  phase = "guess";
  const pick = describe(current.guess);
  const final = round.answers.length === round.bank.limit || round.rejected.length === 2;
  const box = bubble(final ? "My final guess" : "Is this your " + (isPlay() ? "play?" : "game?"), pick.title);
  showPick(box, pick);
  group("pair",
    button("You got it!", "primary purple", () => finish("genie", pick)),
    button("Nope", "primary gold", () => {
      round.reject(current.guess);
      if (final) return missed();
      advance();
    }));
  links();
}

function missed() {
  phase = "miss";
  const pick = isPlay() ? "play" : "game";
  const box = bubble("Out of guesses", "You stumped me!");
  note("Find your " + pick + " so I can check your answers and award the win.", box, "details");
  board.append(button("Find my " + pick, "primary gold", () => search()));
  group("links", button("Skip scoring", "", home));
}

function rowText(row, title, subtitle) {
  row.className = "row";
  row.textContent = title;
  const sub = document.createElement("small");
  sub.textContent = subtitle;
  row.append(sub);
  return row;
}

function clean(text) {
  return text.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
}

// Use the game date and snap clock so these still work after a data refresh.
const nicknames = {
  "2001-01-28": ["super bowl 35"],
  "2013-02-03": ["super bowl 47 blackout"],
  "2013-01-12": ["mile high miracle", "Q4 00:41"],
  "2015-11-30": ["kick six", "Q4 00:03"],
  "2019-11-10": ["spin move", "Q3 08:18"],
  "2012-11-25": ["4th and 29", "Q4 01:59"]
};

function archiveText() {
  const gamesText = games.rows.map(([title, date, scoreline, team, , city]) => {
    const [alias, clock] = nicknames[date] || [];
    const gameAlias = isPlay() && clock ? "" : alias;
    return clean([title, date, scoreline, team, city, gameAlias].join(" "));
  });
  if (!isPlay()) return gamesText;
  return playBank.rows.map(([game, clock, desc]) => {
    const nickname = nicknames[games.rows[game][1]];
    const alias = nickname?.[1] === clock ? nickname[0] : "";
    return gamesText[game] + " " + clean(clock + " " + desc + " " + alias);
  });
}

function search(query = "") {
  showModal(isPlay() ? "Find your play" : "Find your game");
  const input = document.createElement("input");
  input.type = "search";
  input.placeholder = isPlay() ? "e.g. Flacco Broncos 70" : "e.g. 2012 Broncos";
  input.setAttribute("aria-label", "Search the archive");
  const results = document.createElement("div");
  const status = document.createElement("div");
  status.className = "fine";
  const bar = document.createElement("div");
  bar.className = "searchBar";
  bar.append(input, status);
  content.append(bar, results);
  const indices = Array.from(round.weights.keys()).filter(i => round.weights[i] > 0)
    .sort((a,b) => round.weights[b] - round.weights[a]);
  const searchText = round.bank.searchText ??= archiveText();

  function filter() {
    modal.scrollTop = 0;
    results.replaceChildren();
    const terms = clean(input.value).replace(/\btd\b/g, "touchdown").replace(/\bfg\b/g, "field goal")
      .replace(/\bsuperbowl\b/g, "super bowl").split(" ").filter(Boolean);
    const matches = terms.length ? indices.filter(i => terms.every(word => searchText[i].includes(word))) : indices;
    const count = matches.length.toLocaleString() + (matches.length === 1 ? " match" : " matches · Best fits first");
    status.textContent = matches.length ? count : "No matches. Try a season, team nickname or last name.";
    let shown = 0;
    function more() {
      const end = Math.min(shown+25, matches.length);
      while (shown < end) {
        const i = matches[shown++];
        const pick = describe(i);
        const row = button("", "row", () => confirmPick(i, pick, input.value));
        results.append(rowText(row, pick.title, pick.play || pick.details));
      }
      if (shown < matches.length) {
        const expand = button("Show more", "row", () => { expand.remove(); more(); });
        results.append(expand);
      }
    }
    more();
  }
  input.oninput = filter;
  input.value = query;
  filter();
  input.focus();
}

function confirmPick(index, pick, query) {
  showModal("Your pick?");
  const row = rowText(document.createElement("div"), pick.title, pick.details);
  content.append(row);
  if (pick.play) note(pick.play);
  content.append(button("Check my answers", "primary gold", () => {
    modal.close();
    const misses = round.conflicts(index);
    const skips = round.answers.filter(entry => entry.answer === 2).length;
    const valid = misses.length <= 2 && skips <= round.answers.length / 2;
    finish(valid ? "fan" : "draw", pick, {misses, skips, index});
  }), button("Search again", "primary purple", () => search(query)));
}

function finish(winner, pick, check) {
  phase = "result";
  const count = round.answers.length;
  const title = {genie:"I got it!", fan:"You win!", draw:"It’s a draw"}[winner];
  if (winner === "genie") record.genie++;
  if (winner === "fan") record.wins.unshift({...pick, count});
  try { localStorage.setItem(storageKey, JSON.stringify(record)); }
  catch { localOnly = true; }
  score();
  const box = bubble(modeName() + " · " + count + " questions", title);
  note(pick.title, box, "details");
  showPick(box, pick);
  if (winner === "draw") note("More than two conflicting answers or over half unknown.", box, "fine");
  board.append(button("Play again", "primary gold", () => start(round.bank)));
  const row = group("links", button("Change mode", "", home));
  if (check) row.append(button("Answer check", "", () => {
    showModal("Answer check");
    note(check.misses.length + " conflicting answers · " + check.skips + " unknown");
    for (const {question, answer} of check.misses) {
      const text = "You said “" + labels[answer] + "”. Record says " + (question.matches(check.index) ? "yes." : "no.");
      content.append(rowText(document.createElement("div"), question.text, text));
    }
  }));
}

function historyView() {
  showModal("My wins");
  note("You " + record.wins.length + " · Genie " + record.genie);
  if (!record.wins.length) note("Stump me and verify your pick to collect your first win.");
  for (const win of record.wins) {
    const line = rowText(document.createElement("div"), win.title, win.details + " · " + win.count + " questions");
    if (win.play) note(win.play, line, "fine");
    content.append(line);
  }
  if (localOnly) note("Browser storage unavailable. Scores last until you reload.", content, "fine");
}

get("rules").onclick = () => {
  showModal("How to play");
  content.append(get("instructions").content.cloneNode(true));
};
get("history").onclick = get("score").onclick = historyView;
get("home").onclick = leave;
get("close").onclick = () => modal.close();
document.addEventListener("keydown", event => {
  if (modal.open || event.repeat || event.ctrlKey || event.metaKey || event.altKey) return;
  if (phase === "question" && /^[1-5]$/.test(event.key)) answer(Number(event.key)-1);
  if (["question","guess"].includes(phase) && event.key === "Backspace") {
    event.preventDefault();
    back();
  }
});
score();
home();
