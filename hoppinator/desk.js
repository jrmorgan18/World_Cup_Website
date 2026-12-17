/* Where the game sends people next: the soccer desk at Dual Eights. */
(function () {
  "use strict";
  const SITE = "https://dualeights.com";
  // Players with their own entry in the USMNT Player Pool: game id -> the bit after #player- on that page.
  const POOL = {
    315779: "christian-pulisic", 332697: "weston-mckennie", 349701: "antonee-robinson", 504215: "gio-reyna",
    503991: "yunus-musah", 332705: "tyler-adams", 370846: "tim-weah", 503770: "folarin-balogun",
    578539: "chris-richards", 393323: "brenden-aaronson", 504153: "joe-scally", 393325: "josh-sargent",
    689505: "johnny-cardoso", 361104: "sergino-dest", 467437: "malik-tillman", 670096: "tanner-tessmann",
    504209: "gianluca-busio", 429259: "mark-mckenzie", 923945: "noahkai-banks", 711517: "kevin-paredes",
    145466: "tim-ream", 627207: "ricardo-pepi", 389253: "auston-trusty", 820241: "damion-downs",
    1058514: "montrell-culbreath", 425306: "matt-turner", 866579: "cole-campbell", 985806: "alex-freeman",
    795738: "paxten-aaronson", 475208: "bryan-reynolds", 315291: "haji-wright", 999127: "benjamin-cremaschi",
    683812: "john-tolkin", 746833: "caleb-wiley", 1007383: "zavier-gozo", 796429: "justin-che",
    1193849: "mathis-albert"
  };
  window.HOPP_DESK = {
    game: SITE + "/hoppinator/",
    newsletter: SITE + "/soccer/#nl-heading",
    analytics: "G-BNPNP2JMCR",
    /** The most fitting read after a game about this player. Soccer pages only. */
    pick(p) {
      if (POOL[p.id]) return { id: "player-pool", desk: "USMNT Player Pool", text: `Find ${p.name} in our USMNT depth chart for 2030`, url: `${SITE}/soccer/project-2030/player-pool/#player-${POOL[p.id]}` };
      if (p.nation === "United States") return { id: "project-2030", desk: "Project 2030", text: "Our four-year scouting report on the USMNT", url: SITE + "/soccer/project-2030/" };
      if (p.clubs.some(c => c.club[1] === "Barcelona")) return { id: "barcelona", desk: "Barcelona", text: "Inside Barça’s season: results, squad and ratings", url: SITE + "/soccer/barcelona/" };
      return { id: "analysis", desk: "European analysis", text: "Who’s the best team in Europe? See our Power Rankings", url: SITE + "/soccer/analysis/" };
    }
  };
})();
