"""World Cup finals: each edition's knockout bracket, every game with its city and ground, and the grounds on a map.

python -I scripts/build_worldcup.py raw     (needs nations.json, raw/intl/results.csv, raw/wc/wd_venues.json) -> worldcup.json

raw/wc/wd_venues.json is the Wikidata query (CC0) for the venues of every FIFA World Cup edition:
  SELECT ?ed ?edLabel ?v ?vLabel ?coord ?cityLabel WHERE { ?ed wdt:P3450 wd:Q19317 . ?ed wdt:P115|wdt:P276 ?v .
    OPTIONAL{?v wdt:P625 ?coord} OPTIONAL{?v wdt:P131 ?city}
    SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }
"""
import csv, json, os, re, sys, unicodedata, collections, datetime

RAW = sys.argv[1]
NA = json.load(open('nations.json', encoding='utf-8'))
WC = NA['tours'].index('FIFA World Cup')
N0 = datetime.date(1872, 1, 1)
MERGE = {'Soviet Union': 'Russia', 'CIS': 'Russia'}
IX = {n: i for i, n in enumerate(NA['names'])}

# knockout rounds after the group stage(s); 1950 ended in a final group, 1974 and 1978 in second groups then a final
ROUNDS = {1930: 2, 1934: 4, 1938: 4, 1950: 0, 1954: 3, 1958: 3, 1962: 3, 1966: 3, 1970: 3, 1974: 1, 1978: 1, 1982: 2}
for y in range(1986, 2023, 4):
    ROUNDS[y] = 4
ROUNDS[2026] = 5
RNAME = {1: 'Final', 2: 'Semi-finals', 3: 'Quarter-finals', 4: 'Round of 16', 5: 'Round of 32'}
HOST = {1930: 'Uruguay', 1934: 'Italy', 1938: 'France', 1950: 'Brazil', 1954: 'Switzerland', 1958: 'Sweden', 1962: 'Chile',
        1966: 'England', 1970: 'Mexico', 1974: 'West Germany', 1978: 'Argentina', 1982: 'Spain', 1986: 'Mexico', 1990: 'Italy',
        1994: 'United States', 1998: 'France', 2002: 'South Korea and Japan', 2006: 'Germany', 2010: 'South Africa',
        2014: 'Brazil', 2018: 'Russia', 2022: 'Qatar', 2026: 'United States, Canada and Mexico'}

