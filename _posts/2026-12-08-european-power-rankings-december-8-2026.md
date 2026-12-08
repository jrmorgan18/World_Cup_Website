---
layout: "post"
title: "European Power Rankings: Barcelona Takes the Top Spot as Injuries Test Europe's Elite"
subtitle: "December 8, 2026"
excerpt: "For the first time in several months, we have a new team atop our European Power Rankings. Barcelona's ridiculous attacking production and continued domestic dominance have been enough to finally unseat PSG, although the Spanish champions now have some significant injury concerns of their own."
date: "2026-12-08 13:30:00 -0500"
categories: ["analysis"]
section_theme: "soccer"
permalink: "/soccer/european-power-rankings-december-8-2026/"
author: "Randy Morgan"
series: "European Power Rankings"
read_time: 10
hero_image: "/assets/images/european-power-rankings-2026-12-08/barcelona-celta.jpg"
thumbnail: "/assets/images/european-power-rankings-2026-12-08/barcelona-celta.jpg"
hero_wide: true
hero_alt: "Barcelona players celebrate during their La Liga win over Celta Vigo at Camp Nou"
hero_credit: "FC Barcelona"
hero_credit_url: "https://www.fcbarcelona.com/en/football/first-team/news/4619417/fc-barcelona-4-1-celta-vigo-relentless-leaders"
power_rankings_feature: true
power_rankings_edition: "2026-27-december-8"
source_docx: "articles/European Power Rankings 12_8_26.docx"
home_feature: false
home_recent: false
feature_label: "European Power Rankings"
feature_badge: "December 8"
feature_kicker: "Europe"
feature_topic: "Top 20"
tldr: ["Barcelona rises to No. 1 after scoring 62 goals in 16 league games. PSG drops to second, while Real Madrid and Arsenal round out the top tier.", "Lazio climbs to seventh as the highest-ranked Italian club. AC Milan rises four places to ninth, while Inter slips to 11th after a run of defensive struggles.", "Real Betis and Bayer Leverkusen enter at 15th and 16th. Betis won 6–5 at Atlético Madrid, and Leverkusen’s four straight league wins include a victory at Dortmund.", "Barcelona–Manchester City, Arsenal–Real Madrid and Dortmund–Inter headline a Champions League slate that could shake up the next edition."]
---

<style>.article-body .power-rankings-team-heading--dec8 {grid-template-columns:50px minmax(0,1fr)} .power-rankings-team-heading--dec8 .power-rankings-team-heading__name {font-size:1.12rem;line-height:1.25} .article-body [data-draft-paragraph] {overflow-wrap:break-word} .article-body .power-rankings-tier-heading--dec8 {display:block;border-left:5px solid var(--tier-accent);padding-left:16px;scroll-margin-top:100px} .article-body [id] {scroll-margin-top:100px}</style>

<nav class="article-section-nav" aria-label="Jump to article section"><span>Jump to</span><a href="#top-20">Top 20</a><a href="#tier-1">Tier 1</a><a href="#tier-2">Tier 2</a><a href="#tier-3">Tier 3</a><a href="#tier-4">Tier 4</a><a href="#just-missed">Just Missed</a><a href="#champions-league-games-to-watch">Champions League Games to Watch</a></nav>

<p data-draft-paragraph="2">For the first time in several months, we have a new team atop our European Power Rankings. Barcelona&#x27;s ridiculous attacking production and continued domestic dominance have been enough to finally unseat PSG, although the Spanish champions now have some significant injury concerns of their own.</p>

<p data-draft-paragraph="3">Further down the rankings, the strength at the top of Serie A continues to be one of the more interesting developments of the season. Lazio remains unbeaten, AC Milan has joined our second tier and five Italian teams occupy spots in the top 14. Real Betis and Bayer Leverkusen are the newcomers to our top 20, replacing Juventus and RB Leipzig.</p>

<p data-draft-paragraph="4">This week&#x27;s Champions League slate should provide plenty of opportunities to reassess these rankings, with several head-to-head matchups between teams in our top two tiers.</p>

<h2 id="top-20">European Power Rankings: Top 20</h2>

