(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const card = $("card"), genie = $("genie"), DESK = window.HOPP_DESK;
  const ANSWERS = [["yes", "Yes"], ["no", "No"], ["probably", "Probably"], ["unsure", "Don’t know"], ["probablynot", "Probably not"]];
  const SAID = { yes: "yes", no: "no", probably: "probably", probablynot: "probably not" };
  const NAMESAKE = 678194;                                  // Matthew Hoppe
  const FULL = Genie.RULES.full;                            // questions you have to survive for a golazo
  const SLIPS = 2, BLANKS = 10;                             // wrong answers and don’t-knows VAR will overlook
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const count = n => n.toLocaleString("en-GB");
  const plural = (n, one, many) => `${count(n)} ${n === 1 ? one : many || one + "s"}`;
  const yy = y => `20${String(y).padStart(2, "0")}`;
  const season = y => `${yy(y)}–${String(y + 1).padStart(2, "0")}`;
  const span = (a, b) => (a === b ? season(a) : `${season(a)} to ${season(b)}`);

  let files = null, game = null, question = null, view = "home", ballAt = 0, edited = false;
  let scored = false;                                       // has this game got past question 20?
  let sheet = [];                                           // the first 20 answers as they stood at that moment, for VAR
  let resume = null;                                        // the screen to come back to if he wanders off to the home page
  let shownAt = 0;

  /* ---------- small helpers ---------- */
  function el(tag, props, ...kids) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (v === undefined || v === null || v === false) continue;
      if (k === "on") node.addEventListener("click", v);
      else if (k === "class") node.className = v;
      else node.setAttribute(k, v === true ? "" : v);
    }
    node.append(...kids.flat(Infinity).filter(k => k !== null && k !== undefined && k !== false));
    return node;
  }
  const NS = "http://www.w3.org/2000/svg";
  function svg(tag, attrs, ...kids) {
    const n = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    n.append(...kids);
    return n;
  }
  /** Count games and clicks with the site's own Google Analytics. Only on the live site, so testing and offline play stay out of it. */
  const counting = location.hostname === "dualeights.com" && !navigator.globalPrivacyControl;
  if (counting) {
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    window.gtag("js", new Date());
    window.gtag("config", DESK.analytics);
    document.head.append(el("script", { async: true, src: "https://www.googletagmanager.com/gtag/js?id=" + DESK.analytics }));
  }
  const track = (what, detail) => { if (counting) window.gtag("event", "hoppinator_" + what, detail || {}); };
  const football = () => svg("svg", { viewBox: "0 0 40 40", class: "ball" }, svg("use", { href: "#ball" }));
  /** A fast double-click must not press whatever lands under the pointer on the next screen. */
  const button = (cls, text, on, more) => el("button", { type: "button", class: cls, on: e => { if (!e.isTrusted || performance.now() - shownAt > 250) on(e); }, ...more }, text);
  function show(name, mood, ...kids) {
    if (name !== view && scrollY > 0) scrollTo(0, 0);
    shownAt = performance.now();
    view = name;
    card.dataset.view = name;
    genie.dataset.mood = mood;
    card.replaceChildren(...kids.flat(Infinity).filter(Boolean));
  }
  /** Restart a one-shot movement: "hop", "nod" or "shake". */
  function move(how) {
    genie.classList.remove("hop", "nod", "shake");
    void genie.offsetWidth;
    genie.classList.add(how);
  }
  const heading = text => el("h2", { class: "ask top" }, text);
  const focusHeading = () => { const h = card.querySelector("h1, h2"); if (h) { h.tabIndex = -1; h.focus({ preventScroll: true }); } };
  const LETTERS = { ø: "o", ł: "l", đ: "d", ð: "d", ß: "ss", ı: "i", æ: "ae", œ: "oe", þ: "th", ə: "e" };
  const plain = s => s.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[øłđðßıæœþə]/g, c => LETTERS[c]).replace(/[’'`.-]/g, " ").replace(/\s+/g, " ").trim();

  /* ---------- player records ---------- */
  const pairs = a => (a.length ? [[a[0], a[1]], ...pairs(a.slice(2))] : []);
  const years = c => c.stays.map(([a, b]) => `${yy(a)}–${yy(b + 1)}`).join(", ");
  function player(i) {
    const p = files.meta.players[i];
    const clubs = p[8].map(c => ({ club: files.meta.clubs[c[0]], games: c[1], goals: c[2], from: c[3], to: c[c.length - 1], stays: pairs(c.slice(3)) }));
    return {
      i, name: p[0], pos: files.meta.positions[p[1]].replace("Missing", ""), nation: files.meta.nations[p[2]], birthplace: files.meta.nations[p[3]], born: p[4], height: p[5], foot: p[6], number: p[7], clubs,
      titles: p[10], bestGoals: p[11], id: p[12],
      gap: p[13],                                           // games we know he started but have no goal record for
      games: clubs.reduce((s, c) => s + c.games, 0), goals: clubs.reduce((s, c) => s + c.goals, 0),
      from: Math.min(...clubs.map(c => c.from)), to: Math.max(...clubs.map(c => c.to))
    };
  }
  const clubLine = p => p.clubs.map(c => c.club[1]).join(", ");
  const mainClub = p => p.clubs.reduce((a, b) => (b.games > a.games ? b : a)).club;
  const bornText = p => (p.born.length === 4 ? p.born : p.born ? new Date(p.born + "T12:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }) : "");

  /** What the files say about the subject of a question, in words. */
  function evidence(q, p) {
    const least = p.gap ? "at least " : "";
    switch (q.k) {
      case "pos": return p.pos.toLowerCase();
      case "foot": return ["", "left-footed", "right-footed", "two-footed"][p.foot];
      case "height": return `${p.height} cm`;
      case "born": return `born ${p.born.length === 4 ? "in " : ""}${bornText(p)}`;
      case "span": return `in the top five leagues ${span(p.from, p.to)}`;
      case "nat": return p.nation;
      case "cob": return p.birthplace && `born in ${p.birthplace}, plays for ${p.nation}`;
      case "club": case "colour": case "place": case "league": case "journey": case "giant": case "stay": case "down":
        return p.clubs.map(c => `${c.club[1]} (${years(c)})`).join(", ");
      case "apps": return plural(p.games, "league game");
      case "goals": return least + plural(p.goals, "league goal");
      case "bestg": return `best season ${least}${plural(p.bestGoals, "goal")}`;
      case "num": return `last wore ${p.number}`;
      case "title": return plural(p.titles, "league title") + " since 2012–13";
      default: return "";
    }
  }

  /* ---------- stickers ---------- */
  const DARK = "#0e1640";
  const light = hex => { const [r, g, b] = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16)); return (r * 299 + g * 587 + b * 114) / 1000 > 150; };
  const POS = { "Goalkeeper": "GK", "Centre-Back": "CB", "Left-Back": "LB", "Right-Back": "RB", "Defensive Midfield": "DM", "Central Midfield": "CM", "Attacking Midfield": "AM",
    "Left Midfield": "LM", "Right Midfield": "RM", "Left Winger": "LW", "Right Winger": "RW", "Centre-Forward": "ST", "Second Striker": "SS",
    "Defender": "DF", "Midfielder": "MF", "Forward": "FW" };
  const PARTICLES = new Set(["de", "da", "do", "dos", "di", "del", "della", "der", "den", "van", "von", "ter", "ten", "el", "al", "la", "le", "ben"]);
  /** What goes on the back of the shirt: Frenkie de Jong wears DE JONG. */
  function surname(name) {
    const w = name.split(" ");
    let k = w.length - 1;
    while (k > 1 && PARTICLES.has(w[k - 1].toLowerCase())) k--;
    return w.slice(k).join(" ").toUpperCase();
  }
  let uid = 0;
  function shirt(club, number, name) {
    const [, label, pattern, a, b] = club, id = "s" + ++uid;
    const body = "M82 34c16 9 40 9 56 0l22 8c10 4 17 11 22 21l20 40-27 14-13-18c2 34 2 66 5 97-38 8-76 8-114 0 3-31 3-63 5-97l-13 18-27-14 20-40c5-10 12-17 22-21z";
    const rect = (x, y, w, h, fill) => svg("rect", { x, y, width: w, height: h, fill });
    const path = (d, fill, opacity) => svg("path", { d, fill, opacity: opacity || 1 });
    const art = [rect(0, 0, 220, 230, a)];
    if (pattern === "stripes") for (let x = 36; x < 190; x += 27) art.push(rect(x, 0, 13.5, 230, b));
    if (pattern === "hoops") for (let y = 42; y < 210; y += 36) art.push(rect(0, y, 220, 18, b));
    if (pattern === "halves") art.push(rect(110, 0, 110, 230, b));
    if (pattern === "sleeves") art.push(path("M66 30l-6 84-52 12V30zM154 30l6 84 52 12V30z", b));
    if (pattern === "band") art.push(rect(40, 104, 140, 40, b));
    if (pattern === "sash") art.push(path("M52 50 78 34l94 130v40z", b));
    const trim = pattern === "sleeves" ? a : b;
    art.push(path("M17 106l6-12 34 17-7 13zM203 106l-6-12-34 17 7 13z", trim),                               // cuffs
      path("M58 99c8 30 6 70-1 98l-8 10V99zM162 99c-8 30-6 70 1 98l8 10V99z", DARK, .16),                    // folds
      path("M146 34c10 60 6 120-2 176h40V34z", DARK, .1), path("M76 44c-7 44-8 96-4 156l9 2c-4-58-3-112 3-158z", "#fff", .2));
    const busy = ["stripes", "halves", "hoops", "band", "sash"].includes(pattern), ink = !busy && light(a) ? DARK : "#fff", edge = busy ? DARK : "none";
    const out = svg("svg", { viewBox: "0 14 220 204", class: "art", role: "img", "aria-label": `${label} shirt${number ? ", number " + number : ""}` },
      svg("clipPath", { id }, svg("path", { d: body })),
      svg("ellipse", { cx: 110, cy: 207, rx: 64, ry: 5, fill: DARK, opacity: .18 }),
      svg("g", { "clip-path": `url(#${id})` }, ...art),
      svg("path", { d: body, fill: "none", stroke: DARK, "stroke-width": 3.5, "stroke-linejoin": "round" }),
      svg("path", { d: "M82 34c16 9 40 9 56 0-14-7-42-7-56 0z", fill: trim, stroke: DARK, "stroke-width": 3, "stroke-linejoin": "round" }));
    const print = (text, y, size, stroke) => {
      const t = svg("text", { x: 110, y, "text-anchor": "middle", fill: ink, stroke: edge, "stroke-width": stroke, "paint-order": "stroke", "stroke-linejoin": "round", style: `font:700 ${size}px var(--display);font-stretch:75%` });
      t.textContent = text;
      out.append(t);
    };
    if (name) { const back = surname(name); print(back, 78, Math.min(21, 190 / back.length), 5); }
    if (number) print(number, name ? 158 : 150, name ? 80 : 88, 8);
    return out;
  }
  function sticker(p, size) {
    const club = mainClub(p), strip = club[3].toLowerCase() === "#ffffff" ? club[4] : club[3];
    const who = el("div", { class: "who" }, el("b", {}, p.name), el("span", {}, club[1]));
    who.style.background = strip;
    who.style.color = light(strip) ? DARK : "#fff";
    return el("div", { class: "sticker " + (size || "") }, el("span", { class: "pos", "aria-hidden": "true" }, POS[p.pos] || "–"), shirt(club, p.number, size ? "" : p.name), who);
  }
  function profile(p, flip) {
    const goals = count(p.goals) + (p.gap && p.pos !== "Goalkeeper" ? " or more" : "");
    const facts = [["Position", p.pos], ["From", p.nation], ["Born", bornText(p)], ["Height", p.height ? `${p.height} cm` : ""], ["League games", count(p.games)], ["League goals", goals]].filter(f => f[1]);
    const back = flip && el("div", { class: "back", "aria-hidden": "true" }, football(), "Hoppinator");
    return el("div", { class: "reveal" + (flip ? " flipping" : "") },
      el("div", { class: "tilt" }, flip ? el("div", { class: "flip" }, back, sticker(p)) : sticker(p)),
      el("div", { class: "info" },
        el("dl", { class: "facts" }, facts.map(([k, v]) => [el("dt", {}, k), el("dd", {}, v)])),
        el("ul", { class: "clubs" }, p.clubs.map(c => el("li", {}, el("b", {}, c.club[1]), el("span", {}, years(c)))))));
  }

  /* ---------- saved games (this browser only) ---------- */
  const KEY = "hoppinator.v1", OLD_KEY = "kickinator.v1";
  let memory = [];
  function saved() {
    try {
      const games = JSON.parse(localStorage.getItem(KEY) || localStorage.getItem(OLD_KEY));
      return Array.isArray(games) ? games.filter(g => g && g.result) : memory;
    } catch { return memory; }
  }
  function record(entry) {
    memory = [entry, ...saved()].slice(0, 5000);
    try { localStorage.setItem(KEY, JSON.stringify(memory)); } catch { /* private window: keep it for this visit */ }
  }
  /** "read" (he named him in time), "golazo", "disallowed" or "none". Games saved before golazos existed are judged by the same rule. */
  function verdict(g) {
    if (g.result === "late") return g.questions > FULL ? "golazo" : "read";
    if (g.result === "stumped") return g.id && g.questions >= FULL ? "golazo" : "none";
    return g.result;
  }
  const tally = (all, what) => all.filter(g => verdict(g) === what);
  /** How many in a row he has read, counting back from the latest. */
  function run(all) { let n = 0; while (n < all.length && verdict(all[n]) === "read") n++; return n; }
  const OUTCOME = { read: g => `Read in ${g.questions}`, golazo: () => "Golazo", disallowed: () => "Ruled out by VAR", none: () => "No score" };
  function scoreboard(pop) {
    const all = saved(), you = tally(all, "golazo").length, him = tally(all, "read").length, board = $("score");
    $("score-you").textContent = you;
    $("score-him").textContent = him;
    board.setAttribute("aria-label", `Score: you ${you}, Hoppinator ${him}. Open your album`);
    board.classList.remove("pop-you", "pop-him");
    if (pop) { void board.offsetWidth; board.classList.add("pop-" + pop); }
  }
  /** Golazos in the back of the net. Every third one is a gold match ball. */
  function net(goals) {
    const n = goals.length, from = Math.max(0, Math.floor((n - 28) / 3) * 3), short = (3 - n % 3) % 3 || (n ? 0 : 3);
    const ball = (g, i) => { const gold = (from + i + 1) % 3 === 0; return el("li", { class: gold ? "gold" : "" }, football(), el("span", {}, g.name, gold ? el("em", {}, " hat-trick ball") : null)); };
    return [
      el("h3", { class: "sub first" }, n ? `${plural(n, "golazo", "golazos")}${n >= 3 ? `, ${plural(Math.floor(n / 3), "hat-trick")}` : ""}` : "No golazos yet"),
      el("p", { class: "copy" }, n ? (short ? `${short === 1 ? "One" : "Two"} more for a ${n >= 3 ? "new " : ""}hat-trick.` : "The next one starts a new hat-trick.") : `Keep me guessing for ${FULL} questions and the ball goes in here. Every third one is a gold hat-trick ball.`),
      el("ul", { class: "net" }, goals.slice(from).map(ball), Array.from({ length: short }, () => el("li", { class: "empty", "aria-hidden": "true" }, el("i"))))];
  }
  function openAlbum() {
    const all = saved(), body = $("album-body");
    if (!files) return;
    const goals = tally(all, "golazo").reverse(), right = tally(all, "read"), kids = [net(goals)];
    const latest = new Map();
    for (const g of all) if (g.id && !latest.has(g.id) && files.byId.has(g.id)) latest.set(g.id, g);
    kids.push(el("h3", { class: "sub" }, "Stickers"));
    if (!latest.size) kids.push(el("p", { class: "copy" }, "Empty so far. Every player you think of gets a sticker here, whether I guess him or not."));
    else {
      const avg = right.length ? Math.round(right.reduce((t, g) => t + g.questions, 0) / right.length) : "–";
      kids.push(el("p", { class: "copy" }, `You’ve used ${count(latest.size)} of ${count(files.N)} players.${right.length ? ` I’ve named your man ${right.length === 1 ? "once" : count(right.length) + " times"}, in ${avg} questions${right.length === 1 ? "" : " on average"}.` : ""}${latest.size > 60 ? " Here are the latest 60." : ""}`),
        el("ul", { class: "sheet" }, [...latest.values()].slice(0, 60).map(g => el("li", {}, sticker(player(files.byId.get(g.id)), "mini"), el("span", {}, OUTCOME[verdict(g)](g))))));
    }
    body.replaceChildren(...kids.flat());
    $("album").showModal();
  }

  /* ---------- home ---------- */
  /** The name, with a football for the dot on the i. */
  const wordmark = () => el("h1", { class: "title", "aria-label": "The Hoppinator" }, el("span", { "aria-hidden": "true" }, el("small", {}, "The"), "Hopp", el("span", { class: "i" }, el("span", {}, "ı"), el("i", {}, football())), "nator"));
  /** Three players who are neither stars nor complete unknowns. */
  function deal() {
    const picks = new Set();
    while (picks.size < 3) { const i = Math.floor(Math.random() * files.N), g = player(i).games; if (g >= 25 && g <= 140) picks.add(i); }
    return el("ul", { class: "ideas" }, [...picks].map(i => el("li", {}, sticker(player(i), "mini"))));
  }
  function home() {
    let ideas = null;
    if (files) {
      let hand = deal();
      const again = button("link", "Deal three more", () => { const next = deal(); hand.replaceWith(next); hand = next; });
      ideas = el("div", { class: "stuck" }, el("div", { class: "stuck-head" }, el("h2", { class: "sub" }, "Stuck for a name?"), again), hand);
    }
    show("home", "idle",
      wordmark(),
      el("p", { class: "lead" }, "Think of any player from Europe’s big five leagues from 2012–\u206013 to now. I’ll work out who it is."),
      el("p", { class: "copy" }, ["I get 20 questions and one last shot. If I still can’t name him, you’ve scored a ", el("b", {}, "golazo"), `. I know all ${files ? count(files.N) : "10,000-odd"} men who played a league game there in that time, so go obscure.`]),
      el("div", { class: "row" }, button("main big", files ? "I’ve got one" : "Opening my files…", start, { disabled: !files }), resume ? button("soft", "Back to your game", () => resume()) : button("soft", "How to play", () => $("how").showModal())),
      ideas);
  }

  /* ---------- questions ---------- */
  function start() {
    game = new Genie.Game(files);
    ballAt = 0;
    scored = false;
    sheet = [];
    track("start");
    step();
    move("hop");
    scrollTo(0, 0);
  }
  function step() {
    if (game.ready()) return guess();
    question = game.next();
    if (question === null) return guess();
    ask();
  }
  /** The ball's run at goal: one twentieth of the pitch per question. */
  function lane(x, inNet) {
    const ball = el("span", { class: "roll" }, football()), place = v => ball.style.setProperty("--x", v.toFixed(3));
    place(x);
    return { place, strip: el("div", { class: "lane" + (inNet ? " scored" : ""), "aria-hidden": "true" }, ball, el("i")) };
  }
  function ask() {
    resume = ask;
    const q = files.Q[question], n = game.log.length + 1, left = game.contenders();
    const near = Math.max(0, Math.min(1, 1 - Math.log(left) / Math.log(files.N))), at = Math.min(1, (n - 1) / FULL);
    const { strip, place } = lane(calm.matches ? at : ballAt);
    show("ask", near > .75 ? "sure" : n % 2 ? "think" : "idle",
      el("div", { class: "meter" }, el("span", {}, scored ? `Question ${n}` : `Question ${n} of ${FULL}`), el("span", {}, n === 1 ? `${count(files.N)} players in my files` : left === 1 ? "I have someone in mind" : `About ${count(left)} still fit`)),
      strip,
      el("h2", { class: "ask" }, q.t),
      el("p", { class: "hint" }, [q.h, n === FULL && !scored ? "Last question, then I get one shot." : ""].filter(Boolean).join(" ")),
      el("div", { class: "answers" }, ANSWERS.map(([k, t]) => button(k === "yes" || k === "no" ? "main" : "soft", t, () => answer(k)))),
      n > 1 ? el("div", { class: "foot" }, button("link", "Go back", back), button("link", "My answers", openAnswers), button("link", scored ? "Tell me who it was" : "Give up", () => tell(ask))) : null);
    ballAt = at;
    void strip.offsetWidth;                                 // let it start from where it was, then roll
    place(at);
    focusHeading();
  }
  function answer(a) {
    game.answer(question, a);
    step();
    move(a === "unsure" ? "hop" : a === "yes" || a === "probably" ? "nod" : "shake");
  }
  function back() {
    if (!game.log.length) return;
    question = game.back().q;
    if (game.log.length < FULL) scored = false;
    ask();
  }
  function openAnswers() {
    $("answers-body").replaceChildren(el("ol", { class: "said" }, game.log.map(({ q, a }, i) => {
      const pick = el("select", { id: "said-" + i }, ANSWERS.map(([k, t]) => el("option", { value: k, selected: k === a }, t)));
      pick.addEventListener("change", () => { game.change(i, pick.value); edited = true; });
      return el("li", {}, el("label", { for: "said-" + i }, files.Q[q].t), pick);
    })));
    $("answers").showModal();
  }

  /* ---------- guessing ---------- */
  function guess() {
    resume = guess;
    const { player: i } = game.top(), n = game.wrong.length + 1, last = !scored && game.log.length === FULL;
    show("guess", "sure",
      heading(last ? "Last shot. Is it him?" : n === 1 ? "You’re thinking of…" : "Then it must be…"),
      profile(player(i), true),
      el("div", { class: "row late" }, button("main", "Yes, that’s him", () => right(i)), button("soft", "No, wrong player", () => wrong(i))));
    focusHeading();
  }
  function wrong(i) {
    game.reject(i);
    move("shake");
    if (!scored && game.log.length >= FULL) return golazo();
    if (scored && game.wrong.length >= Genie.RULES.maxGuesses) return tell(null);
    missed();
  }
  function missed() {
    resume = missed;
    const togo = FULL - game.log.length;
    show("wrong", "lost",
      heading(scored ? "Not him either" : "Off target"),
      el("p", { class: "lead" }, scored ? "Your golazo is safe. Shall I keep trying?" : `You’re still in it. Hold out for ${plural(togo, "more question")} and you’ve scored.`),
      el("div", { class: "row" }, button("main", "Keep going", step), button("soft", scored ? "Tell me who it was" : "Give up", () => tell(missed))),
      el("div", { class: "foot bottom" }, button("link", "Go back a question", back)));
    focusHeading();
  }
  /** Question 20 has gone, and so has his last shot. */
  function golazo() {
    const { strip, place } = lane(calm.matches ? 1 : .8, true);
    scored = true;
    sheet = game.log.slice(0, FULL).map(x => ({ ...x }));
    resume = golazo;
    show("goal", "lost",
      el("h2", { class: "shout" }, "Golazo!"),
      strip,
      el("p", { class: "lead" }, `${FULL} questions, one last shot, and I still can’t name him.`),
      el("p", { class: "copy" }, "Tell me who it was and VAR will check it before it goes on the board."),
      el("div", { class: "row" }, button("main", "Tell me who it was", () => tell(golazo)), game.wrong.length < Genie.RULES.maxGuesses ? button("soft", "Let me keep trying", step) : null),
      el("div", { class: "foot bottom" }, button("link", "Go back a question", back)));
    void strip.offsetWidth;
    place(1);
    ballAt = 1;
    focusHeading();
  }

  /* ---------- the final whistle ---------- */
  /** Decide the game, put it on the board, and say why. */
  function settle(i, named) {
    const p = player(i), bad = game.clashes(i), off = game.clashes(i, sheet).length;
    const blank = sheet.filter(x => x.a === "unsure").length, owned = game.wrong.find(g => g.player === i && g.at <= FULL);
    const result = owned || (named && !scored) ? "read" : !scored ? "none" : off > SLIPS || blank > BLANKS ? "disallowed" : "golazo";
    const before = saved();
    resume = null;
    record({ id: p.id, name: p.name, result, questions: owned ? owned.at : game.log.length, guesses: game.wrong.length + (named ? 1 : 0) });
    track("finish", { result, questions: owned ? owned.at : game.log.length, player: p.name });
    scoreboard(result === "read" ? "him" : result === "golazo" ? "you" : "");
    const goals = tally(saved(), "golazo").length;
    const ruling = result === "golazo" ? (off ? `Goal given. ${off === 1 ? "One answer was" : "Two answers were"} off, but I’ll allow it.` : "Goal given. Every answer matches my files.")
      : result !== "disallowed" ? "" : off > SLIPS ? `No goal. ${off} of your answers don’t match my files, and I only allow ${SLIPS}.` : `No goal. You didn’t know ${blank} of the ${FULL} answers, and I only allow ${BLANKS}.`;
    return { p, bad, result, goals, owned, seen: before.some(x => x.id === p.id),
      ruling: ruling && el("p", { class: "var " + result }, el("b", {}, "VAR"), el("span", {}, ruling)),
      cheer: result !== "golazo" ? "" : goals % 3 === 0 ? `That’s a hat‑trick! ${goals} golazos, and a gold ball for your net.` : goals === 1 ? "Your first golazo. It’s in your net." : `That’s ${goals} golazos in your net.` };
  }
  function right(i) {
    const s = settle(i, true), { p, result } = s, qs = game.log.length, read = result === "read";
    const line = result === "golazo" ? s.cheer : result === "disallowed" ? "I needed extra time, but this one doesn’t count."
      : game.wrong.length ? `It took me ${game.wrong.length + 1} guesses, but I got there in time.`
      : p.id === NAMESAKE ? "My namesake! You know your Schalke."
      : run(saved()) === 3 ? "That’s three in a row. A hat‑trick, just like Hoppe’s."
      : s.seen ? `You’ve picked ${p.name} before, you know.` : `${p.name}. Never in doubt.`;
    show("win", read ? "win" : "idle",
      heading(read ? `Read your mind in ${qs} questions` : result === "golazo" ? `Golazo! I needed ${qs} questions` : "Ruled out by VAR"),
      el("p", { class: "lead near" }, line),
      s.ruling,
      profile(p),
      el("div", { class: "row" }, button("main", "Play again", start), result === "disallowed" ? null : share(result, read ? `The Hoppinator read my mind in ${qs} questions. I was thinking of ${p.name}. Can you beat him?` : brag(p))),
      readNext(p));
    focusHeading();
    move("hop");
    if (result !== "disallowed") confetti(mainClub(p));
  }
  const brag = p => `Golazo! I beat the Hoppinator with ${p.name}. ${FULL} questions, one last shot, and he still couldn’t get there. Who can you beat him with?`;
  function confetti(club) {
    if (calm.matches || !card.animate) return;
    const box = el("div", { class: "confetti", "aria-hidden": "true" }), colours = [club[3], club[4], "#ffc83d", "#ff7433", "#5fd0b0"];
    for (let i = 0; i < 70; i++) {
      const bit = el("i"), dx = (Math.random() - .5) * innerWidth * .9, up = 180 + Math.random() * 320, turn = Math.random() * 1400;
      bit.style.background = colours[i % colours.length];
      box.append(bit);
      bit.animate([
        { transform: "translate(0,0) rotate(0deg)", opacity: 1, easing: "cubic-bezier(.1,.7,.4,1)" },
        { transform: `translate(${dx * .7}px,${-up}px) rotate(${turn * .4}deg)`, opacity: 1, offset: .35, easing: "ease-in" },
        { transform: `translate(${dx}px,${innerHeight * .5}px) rotate(${turn}deg)`, opacity: 0 }], { duration: 1700 + Math.random() * 1300, fill: "forwards" });
    }
    document.body.append(box);
    setTimeout(() => box.remove(), 3200);
  }

  /* ---------- being told ---------- */
  /** Ask who it was. back: the screen to go back to, if there is one. */
  function tell(back) {
    const list = el("ul", { class: "found" });
    const input = el("input", { class: "field", type: "search", autocomplete: "off", spellcheck: "false", placeholder: "Start typing his name", "aria-label": "Player name" });
    const row = i => { const p = player(i); return el("li", {}, button("", [el("b", {}, p.name), el("span", {}, `${[p.pos, p.nation].filter(Boolean).join(", ")}. ${clubLine(p)}`)], () => reveal(i))); };
    input.addEventListener("input", () => {
      const words = plain(input.value).split(" ").filter(Boolean), hits = [];
      if (words.join("").length < 2) return list.replaceChildren();
      for (let i = 0; i < files.N && hits.length < 7; i++) if (words.every(w => files.names[i].includes(" " + w))) hits.push(i);
      list.replaceChildren(...(hits.length ? hits.map(row) : [el("li", {}, el("p", { class: "copy" }, "Nobody by that name. Try just his surname."))]));
    });
    show("tell", scored ? "lost" : "think",
      heading(scored ? "Go on then, who was it?" : "Giving up? Who was it?"),
      scored ? null : el("p", { class: "copy" }, `No goal unless you get through ${FULL} questions.`),
      input, list,
      el("div", { class: "foot bottom" }, back ? button("link", "Keep playing", back) : null, button("link", "He isn’t in the list", missing)));
    input.focus();
  }
  function missing() {
    resume = null;
    show("missing", "lost",
      heading("Then he’s offside"),
      el("p", { class: "lead" }, `My files cover men who played a league game in the big five from 2012–13 up to ${files.meta.asof}. Anyone who arrived after that is too new for me.`),
      el("p", { class: "copy" }, "Cup games, a place on the bench, or a career that ended before then won’t get him in. This game doesn’t count for either of us."),
      el("div", { class: "row" }, button("main", "Play again", start)));
    focusHeading();
  }
  function reveal(i) {
    const s = settle(i, false), { p, bad, result } = s;
    const check = new Genie.Game(files);
    check.log = game.log;
    check.recount();
    let better = 0;
    for (const w of check.w) if (w > check.w[i]) better++;
    const note = s.owned ? `Hang on, I did guess him, after ${plural(s.owned.at, "question")}. That one’s mine.` : bad.length ? null
      : better < 10 ? `Nothing you said clashed with my files. He was number ${better + 1} on my list.` : `Nothing you said clashed with my files. There were still ${count(better)} players I liked better.`;
    show("reveal", result === "golazo" ? "lost" : result === "read" ? "win" : "idle",
      heading(result === "golazo" ? (p.id === NAMESAKE ? "Golazo! I missed my own namesake" : `Golazo! ${p.name}`) : result === "disallowed" ? "Ruled out by VAR" : `${p.name}, was it?`),
      s.cheer ? el("p", { class: "lead near" }, s.cheer) : null,
      s.ruling,
      profile(p),
      el("h3", { class: "sub" }, bad.length ? (bad.length === 1 ? "One answer threw me" : `${bad.length} answers threw me`) : "How close I was"),
      note ? el("p", { class: "copy" }, note) : null,
      bad.length ? el("ul", { class: "clash" }, bad.map(({ q, a }) => {
        const proof = evidence(files.Q[q], p), v = files.matrix[q * files.N + i] >= 75 ? "yes" : "no";
        return el("li", {}, el("b", {}, files.Q[q].t), el("span", {}, `You said ${SAID[a]}. My files say ${v}${proof ? `: ${proof}` : ""}.`));
      })) : null,
      el("div", { class: "row" }, button("main", "Play again", start), result === "golazo" ? share(result, brag(p)) : null),
      readNext(p));
    focusHeading();
    if (result === "golazo") { move("hop"); confetti(mainClub(p)); }
  }
  /** Post it, or copy it. */
  function share(result, text) {
    const signed = text + "\n\nA Dual Eights game:", all = `${signed} ${DESK.game}`;
    const copy = button("soft", "Copy result", async () => {
      track("share", { method: "copy", result });
      try { await navigator.clipboard.writeText(all); copy.textContent = "Copied"; } catch { copy.replaceWith(el("textarea", { class: "field tight", readonly: true, rows: 4, "aria-label": "Result to copy" }, all)); }
    });
    return [el("a", { class: "soft", target: "_blank", rel: "noopener", on: () => track("share", { method: "x", result }),
      href: `https://x.com/intent/post?text=${encodeURIComponent(signed)}&url=${encodeURIComponent(DESK.game)}` }, "Post on X"), copy];
  }
  /** One good read that fits the player, from the people behind the game. */
  function readNext(p) {
    const r = DESK.pick(p), from = { player: p.name };
    return el("aside", { class: "desk", "aria-label": "From Dual Eights" },
      svg("svg", { viewBox: "0 0 40 40", class: "de", "aria-hidden": "true" }, svg("use", { href: "#de" })),
      el("div", {},
        el("p", {}, `Dual Eights: ${r.desk}`),
        el("a", { class: "read", href: r.url, on: () => track("click", { target: r.id, ...from }) }, r.text),
        el("a", { class: "more", href: DESK.newsletter, on: () => track("click", { target: "newsletter", ...from }) }, "Get new articles by email")));
  }

  /* ---------- wiring ---------- */
  $("home").addEventListener("click", home);
  for (const a of document.querySelectorAll("a[data-from]")) a.addEventListener("click", () => track("click", { target: a.dataset.from }));
  $("open-how").addEventListener("click", () => $("how").showModal());
  for (const id of ["open-album", "score"]) $(id).addEventListener("click", openAlbum);
  $("answers").addEventListener("close", () => { if (edited && view === "ask") step(); edited = false; });
  for (const d of document.querySelectorAll("dialog")) d.addEventListener("click", e => { if (e.target === d) d.close(); });
  document.addEventListener("keydown", e => {
    if (view !== "ask" || e.repeat || e.ctrlKey || e.metaKey || e.altKey || document.querySelector("dialog[open]")) return;
    if (e.key >= "1" && e.key <= "5") { e.preventDefault(); answer(ANSWERS[e.key - 1][0]); }
    else if (e.key === "Backspace") { e.preventDefault(); back(); }
  });

  scoreboard();
  home();
  Genie.load(window.HOPP_DATA).then(f => {
    f.names = f.meta.players.map(p => " " + plain(p[0] + " " + (p[14] || "")));
    f.byId = new Map(f.meta.players.map((p, i) => [p[12], i]));
    files = f;
    if (view === "home") home();
  }).catch(err => {
    console.error(err);
    show("error", "lost", heading("I can’t open my files"), el("p", { class: "lead" }, "This browser may be too old. A current version of Chrome, Edge, Firefox or Safari will work."));
  });
})();