# results.csv city (as written there) -> Wikidata venue label(s) of that edition, where the names don't line up
CITY_FIX = {
    (1930, 'Montevideo'): ['Estadio Centenario', 'Pocitos Stadium', 'Estadio Gran Parque Central'],
    (1986, 'Guadalajara'): ['Jalisco Stadium', 'Estadio Tres de Marzo'], (1986, 'Monterrey'): ['Tecnológico Stadium', 'Estadio Universitario'],
    (2022, 'Al Rayyan'): ['Ahmad bin Ali Stadium', 'Khalifa International Stadium', 'Education City Stadium'],
    (1950, 'Rio de Janeiro'): ['Maracanã Stadium'], (1954, 'Lugano'): ['Cornaredo Stadium'],
    (1962, 'Santiago'): ['Julio Martínez Prádanos National Stadium'], (1966, 'Sheffield'): ['Hillsborough Stadium'],
    (1966, 'London'): ['Wembley Stadium', 'White City Stadium'], (1970, 'Mexico City'): ['Estadio Azteca'],
    (1974, 'Düsseldorf'): ['Rheinstadion'], (1974, 'Hamburg'): ['Volksparkstadion'], (1974, 'Hanover'): ['Niedersachsenstadion'],
    (1974, 'Stuttgart'): ['MHPArena'], (1978, 'Mar del Plata'): ['José María Minella Stadium'],
    (1982, 'Barcelona'): ['Camp Nou', 'Estadi de Sarrià'], (1982, 'Elche'): ['Estadio Manuel Martínez Valero'],
    (1982, 'Málaga'): ['La Rosaleda Stadium'], (1982, 'Valencia'): ['Mestalla Stadium'],
    (1986, 'Mexico City'): ['Estadio Azteca', 'Universitary Olympic Stadium'], (1994, 'Dallas'): ['Cotton Bowl'],
    (1994, 'Palo Alto'): ['Stanford Stadium'], (2002, 'Fukuroi'): ['Shizuoka Stadium'], (2002, 'Niigata'): ['Denka Big Swan Stadium'],
    (2002, 'Osaka'): ['Yanmar Stadium Nagai'], (2006, 'Cologne'): ['RheinEnergie Stadion'], (2006, 'Hamburg'): ['Volksparkstadion'],
    (2006, 'Hanover'): ['Niedersachsenstadion'], (2006, 'Munich'): ['Allianz Arena'], (2006, 'Stuttgart'): ['MHPArena'],
    (2010, 'Nelspruit'): ['Mbombela Stadium'], (2010, 'Port Elizabeth'): ['Nelson Mandela Bay Stadium'],
    (2010, 'Rustenburg'): ['Royal Bafokeng Stadium'], (2010, 'Johannesburg'): ['FNB Stadium', 'Ellis Park Stadium'],
    (2014, 'Porto Alegre'): ['Estádio Beira-Rio'], (2014, 'Recife'): ['Arena Cidade da Copa'], (2014, 'Rio de Janeiro'): ['Maracanã Stadium'],
    (2014, 'São Paulo'): ['Neo Química Arena'], (2018, 'Moscow'): ['Luzhniki Stadium', 'Lukoil Arena'],
    (2026, 'Dallas'): ['AT&T Stadium'], (2026, 'Guadalupe'): ['Estadio Monterrey'], (2026, 'Houston'): ['Reliant Stadium'],
    (2026, 'Mexico City'): ['Estadio Azteca'],
}
# Wikidata gaps and odd labels: a venue it lacks for an edition, a non-venue it lists, and names shown differently
ADD = [(2002, 'Q482591', 'Shizuoka Stadium', 137.9705, 34.7432, 'Fukuroi')]
DROP = {(2002, 'Maracanã District')}
SHOW = {'Reliant Stadium': 'NRG Stadium', 'Arena Pantaloneta': 'Arena Pantanal', 'Universitary Olympic Stadium': 'Estadio Olímpico Universitario',
        'Bernabéu': 'Santiago Bernabéu', 'Rostec Arena': 'Kaliningrad Stadium'}