{% assign ranking_edition = site.data.european_club_power_rankings.editions | where: "id", page.power_rankings_edition | first %}
<div class="power-rankings-board" aria-label="European Club Power Rankings Top 20">
{% for ranking_tier in ranking_edition.tiers %}
<section class="power-rankings-tier-card power-rankings-tier-card--{{ ranking_tier.id }}"><header><p>Tier {{ ranking_tier.id }}</p><h2>{{ ranking_tier.label }}</h2><span>{{ ranking_tier.range }}</span></header><ol>
{% for ranked_team in ranking_edition.rankings %}{% if ranked_team.tier == ranking_tier.id %}
<li><a href="#rank-{{ ranked_team.rank }}"><b>{{ ranked_team.rank }}</b><span class="power-rankings-club-mark"><img src="{{ ranked_team.logo | relative_url }}" alt="" width="42" height="42" loading="lazy"></span><span class="power-rankings-club-name">{{ ranked_team.team }}</span><small><span>Prev.</span>{{ ranked_team.previous | default: "New" }}</small></a></li>
{% endif %}{% endfor %}</ol></section>{% endfor %}</div>

<h2 class="power-rankings-tier-heading power-rankings-tier-heading--1 power-rankings-tier-heading--dec8" id="tier-1" data-draft-paragraph="5"><strong>Tier 1: The Favorites</strong></h2>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-1"><img src="{{ '/assets/images/club-logos/barcelona.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="6"><strong>1. Barcelona (↑1)</strong></span></h3>

<p data-draft-paragraph="7">Barcelona has won 15 of its first 16 La Liga games, scoring an absurd 62 goals and opening an eight-point lead over Real Madrid. Even accounting for questions about the strength of La Liga this season, it is difficult to argue with that level of dominance. Unfortunately, just as Barcelona ascends to the top spot, they will be without Lamine Yamal for the remainder of the calendar year due to a hamstring injury, while Pedri will miss at least a few games with a groin injury. Losing arguably their two most talented players makes today&#x27;s matchup with Manchester City a particularly interesting test of Barcelona&#x27;s depth and the importance of those two players to Hansi Flick&#x27;s system.</p>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-2"><img src="{{ '/assets/images/club-logos/psg.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="8"><strong>2. PSG (↓1)</strong></span></h3>

<p data-draft-paragraph="9">PSG dropped its first points of the Champions League campaign in a 2-2 draw with Roma before recording consecutive 2-0 victories domestically. There hasn&#x27;t been a significant dropoff in performance yet following the season-ending injuries to Khvicha Kvaratskhelia and Désiré Doué, but the French champions have lost two of the players who made them so difficult to defend. Their outstanding midfield remains intact, and there is still plenty of attacking talent available to Luis Enrique. The move down is as much a reflection of Barcelona&#x27;s excellence as it is PSG&#x27;s diminished attacking ceiling.</p>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-3"><img src="{{ '/assets/images/club-logos/real-madrid.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="10"><strong>3. Real Madrid (—)</strong></span></h3>

<p data-draft-paragraph="11">Madrid remains the only team with a perfect Champions League record after dismantling PSV 5-1 in the previous round. However, they have dropped five points in their last three La Liga games, allowing Barcelona to build a substantial lead. José Mourinho&#x27;s team continues to look particularly well suited to the Champions League, where its ability to attack quickly in transition can be devastating against more adventurous opponents. Wednesday&#x27;s trip to Arsenal should be one of their toughest tests of the season.</p>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-4"><img src="{{ '/assets/images/club-logos/arsenal.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="12"><strong>4. Arsenal (—)</strong></span></h3>

<p data-draft-paragraph="13">Arsenal remains unbeaten in the Champions League and holds a four-point lead atop the Premier League, but the Gunners are suddenly having trouble turning draws into victories. They have drawn five consecutive games across all competitions, including difficult matchups against Dortmund and Manchester City. Arsenal&#x27;s defensive structure remains among the best in Europe, but their attacking production pales in comparison to Barcelona and Real Madrid. They have an opportunity to make a statement against the latter on Wednesday.</p>

<h2 class="power-rankings-tier-heading power-rankings-tier-heading--2 power-rankings-tier-heading--dec8" id="tier-2" data-draft-paragraph="14"><strong>Tier 2: The Challengers</strong></h2>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-5"><img src="{{ '/assets/images/club-logos/manchester-city.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="15"><strong>5. Manchester City (↑1)</strong></span></h3>

<p data-draft-paragraph="16">City has been solid rather than spectacular of late, but they have managed to close the gap on Arsenal domestically. Enzo Maresca&#x27;s team still hasn&#x27;t consistently demonstrated the midfield control and defensive stability that characterized Pep Guardiola&#x27;s best teams. However, with Erling Haaland leading an attack that possesses plenty of speed on the wings, City is particularly well equipped to exploit Barcelona&#x27;s aggressive defensive line. A victory at Camp Nou could propel them back into the top tier.</p>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-6"><img src="{{ '/assets/images/club-logos/bayern-munich.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="17"><strong>6. Bayern Munich (↓1)</strong></span></h3>

<p data-draft-paragraph="18">The early returns for Bayern without Harry Kane have not been particularly encouraging. They suffered their first Champions League defeat at Lille, were held scoreless at Hamburg and managed just a 1-0 victory over Paderborn. Kane&#x27;s absence was always going to be difficult to overcome, not just because of his goals but because of his ability to drop into midfield and create opportunities for Bayern&#x27;s other attackers. With Jamal Musiala also sidelined again, Bayern has lost a substantial amount of its attacking creativity.</p>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-7"><img src="{{ '/assets/images/club-logos/lazio.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="19"><strong>7. Lazio (↑3)</strong></span></h3>

<p data-draft-paragraph="20">Lazio takes over as our highest-ranked Italian team after extending its unbeaten start to 14 Serie A games. They have conceded just 12 goals and sit three points clear of Roma, Inter and Milan. The lack of Champions League competition makes it difficult to gauge exactly where Lazio stands relative to Europe&#x27;s elite, but we are well beyond the point where their domestic success can be dismissed as a good run of form. Lazio is a legitimate Serie A title contender.</p>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-8"><img src="{{ '/assets/images/club-logos/borussia-dortmund.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="21"><strong>8. Borussia Dortmund (—)</strong></span></h3>

<p data-draft-paragraph="22">Dortmund earned a very respectable 1-1 draw at Arsenal before suffering its first Bundesliga defeat against an improving Bayer Leverkusen team. They recovered with a derby victory over Schalke and remain atop the Bundesliga. Dortmund doesn&#x27;t have nearly the offensive firepower of Bayern, but its defensive consistency has given it a legitimate opportunity to end a lengthy Bundesliga title drought. Wednesday&#x27;s matchup with Inter should be an excellent measuring stick for both teams.</p>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-9"><img src="{{ '/assets/images/club-logos/ac-milan.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="23"><strong>9. AC Milan (↑4)</strong></span></h3>

<p data-draft-paragraph="24">Milan moves up a tier after extending its Serie A winning streak to five games and finally producing a convincing Europa League performance with a 4-2 comeback victory at Olympiacos. Rúben Amorim&#x27;s team appears to be finding its identity, with Christian Pulisic among the players thriving in an attack that has become increasingly effective in transition. Milan has also recorded consecutive domestic clean sheets and is now level on points with Roma and Inter. After an uneven start to the season, there is plenty of reason for optimism.</p>

<figure class="soccer-article-figure soccer-article-figure--uncropped"><img src="{{ '/assets/images/european-power-rankings-2026-12-08/milan-parma.jpg' | relative_url }}" alt="AC Milan goalkeeper Mike Maignan contests the ball against Parma at San Siro" loading="lazy"><figcaption>Mike Maignan kept a clean sheet as Milan recorded its fifth straight Serie A win. Photo: <a href="https://www.acmilan.com/en/news/videos/highlights/2026-12-06/ac-milan-vs-parma-serie-a-2026-27-the-highlights" target="_blank" rel="noopener">AC Milan</a>.</figcaption></figure>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-10"><img src="{{ '/assets/images/club-logos/roma.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="25"><strong>10. Roma (↓1)</strong></span></h3>

<p data-draft-paragraph="26">Roma produced arguably its best European result of the season with a 2-2 draw at PSG, but subsequently suffered its first Serie A defeat at Bologna. Gian Piero Gasperini&#x27;s team remains level with Inter as the most productive attack in Italy, and its goal differential suggests there may be more upside here than with Lazio. However, Roma has collected just five points through five Champions League games and needs to start turning some of its competitive European performances into victories.</p>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-11"><img src="{{ '/assets/images/club-logos/inter-milan.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="27"><strong>11. Inter Milan (↓4)</strong></span></h3>

<p data-draft-paragraph="28">Inter&#x27;s defensive struggles are becoming increasingly difficult to overlook. They have played out 4-4 draws with both Atalanta and Frosinone in recent weeks, needing three late goals to salvage a point against the latter. Inter has conceded nearly twice as many league goals as some of its primary Serie A title rivals. The attacking talent remains exceptional, but the defensive solidity that has been such a crucial component of their recent Champions League success has been sorely lacking domestically.</p>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-12"><img src="{{ '/assets/images/club-logos/liverpool.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="29"><strong>12. Liverpool (—)</strong></span></h3>

<p data-draft-paragraph="30">Liverpool put together a convincing 3-0 victory at Club Brugge to move into the top eight of the Champions League standings, only to suffer a 3-0 defeat at Chelsea over the weekend. That inconsistency has been a recurring theme in Andoni Iraola&#x27;s first season at Liverpool. They have enough attacking talent to trouble anyone in Europe, but they haven&#x27;t consistently demonstrated the ability to control games against quality opposition. The Reds remain capable of making a deep Champions League run, although it is difficult to see them as one of the favorites right now.</p>

<h2 class="power-rankings-tier-heading power-rankings-tier-heading--3 power-rankings-tier-heading--dec8" id="tier-3" data-draft-paragraph="31"><strong>Tier 3: The Contenders</strong></h2>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-13"><img src="{{ '/assets/images/club-logos/atletico-madrid.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="32"><strong>13. Atlético Madrid (↓2)</strong></span></h3>

<p data-draft-paragraph="33">Atlético drops a tier following consecutive defeats to Barcelona and Real Betis, with the latter coming in a ridiculous 6-5 home loss. Allowing six goals at home is not something we have come to expect from a Diego Simeone team. Atlético has plenty of attacking talent and has shown more offensive upside this season, but some of that appears to have come at the expense of its traditional defensive stability. They are now 11 points behind Barcelona in La Liga.</p>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-14"><img src="{{ '/assets/images/club-logos/como.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="34"><strong>14. Como (—)</strong></span></h3>

<p data-draft-paragraph="35">Como&#x27;s remarkable debut Champions League campaign continued with a victory over AEK Athens, giving them 12 points through five games. They followed that by dismantling Juventus 3-0 before suffering a disappointing loss to Monza. What continues to be so impressive about Cesc Fàbregas&#x27; team is its willingness and ability to play through pressure against more established opponents rather than adopting a more conservative approach. Wednesday&#x27;s matchup with Real Betis features two of the best stories in European soccer this season.</p>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-15"><img src="{{ '/assets/images/club-logos/real-betis.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="36"><strong>15. Real Betis (NEW)</strong></span></h3>

<p data-draft-paragraph="37">Betis may have been the biggest oversight in our previous rankings. They have won four of their first five Champions League games, beaten Real Madrid domestically and now have a victory over Atlético Madrid following Sunday&#x27;s wild 6-5 affair. They sit just four points behind Atlético in La Liga with a game in hand. Manuel Pellegrini&#x27;s team has been producing quality results in both competitions for long enough to warrant a spot in the third tier.</p>

<figure class="soccer-article-figure soccer-article-figure--uncropped"><img src="{{ '/assets/images/european-power-rankings-2026-12-08/betis-atletico.jpg' | relative_url }}" alt="Real Betis players during their 6–5 win at Atlético Madrid" loading="lazy"><figcaption>Real Betis won an 11-goal game at the Metropolitano. Photo: <a href="https://www.estadiodeportivo.com/futbol/primera-division/atletico-betis-arbitraje-caserisimo-puede-exhibicion-20261206-551990.html" target="_blank" rel="noopener">IMAGO via Estadio Deportivo</a>.</figcaption></figure>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-16"><img src="{{ '/assets/images/club-logos/bayer-leverkusen.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="38"><strong>16. Bayer Leverkusen (NEW)</strong></span></h3>

<p data-draft-paragraph="39">Leverkusen has quietly worked its way back into the Bundesliga title race, winning four consecutive games in the Bundesliga, highlighted by a 2-1 victory at Dortmund. They are now just two points off the Bundesliga lead. After an uneven start to the season, Leverkusen&#x27;s attack is becoming considerably more productive. With Bayern dealing with significant injuries and Dortmund lacking an elite attack, there is a real opportunity for Leverkusen to make this a three-team title race.</p>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-17"><img src="{{ '/assets/images/club-logos/porto.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="40"><strong>17. Porto (↑1)</strong></span></h3>

<p data-draft-paragraph="41">Porto finally dropped its first domestic points of the season but remains unbeaten with 37 points from 13 games. They have also resurrected their Champions League hopes with consecutive victories over Napoli and Feyenoord after losing their first three games. The trip to Anfield this week will provide a much better indication of whether Porto&#x27;s domestic dominance is representative of a team capable of competing with Europe&#x27;s best.</p>

<h2 class="power-rankings-tier-heading power-rankings-tier-heading--4 power-rankings-tier-heading--dec8" id="tier-4" data-draft-paragraph="42"><strong>Tier 4: The Chasing Pack</strong></h2>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-18"><img src="{{ '/assets/images/club-logos/brentford.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="43"><strong>18. Brentford (↓1)</strong></span></h3>

<p data-draft-paragraph="44">Of the three emerging English teams in our rankings, Brentford has been the most impressive in recent weeks. They followed a victory over Manchester United with draws against Arsenal and Manchester City and have lost just twice through 14 Premier League games. Their plus-13 goal differential is better than that of either of the Manchester clubs or Arsenal. Brentford&#x27;s slight drop in the rankings has more to do with the teams moving ahead of them than anything they have done.</p>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-19"><img src="{{ '/assets/images/club-logos/brighton.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="45"><strong>19. Brighton (↓4)</strong></span></h3>

<p data-draft-paragraph="46">Brighton hasn&#x27;t scored a goal since our previous rankings, following a loss to Newcastle with scoreless draws against Bournemouth and Nottingham Forest. Despite those struggles, they remain fourth in the Premier League and possess the best goal differential in England. The larger body of work is still impressive, but Brighton needs to rediscover some of the attacking production that made them one of the most entertaining teams in Europe earlier this season.</p>

<h3 class="power-rankings-team-heading power-rankings-team-heading--dec8" id="rank-20"><img src="{{ '/assets/images/club-logos/bournemouth.png' | relative_url }}" alt="" width="50" height="50" loading="lazy"><span class="power-rankings-team-heading__name" data-draft-paragraph="47"><strong>20. Bournemouth (↓4)</strong></span></h3>

<p data-draft-paragraph="48">Bournemouth&#x27;s domestic momentum has stalled a bit, culminating in a disappointing 2-0 home loss to Hull City. However, they have maintained a perfect record in the Europa League, including an impressive comeback victory at Celta Vigo while playing with ten men. Balancing the demands of domestic and European competition will continue to test Bournemouth&#x27;s depth, but their success in Europe is enough to keep them in the top 20 for now.</p>

<h2 id="just-missed" data-draft-paragraph="49"><strong>Just Missed</strong></h2>

<p data-draft-paragraph="50">Juventus, Chelsea, Benfica, Freiburg, Sporting CP, Leeds United, RB Leipzig and PSV.</p>

<h2 id="champions-league-games-to-watch" data-draft-paragraph="51"><strong>Champions League Games to Watch</strong></h2>

<p data-draft-paragraph="52">This week&#x27;s slate is particularly intriguing from a power rankings perspective, with ten of our top 20 teams facing one another.</p>

<h3 data-draft-paragraph="53"><strong>Tuesday, December 8 (All times ET)</strong></h3>

<p data-draft-paragraph="54"><strong>Barcelona (1) vs. Manchester City (5), 3 PM:</strong> Can Barcelona maintain its attacking production and midfield control without Yamal and Pedri? City has a great opportunity to take advantage.</p>

<p data-draft-paragraph="55"><strong>Roma (10) vs. Sporting CP, 3 PM:</strong> Roma&#x27;s domestic performances suggest they should be in a considerably better position in the Champions League standings. They need three points here.</p>

<h3 data-draft-paragraph="56"><strong>Wednesday, December 9</strong></h3>

<p data-draft-paragraph="57"><strong>Real Betis (15) vs. Como (14), 12:45 PM:</strong> Two of the best stories of this European season, both with legitimate opportunities to finish in the top eight of the Champions League.</p>

<p data-draft-paragraph="58"><strong>Arsenal (4) vs. Real Madrid (3), 3 PM:</strong> Perhaps the most intriguing tactical matchup of the round, pitting Arsenal&#x27;s defensive organization against Madrid&#x27;s explosive transition attack.</p>

<p data-draft-paragraph="59"><strong>Borussia Dortmund (8) vs. Inter Milan (11), 3 PM:</strong> Dortmund has an opportunity to demonstrate it belongs among Europe&#x27;s elite, while Inter needs to show some semblance of its previous defensive form.</p>

<p data-draft-paragraph="60"><strong>Liverpool (12) vs. Porto (17), 3 PM:</strong> A great opportunity for Porto to validate its domestic success against a talented but inconsistent Liverpool team.</p>

<p data-draft-paragraph="61">There is a fair amount of uncertainty at the top of European soccer right now. PSG, Barcelona and Bayern have all lost some of their most important players to injuries, Real Madrid has been dropping points domestically and Arsenal has struggled to find winning goals in recent weeks.</p>

<p data-draft-paragraph="62">The opportunity is there for several of the teams in our second tier to close the gap. This week&#x27;s Champions League games should give us a better idea of which ones are capable of doing so.</p>
