# Cross-Era International Soccer Simulator

Pick any two men's national teams, each in any year from 1872 on, and play the game 10,000 times. Say, Brazil 1970 against Spain 2010, or the Mighty Magyars of 1953 against Germany 2014. The national-team half of the [club soccer simulator](https://zachzc3.github.io/soccer-cross-era-sim/), and a companion to the [NFL](https://zachzc3.github.io/nfl-cross-era-sim/) and [college football](https://zachzc3.github.io/cfb-cross-era-sim/) simulators, with the same look.

Live: https://zachzc3.github.io/national-soccer-cross-era-sim/

## Tabs

- **Head to head** (`#sim/n/brazil-1970/spain-2010/n`): a scoreboard with win, draw and loss odds, expected goals, the most likely score, a histogram of the 10,000 goal differences, the most common scores and a tale of the tape. Options:
  - venue: neutral or either side at home;
  - scoring: today's goals per game in internationals, or either team's year;
  - format: a group game, or a knockout with extra time and penalties.

  Below that, a table of the best national-team years by span, which can be loaded into either slot. Every matchup has its own link.
- **Elo by team** (`#elo/n/brazil,germany,spain/1872-2026`): up to three teams game by game, with each line's peak (★) and low (▼); hover for each game.
- **Team history** (`#team/n/italy`): major titles, record, goals and every year with its record and Elo at the start and end.
- **Year** (`#season/n/brazil/1970`): every international of one team's year with the pregame win and draw chance and the Elo change.
- **Tournaments** (`#cup/eu/2016`): every edition of the World Cup (1930–2026), the Euros, the Copa América (and the South American Championship before it), the Africa Cup of Nations, the Asian Cup, the Gold Cup (with the CONCACAF Championship before it), the OFC Nations Cup and the Confederations Cup (with the King Fahd Cup). The knockout bracket from its first knockout round to the final, with two-legged ties, replays, shootouts and the third-place game; editions that ended in a final group have no bracket. Every game with its stage, score, pregame odds and ground, and a zoomable world map: this edition's grounds sized by games, or every ground the tournament has used. Tap a bracket game to see where it was played, or a ground for its games. The old `#worldcup/1970` links still work.
- **Flags and badges**: every team shows its flag, or with the toggle beside the tabs its federation badge, in links, the scoreboard, headers, titles and brackets. The Soviet Union shows its own flag in its years. Every team has a badge (the crest in its Wikipedia infobox, or for a few its federation's); one per team, today's, whatever the year.
- **Titles** (`#titles/wc`): the champions of the World Cup, Euros, Copa América, Africa Cup of Nations, Asian Cup, Gold Cup, OFC Nations Cup and Confederations Cup, by year or by the champion's Elo, and the teams with the most titles. Each row opens that edition's bracket.
- **Upsets** (`#upsets/n`): the 100 biggest upsets by the winner's pregame chance, for all internationals, competitive games only or World Cup finals, by start year and team.
- **TV ratings** (`#ratings/ger`): the most-watched football broadcasts in the UK, Germany, France, Spain and Canada (mostly World Cup and Euros games).

The links use the club site's form (`#team/n/…`), so its old national-team links land in the right place; a bare `#team/brazil` is filled in.

## Data

| Source | Used for | License |
|---|---|---|
| [martj42/international_results](https://github.com/martj42/international_results) by Mart Jürisoo (`results.csv`, `shootouts.csv`, `former_names.csv`) | Every men's international, 30 November 1872 to 17 November 2026, and shootout winners | CC0 |
| [Wikidata](https://www.wikidata.org) (query in `scripts/build_tournaments.py`; city lookups in `scripts/fetch_cities.py`) | The grounds of each tournament edition (venues and locations of each edition item: World Cup Q19317, Euro Q260858, Copa América Q178750, AFCON Q83145, Asian Cup Q157894, Gold Cup Q189327, CONCACAF Championship Q2713438, OFC Nations Cup Q213070, Confederations Cup Q171789) and their coordinates, and the coordinates of host cities with no ground on record; a few gaps and odd labels are fixed by hand in the script | CC0 |
| [Wikimedia Commons](https://commons.wikimedia.org) and English Wikipedia (`scripts/fetch_marks.py`; every file and its licence in `marks.json`) | Flags (`flags/`, 225, from Commons: public domain except Oman's, OGL-om 1.0, and one CC0) and badges (`badges/`, 225: each team's infobox crest, or its federation's, shrunk to 64 px). About half the badges are non-free files on Wikipedia; all are the federations' trademarks, shown small for identification, as the club site shows club logos. Of the freely licensed ones, Australia's was vectored by FOX 52 (CC BY-SA 4.0), San Marino's is by the FSGC (CC BY-SA 4.0) and Sierra Leone's by Vale93b (CC BY-SA 3.0) | Flags: public domain, CC0, OGL-om. Badges: trademarks of the federations |
| [world-atlas](https://github.com/topojson/world-atlas) 2.0.2 `countries-110m` (`world.json`), Copyright 2013–2019 Michael Bostock, from Natural Earth | Country outlines on the tournament map | ISC (Natural Earth: public domain) |
| English Wikipedia: "List of most-watched television broadcasts" (its France, Germany and Spain sections), "… in the United Kingdom", "… in the United States" and "… in Canada" | TV audiences (`tv.json`): football entries only, figures as those articles quote BARB, AGF/GfK, Médiamétrie, Kantar and Numeris. The US list has no football rows and the Italian section none either | CC BY-SA 4.0 |

Raw downloads live in `raw/`, which git ignores. To rebuild:

```
mkdir -p raw/intl raw/tv
for f in results shootouts former_names; do curl -L -o raw/intl/$f.csv https://raw.githubusercontent.com/martj42/international_results/master/$f.csv; done
python -I -X utf8 scripts/build_nations.py raw .    # nations.json, and the nation settings in meta.json
python -I -X utf8 scripts/build_upsets.py           # upsets.json
# Tournament grounds: save the Wikidata query in scripts/build_tournaments.py as raw/wc/wd_venues_all.json (query.wikidata.org/sparql, JSON)
python -I -X utf8 scripts/build_tournaments.py raw  # tournaments.json, and raw/wc/need_cities.json
python -I -X utf8 scripts/fetch_cities.py raw       # raw/wc/wd_cities.json: host-city coordinates
python -I -X utf8 scripts/build_tournaments.py raw  # again, now matching and placing those cities
python -I -X utf8 scripts/fetch_marks.py            # flags/, badges/, marks.json (Wikimedia Commons, Wikipedia)
curl -L -o world.json https://cdn.jsdelivr.net/npm/world-atlas@2.0.2/countries-110m.json
python -I -X utf8 scripts/build_tv.py raw/tv        # tv.json (raw/tv: the MediaWiki API answers for the lists above)
```

Bump `DATA_V` in `index.html` whenever a data file changes, so browsers fetch the new copy.

## Method

**Elo** follows the World Football Elo Ratings method:

- K is 60 for World Cup finals and 50 for continental finals and the Confederations Cup. It is 40 for qualifiers and the Nations Leagues, 30 for other tournaments and 20 for friendlies. A wider margin scales K up: ×1.5 for two goals, ×(11 + margin)/8 beyond.
- Home advantage is 100 and ratings never regress.
- A team's first rating is 1500 before 1920 and 1350 after. States that broke away from Yugoslavia, the Soviet Union and Czechoslovakia since 1990 start 150 below their parent. The Czech Republic and Serbia carry on Czechoslovakia's and Yugoslavia's ratings, and Russia carries on the Soviet Union's and the CIS's; the page shows "Soviet Union" for 1924–91 and "West Germany" for 1949–90.
- A team's rating for a year is its Elo after its last game that year.
- A tournament's champion is the winner of its last match, or the leader of a final round-robin (1950: Uruguay). Editions are told apart by gaps of more than 120 days and named for the year they began.

**The simulation.** The rating gap D (plus 100 when one side is at home) splits the expected goals as log(λA/λB) = D/230. The constant 230 is a Poisson maximum-likelihood fit to every big-five club game since 1950 (see the club site). The total is today's average across internationals (2.72 goals a game) or either team's year, a five-year running average. Goals are drawn from Poisson distributions. In a knockout, a draw gets 30 minutes of extra time (a third of each side's rate), then a coin-flip shootout.

**Brackets** are rebuilt from the results. For the World Cup the number of knockout rounds is set by hand: starting from the final, each team's previous game is its previous round. A drawn game followed by the same pair again is a replay (1934, 1938), and 1974, 1978 and 1982 had a second group stage before the final or semi-finals. For the other tournaments the rounds are found: walking back from the final, a round counts when each team's previous tie was won by it, the loser played no more (bar a third-place game), neither team was still within its group games (as many as the fewest any team played), and every game left over came before it. Games of the same pair within ten days of each other, with no other game for either between, are one tie: two legs (decided on goals over both, then a play-off or shootout) or a replay. Editions decided in a final group (most Copas before 1975, CONCACAF 1963–1989, Africa 1959 and 1976, Asia 1956–1968, Copa América 1989 and 1991) have no bracket; they are listed by hand where the last game looks like a final but wasn't. Champions of two-legged finals are decided on aggregate (Paraguay won the 1979 Copa América and Uruguay the 1983 one, though each lost the last game).

**Grounds.** The results name each game's city, not its ground. A game is placed at the edition's ground in that city, matched by name, or, where Wikidata files the ground under a district (Allianz Arena in Schwabing-Freimann), by lying within 25 km of the city. Where no ground of that edition is on record, the game is placed at the city itself (a hollow ring on the map), from Wikidata's coordinates for the city (eight small cities the search didn't settle are placed by hand in the script). Wikidata names some editions for the year they were due (Euro 2020, played in 2021), so such grounds go with the edition begun the next year. At the World Cup, where a city had more than one ground that year (Montevideo 1930, London 1966, Buenos Aires 1978, Madrid, Barcelona and Seville 1982, Mexico City, Guadalajara and Monterrey 1986, Johannesburg 2010, Moscow 2018, Doha and Al Rayyan 2022), the game is listed under all of them, and the map counts it for each; the same goes for the other tournaments.

**Upsets** rank wins by the winner's pregame chance from the Elo and Poisson model, with home advantage; draws don't count.

## Known gaps

- Early decades had few games and few opponents: Britain's four teams played mostly each other until the 1920s, and South American and European teams rarely met before the 1930 World Cup, so early ratings say how a team did against its own region.
- Every team's Elo is on one scale, but comparing eras assumes the world's average team stayed equally good.
- Women's internationals are not in the data.