def norm(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()


def day(d):
    return (datetime.date.fromisoformat(d) - N0).days


# ---- venues
vrows = json.load(open(os.path.join(RAW, 'wc', 'wd_venues.json'), encoding='utf-8'))['results']['bindings']
venues, vix, by_ed = [], {}, collections.defaultdict(list)
for b in vrows:
    m = re.match(r'(\d{4}) FIFA World Cup$', b['edLabel']['value'])
    if not m or 'coord' not in b or (int(m.group(1)), b['vLabel']['value']) in DROP:
        continue
    y, qid = int(m.group(1)), b['v']['value'].rsplit('/', 1)[1]
    lon, lat = map(float, re.findall(r'-?[\d.]+', b['coord']['value'])[:2])
    if qid not in vix:
        vix[qid] = len(venues)
        venues.append({'q': qid, 'nm': b['vLabel']['value'], 'll': [round(lon, 4), round(lat, 4)], 'cities': set(), 'eds': set()})
    v = venues[vix[qid]]
    v['eds'].add(y)
    if 'cityLabel' in b:
        v['cities'].add(b['cityLabel']['value'])
    if vix[qid] not in by_ed[y]:
        by_ed[y].append(vix[qid])

for y, qid, nm, lon, lat, c in ADD:
    vix[qid] = len(venues)
    venues.append({'q': qid, 'nm': nm, 'll': [lon, lat], 'cities': {c}, 'eds': {y}})
    by_ed[y].append(vix[qid])

# ---- city of each game
city = {}
with open(os.path.join(RAW, 'intl', 'results.csv'), encoding='utf-8') as f:
    for r in csv.DictReader(f):
        if r['tournament'] != 'FIFA World Cup':
            continue
        h, a = MERGE.get(r['home_team'], r['home_team']), MERGE.get(r['away_team'], r['away_team'])
        city[(day(r['date']), IX.get(h), IX.get(a))] = (r['city'], r['country'])


def venues_for(y, c):
    """the edition's venues in city c: by Wikidata's city of the venue, or the city named in the venue's label"""
    n = norm(c)
    if (y, c) in CITY_FIX:
        return [i for i in by_ed[y] if venues[i]['nm'] in CITY_FIX[(y, c)]]
    hit = [i for i in by_ed[y] if any(norm(x) == n for x in venues[i]['cities'])]
    if not hit:
        hit = [i for i in by_ed[y] if any(n in norm(x) or norm(x) in n for x in venues[i]['cities']) or n in norm(venues[i]['nm'])]
    return hit


games = [g for g in NA['games'] if g[5] == WC]
eds = collections.defaultdict(list)
for g in games:
    eds[(N0 + datetime.timedelta(days=g[0])).year].append(g)
missing = collections.Counter()
gcity = collections.defaultdict(collections.Counter)
out = []
for y in sorted(eds):
    gs = sorted(eds[y], key=lambda g: g[0])
    rows = []
    for g in gs:
        c, ctry = city.get((g[0], g[1], g[2]), ('', ''))
        vs = venues_for(y, c) if c else []
        if not vs:
            missing[(y, c)] += 1
        for v in vs:
            gcity[v][c] += 1
        rows.append([g[0], g[1], g[2], g[3], g[4], g[12] if len(g) > 12 else 0, c, vs, g[10], g[11]])

    def winner(r):
        if r[3] != r[4]:
            return r[1] if r[3] > r[4] else r[2]
        return r[1] if r[5] == 1 else r[2] if r[5] == 2 else None

    # bracket: from the final, each team's previous game, back ROUNDS[y] rounds (a drawn game replayed counts as one tie)
    R = ROUNDS[y]
    bracket, third = None, None
    if R:
        idx = {id(r): i for i, r in enumerate(rows)}

        def prev(team, before):
            for r in reversed(rows[:before]):
                if team in (r[1], r[2]):
                    return r
            return None

        def node(r, depth):
            i = idx[id(r)]
            tie = [i]
            # replay: the same pair drawn just before
            p = prev(r[1], i)
            if p and {p[1], p[2]} == {r[1], r[2]} and winner(p) is None:
                tie.insert(0, idx[id(p)])
                i = idx[id(p)]
            kids = []
            if depth > 1:
                for t in (r[1], r[2]):
                    q = prev(t, i)
                    kids.append(node(q, depth - 1) if q and winner(q) == t else {'bye': t})
            return {'g': tie, 'w': winner(r), 'k': kids}

        final = rows[-1]
        bracket = node(final, R)
        if R >= 2:
            sf = [rows[n['g'][-1]] for n in bracket['k'] if 'g' in n]
            losers = {x for r in sf for x in (r[1], r[2]) if x != winner(r)}
            for r in reversed(rows[:-1]):
                if {r[1], r[2]} == losers:
                    third = idx[id(r)]
                    break
    out.append({'y': y, 'host': HOST[y], 'R': R, 'rounds': [RNAME[k] for k in range(R, 0, -1)], 'games': rows,
                'bracket': bracket, 'third': third, 'venues': by_ed[y]})

for v in venues:
    v['nm'] = SHOW.get(v['nm'], v['nm'])
    v['wd_cities'] = sorted(v.pop('cities'))
    # shown city: the one results.csv names for its games (Wikidata often gives a district)
    v['city'] = gcity[vix[v['q']]].most_common(1)[0][0] if gcity[vix[v['q']]] else (v['wd_cities'] or [''])[0]
    v['eds'] = sorted(v['eds'])
json.dump({'venues': venues, 'eds': out}, open('worldcup.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print(len(out), 'editions', len(games), 'games', len(venues), 'venues')
print('games with no venue:', sum(missing.values()), sorted(missing.items())[:60])
