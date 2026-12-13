"""Major tournaments: each edition's knockout bracket, every game with its city and ground, and the grounds on a map.

python -I scripts/build_tournaments.py raw   (needs nations.json, raw/intl/results.csv, raw/wc/wd_venues_all.json) -> tournaments.json

raw/wc/wd_venues_all.json is this Wikidata query (CC0), the venues of every edition of the competitions in COMPS:
  SELECT ?comp ?ed ?edLabel ?v ?vLabel ?coord ?cityLabel WHERE {
    VALUES ?comp {wd:Q19317 wd:Q260858 wd:Q178750 wd:Q83145 wd:Q157894 wd:Q189327 wd:Q2713438 wd:Q213070 wd:Q171789}
    ?ed wdt:P3450 ?comp . ?ed wdt:P115|wdt:P276 ?v . OPTIONAL{?v wdt:P625 ?coord} OPTIONAL{?v wdt:P131 ?city}
    SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }
raw/wc/wd_cities.json (scripts/fetch_cities.py) holds host-city coordinates: to match grounds Wikidata files under a
district, and to place games whose ground is not on record.

Brackets: the World Cup's knockout rounds are set by hand (ROUNDS); for the others they are found from the results.
Walking back from the final, a round counts when each team's previous tie was won by it, the loser played no more
(bar a third-place game), neither team was still within its group games (as many as the
fewest any team played), and every game left over came before it. Two games of the same pair within ten days
(two legs, or a replay) are one tie; the team that plays on is its winner.
"""
import csv, json, os, re, sys, unicodedata, collections, datetime

RAW = sys.argv[1]
NA = json.load(open('nations.json', encoding='utf-8'))
N0 = datetime.date(1872, 1, 1)
MERGE = {'Soviet Union': 'Russia', 'CIS': 'Russia'}
IX = {n: i for i, n in enumerate(NA['names'])}
# key, name, tournament names in the results, Wikidata items
COMPS = [('wc', 'FIFA World Cup', ['FIFA World Cup'], ['Q19317']),
         ('eu', 'UEFA European Championship', ['UEFA Euro'], ['Q260858']),
         ('ca', 'Copa América', ['Copa América'], ['Q178750']),
         ('af', 'Africa Cup of Nations', ['African Cup of Nations'], ['Q83145']),
         ('as', 'AFC Asian Cup', ['AFC Asian Cup'], ['Q157894']),
         ('gc', 'Gold Cup / CONCACAF Championship', ['Gold Cup', 'CONCACAF Championship'], ['Q189327', 'Q2713438']),
         ('oc', 'OFC Nations Cup', ['Oceania Nations Cup'], ['Q213070']),
         ('cc', 'FIFA Confederations Cup', ['Confederations Cup'], ['Q171789'])]
ROUNDS = {1930: 2, 1934: 4, 1938: 4, 1950: 0, 1954: 3, 1958: 3, 1962: 3, 1966: 3, 1970: 3, 1974: 1, 1978: 1, 1982: 2}
for y in range(1986, 2023, 4):
    ROUNDS[y] = 4
ROUNDS[2026] = 5
RNAME = {1: 'Final', 2: 'Semi-finals', 3: 'Quarter-finals', 4: 'Round of 16', 5: 'Round of 32', 6: 'Round of 64'}
# editions that ended in a final group of four (or a double round-robin) though not every game was in it:
# the last game there was no final, so no bracket
NOBRACKET = {('ca', 1925), ('ca', 1989), ('ca', 1991), ('af', 1976), ('gc', 1963), ('gc', 1985), ('gc', 1989)}
# the name an edition goes by, where it is not the year it began
LABEL = {('eu', 2021): '2020 (2021)', ('af', 2022): '2021 (2022)', ('af', 2024): '2023 (2024)', ('as', 2024): '2023 (2024)',
         ('ca', 1936): '1937'}
HOST = {('eu', 2021): '11 countries', ('eu', 1988): 'West Germany', ('eu', 1976): 'Yugoslavia'}
WCHOST = {1974: 'West Germany', 2002: 'South Korea and Japan', 2026: 'United States, Canada and Mexico'}

# results.csv city (as written there) -> Wikidata venue label(s) of that edition, where the names don't line up
CITY_FIX = {
    ('wc', 1930, 'Montevideo'): ['Estadio Centenario', 'Pocitos Stadium', 'Estadio Gran Parque Central'],
    ('wc', 1986, 'Guadalajara'): ['Jalisco Stadium', 'Estadio Tres de Marzo'], ('wc', 1986, 'Monterrey'): ['Tecnológico Stadium', 'Estadio Universitario'],
    ('wc', 2022, 'Al Rayyan'): ['Ahmad bin Ali Stadium', 'Khalifa International Stadium', 'Education City Stadium'],
    ('wc', 1950, 'Rio de Janeiro'): ['Maracanã Stadium'], ('wc', 1954, 'Lugano'): ['Cornaredo Stadium'],
    ('wc', 1962, 'Santiago'): ['Julio Martínez Prádanos National Stadium'], ('wc', 1966, 'Sheffield'): ['Hillsborough Stadium'],
    ('wc', 1966, 'London'): ['Wembley Stadium', 'White City Stadium'], ('wc', 1970, 'Mexico City'): ['Estadio Azteca'],
    ('wc', 1974, 'Düsseldorf'): ['Rheinstadion'], ('wc', 1974, 'Hamburg'): ['Volksparkstadion'], ('wc', 1974, 'Hanover'): ['Niedersachsenstadion'],
    ('wc', 1974, 'Stuttgart'): ['MHPArena'], ('wc', 1978, 'Mar del Plata'): ['José María Minella Stadium'],
    ('wc', 1982, 'Barcelona'): ['Camp Nou', 'Estadi de Sarrià'], ('wc', 1982, 'Elche'): ['Estadio Manuel Martínez Valero'],
    ('wc', 1982, 'Málaga'): ['La Rosaleda Stadium'], ('wc', 1982, 'Valencia'): ['Mestalla Stadium'],
    ('wc', 1986, 'Mexico City'): ['Estadio Azteca', 'Universitary Olympic Stadium'], ('wc', 1994, 'Dallas'): ['Cotton Bowl'],
    ('wc', 1994, 'Palo Alto'): ['Stanford Stadium'], ('wc', 2002, 'Fukuroi'): ['Shizuoka Stadium'], ('wc', 2002, 'Niigata'): ['Denka Big Swan Stadium'],
    ('wc', 2002, 'Osaka'): ['Yanmar Stadium Nagai'], ('wc', 2006, 'Cologne'): ['RheinEnergie Stadion'], ('wc', 2006, 'Hamburg'): ['Volksparkstadion'],
    ('wc', 2006, 'Hanover'): ['Niedersachsenstadion'], ('wc', 2006, 'Munich'): ['Allianz Arena'], ('wc', 2006, 'Stuttgart'): ['MHPArena'],
    ('wc', 2010, 'Nelspruit'): ['Mbombela Stadium'], ('wc', 2010, 'Port Elizabeth'): ['Nelson Mandela Bay Stadium'],
    ('wc', 2010, 'Rustenburg'): ['Royal Bafokeng Stadium'], ('wc', 2010, 'Johannesburg'): ['FNB Stadium', 'Ellis Park Stadium'],
    ('wc', 2014, 'Porto Alegre'): ['Estádio Beira-Rio'], ('wc', 2014, 'Recife'): ['Arena Cidade da Copa'], ('wc', 2014, 'Rio de Janeiro'): ['Maracanã Stadium'],
    ('wc', 2014, 'São Paulo'): ['Neo Química Arena'], ('wc', 2018, 'Moscow'): ['Luzhniki Stadium', 'Lukoil Arena'],
    ('wc', 2026, 'Dallas'): ['AT&T Stadium'], ('wc', 2026, 'Guadalupe'): ['Estadio Monterrey'], ('wc', 2026, 'Houston'): ['Reliant Stadium'],
    ('wc', 2026, 'Mexico City'): ['Estadio Azteca'],
}
# Wikidata gaps and odd labels: a venue it lacks for an edition, a non-venue it lists, and names shown differently
ADD = [('wc', 2002, 'Q482591', 'Shizuoka Stadium', 137.9705, 34.7432, 'Fukuroi')]
DROP = {('wc', 2002, 'Maracanã District')}
SHOW = {'Reliant Stadium': 'NRG Stadium', 'Arena Pantaloneta': 'Arena Pantanal', 'Universitary Olympic Stadium': 'Estadio Olímpico Universitario',
        'Bernabéu': 'Santiago Bernabéu', 'Rostec Arena': 'Kaliningrad Stadium'}


def norm(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()


def day(d):
    return (datetime.date.fromisoformat(d) - N0).days


QK = {q: c[0] for c in COMPS for q in c[3]}
# Wikidata's location (P276) of an edition is sometimes the host country or a city, not a ground: drop any
# "ground" named like a place in the results
with open(os.path.join(RAW, 'intl', 'results.csv'), encoding='utf-8') as f:
    PLACES = {x for r in csv.DictReader(f) for x in (r['city'], r['country'])}
PLACES |= {'South America', 'Europe', 'Africa', 'Asia', 'Oceania', 'North America'}
PLACEPT = {}
# ---- venues
venues, vix, by_ed = [], {}, collections.defaultdict(list)
for b in json.load(open(os.path.join(RAW, 'wc', 'wd_venues_all.json'), encoding='utf-8'))['results']['bindings']:
    k = QK[b['comp']['value'].rsplit('/', 1)[1]]
    m = re.search(r'(\d{4})', b['edLabel']['value'])
    if not m or 'coord' not in b or (k, int(m.group(1)), b['vLabel']['value']) in DROP:
        continue
    if b['vLabel']['value'] in PLACES:
        # a host city, not a ground: its point can still place that edition's games in it
        PLACEPT[(k, int(m.group(1)), b['vLabel']['value'])] = [round(float(x), 4) for x in re.findall(r'-?[\d.]+', b['coord']['value'])[:2]]
        continue
    y, qid = int(m.group(1)), b['v']['value'].rsplit('/', 1)[1]
    lon, lat = map(float, re.findall(r'-?[\d.]+', b['coord']['value'])[:2])
    if qid not in vix:
        vix[qid] = len(venues)
        venues.append({'q': qid, 'nm': b['vLabel']['value'], 'll': [round(lon, 4), round(lat, 4)], 'wd': set(), 'eds': set()})
    v = venues[vix[qid]]
    v['eds'].add((k, y))
    if 'cityLabel' in b:
        v['wd'].add(b['cityLabel']['value'])
    if vix[qid] not in by_ed[(k, y)]:
        by_ed[(k, y)].append(vix[qid])
for k, y, qid, nm, lon, lat, c in ADD:
    vix[qid] = len(venues)
    venues.append({'q': qid, 'nm': nm, 'll': [lon, lat], 'wd': {c}, 'eds': {(k, y)}})
    by_ed[(k, y)].append(vix[qid])

# ---- city and country of each game
TN = {t: c[0] for c in COMPS for t in c[2]}
city = {}
with open(os.path.join(RAW, 'intl', 'results.csv'), encoding='utf-8') as f:
    for r in csv.DictReader(f):
        if r['tournament'] in TN:
            h, a = MERGE.get(r['home_team'], r['home_team']), MERGE.get(r['away_team'], r['away_team'])
            city[(day(r['date']), IX.get(h), IX.get(a))] = (r['city'], r['country'])
CITY = {}
cf = os.path.join(RAW, 'wc', 'wd_cities.json')
if os.path.exists(cf):
    for k, v in json.load(open(cf, encoding='utf-8')).items():
        CITY[k] = v
# cities the Wikidata search didn't settle, placed by hand (lon, lat)
for k_, v_ in {'Ba|Fiji': [177.67, -17.53], 'Kuwait City|Kuwait': [47.98, 29.37], 'Saint Paul|United States': [-93.09, 44.95],
               'San Fernando|Trinidad and Tobago': [-61.47, 10.28], 'San José|Jamaica': [-84.09, 9.93],   # San José, Costa Rica (2019 Gold Cup)
               'San-Pédro|Ivory Coast': [-6.64, 4.75], 'Santa Cruz|Bolivia': [-63.18, -17.78], 'Victoria|Canada': [-123.37, 48.43]}.items():
    CITY.setdefault(k_, v_)
# host cities that Wikidata lists as an edition's location stand in where the city lookup found nothing
for (day_, h_, a_), (c, co) in city.items():
    yr = (N0 + datetime.timedelta(days=day_)).year
    for k in QK.values():
        for yy in (yr, yr - 1):
            if (k, yy, c) in PLACEPT and f'{c}|{co}' not in CITY:
                CITY[f'{c}|{co}'] = PLACEPT[(k, yy, c)]


# Wikidata names some editions for the year they were due rather than played (Euro 2020 in 2021, AFCON 2021 in
# 2022): a label year that begins no edition belongs to the edition begun the next year
STARTS = collections.defaultdict(set)
for c in COMPS:
    tids = {NA['tours'].index(t) for t in c[2] if t in NA['tours']}
    last = None
    for g in sorted((g for g in NA['games'] if g[5] in tids), key=lambda g: g[0]):
        if last is None or g[0] - last > 120:
            STARTS[c[0]].add((N0 + datetime.timedelta(days=g[0])).year)
        last = g[0]
for (k, y) in list(by_ed):
    if y not in STARTS[k] and y + 1 in STARTS[k]:
        for i in by_ed.pop((k, y)):
            if i not in by_ed[(k, y + 1)]:
                by_ed[(k, y + 1)].append(i)
            venues[i]['eds'].discard((k, y))
            venues[i]['eds'].add((k, y + 1))


def km(a, b):
    import math
    x = math.radians(b[0] - a[0]) * math.cos(math.radians((a[1] + b[1]) / 2))
    return 6371 * math.hypot(x, math.radians(b[1] - a[1]))


def venues_for(k, y, c, co):
    if (k, y, c) in CITY_FIX:
        return [i for i in by_ed[(k, y)] if venues[i]['nm'] in CITY_FIX[(k, y, c)]]
    n = norm(c)
    hit = [i for i in by_ed[(k, y)] if any(norm(x) == n for x in venues[i]['wd'])]
    if not hit:
        hit = [i for i in by_ed[(k, y)] if any(n in norm(x) or norm(x) in n for x in venues[i]['wd']) or n in norm(venues[i]['nm'])]
    if not hit and f'{c}|{co}' in CITY:
        # Wikidata files the ground under a district: take the edition's grounds within 25 km of the city
        hit = [i for i in by_ed[(k, y)] if km(CITY[f'{c}|{co}'], venues[i]['ll']) < 25]
    return hit


def advancer_tree(rows, champ, R):
    """World Cup: fixed depth R from the final, as before (byes and replays)."""
    def winner(r):
        if r[3] != r[4]:
            return r[1] if r[3] > r[4] else r[2]
        return r[1] if r[5] == 1 else r[2] if r[5] == 2 else None
    def prev(team, before):
        for i in range(before - 1, -1, -1):
            if team in (rows[i][1], rows[i][2]):
                return i
        return None
    def node(i, depth):
        r = rows[i]
        tie = [i]
        p = prev(r[1], i)
        if p is not None and {rows[p][1], rows[p][2]} == {r[1], r[2]} and winner(rows[p]) is None:
            tie.insert(0, p)
        kids = []
        if depth > 1:
            for t in (r[1], r[2]):
                q = prev(t, tie[0])
                kids.append(node(q, depth - 1) if q is not None and winner(rows[q]) == t else {'bye': t})
        return {'g': tie, 'w': winner(r), 'k': kids}
    return node(len(rows) - 1, R)


def found_tree(rows, champ):
    """Other tournaments: grow the bracket back from the final while the rounds look like knockout rounds."""
    def games_of(t, before):
        return [i for i in range(before) if t in (rows[i][1], rows[i][2])]
    def tie_at(i):
        """the tie ending with game i: earlier games of the same pair (two legs, a replay, a play-off) join it
        when each is within ten days of the next, neither team played anyone else in between, and both were past
        their group games"""
        tie, pair = [i], {rows[i][1], rows[i][2]}
        for j in range(i - 1, -1, -1):
            q = rows[j]
            if rows[tie[0]][0] - q[0] > 10:
                break
            if {q[1], q[2]} == pair:
                if any(0 < len(games_of(x, j)) < NG for x in pair):   # a group game, not a first leg
                    break
                tie.insert(0, j)
            elif pair & {q[1], q[2]}:
                break
        return tie
    cnt = collections.Counter(x for r in rows for x in (r[1], r[2]))
    NG = min(cnt.values()) if min(cnt.values()) > 1 else 0
    # no three teams that all played each other: no group stage at all
    adj = collections.defaultdict(set)
    for r in rows:
        adj[r[1]].add(r[2]); adj[r[2]].add(r[1])
    if not any(adj[a] & adj[b] for a in adj for b in adj[a]):
        NG = 0
    last = len(rows) - 1
    root = {'g': tie_at(last), 'w': champ, 'k': [], 'p': {rows[last][1], rows[last][2]}}
    if champ not in root['p']:
        return None, 0, None
    level, depth, used = [root], 1, set(root['g'])
    third = None
    while depth < 6:
        nxt, ok = [], True
        for n in level:
            for t in sorted(n['p'], key=lambda t: rows[n['g'][-1]][1] != t):
                gs = [i for i in games_of(t, n['g'][0]) if i not in used]
                if not gs:
                    ok = False; DBG[0] and print('  no earlier game', t); break
                tie = tie_at(gs[-1])
                pair = {rows[tie[-1]][1], rows[tie[-1]][2]}
                other = (pair - {t}).pop() if len(pair) == 2 else None
                later = [i for i in range(tie[-1] + 1, len(rows)) if other in (rows[i][1], rows[i][2])]
                if other is None or any(i in used for i in tie) or len(later) > (1 if depth == 1 else 0):
                    ok = False; DBG[0] and print('  tie/later', depth, t, other, tie, len(later)); break
                # a team's first NG games are its group games (NG: the fewest games any team played)
                if any(0 < len(games_of(x, tie[0])) < NG for x in (t, other)):   # 0 earlier games: seeded straight in
                    ok = False; DBG[0] and print('  group', depth, t, other, NG, [len(games_of(x, tie[0])) for x in (t, other)]); break
                nxt.append({'g': tie, 'w': t, 'k': [], 'p': pair, 'par': n})
            if not ok:
                break
        if not ok or not nxt:
            break
        cand = set(i for x in nxt for i in x['g'])
        # a third-place game: the two semi-final losers, after the semi-finals
        th = None
        if depth == 1:
            losers = {(x['p'] - {x['w']}).pop() for x in nxt}
            for i in range(len(rows)):
                if {rows[i][1], rows[i][2]} == losers and i > max(cand) and i not in used:
                    th = i
        left = [i for i in range(len(rows)) if i not in used and i not in cand and i != th]
        first = min(rows[i][0] for i in cand)
        if left and max(rows[i][0] for i in left) >= first:
            DBG[0] and print('  left after', depth); break
        if len(cand) < 2 * len(level) or len(cand) > 4 * len(level):
            break
        for x in nxt:
            x['par']['k'].append(x)
        used |= cand
        if depth == 1:
            third = th
            if th is not None:
                used.add(th)
        level = nxt
        depth += 1
    def clean(n):
        return {'g': n['g'], 'w': n['w'], 'k': [clean(k) for k in n['k']]}
    return clean(root), depth, third


DEBUG = os.environ.get('TDEBUG')
DBG = [False]


out = []
for k, name, tnames, _ in COMPS:
    tids = {NA['tours'].index(t) for t in tnames if t in NA['tours']}
    gs = sorted([g for g in NA['games'] if g[5] in tids], key=lambda g: g[0])
    eds, last = [], None
    for g in gs:
        if last is None or g[0] - last > 120:
            eds.append([])
        eds[-1].append(g)
        last = g[0]
    champs = {(c[0], c[1], c[5]): c for c in NA['champs'] if c[0] in tids}
    ends = {c[5] for c in champs.values()}
    # a run with no champion (an early round played months before the rest) joins the next run within 400 days
    for i in range(len(eds) - 2, -1, -1):
        if eds[i][-1][0] not in ends and eds[i + 1][0][0] - eds[i][-1][0] < 400:
            eds[i] = eds[i] + eds.pop(i + 1)
    E, seen = [], collections.Counter()
    for eg in eds:
        y = (N0 + datetime.timedelta(days=eg[0][0])).year
        ch = next((c for c in champs.values() if c[5] == eg[-1][0]), None)
        rows, ctry = [], collections.Counter()
        for g in eg:
            c, co = city.get((g[0], g[1], g[2]), ('', ''))
            ctry[co] += 1
            vs = venues_for(k, y, c, co) if c else []
            rows.append([g[0], g[1], g[2], g[3], g[4], g[12] if len(g) > 12 else 0, c, vs, g[10], g[11], co])
        third = None
        if ch is None or ch[4] or (k, y) in NOBRACKET:
            bracket, R = None, 0
        elif k == 'wc':
            R = ROUNDS[y]
            bracket = advancer_tree(rows, ch[2], R) if R else None
        else:
            DBG[0] = DEBUG == f'{k}{y}'   # TDEBUG=ca2007 prints why the bracket stops where it does
            bracket, R, third = found_tree(rows, ch[2])
            R = R if bracket else 0
        if k == 'wc' and R >= 2:
            sf = [rows[n['g'][-1]] for n in bracket['k'] if 'g' in n]
            def wn(r):
                return r[1] if r[3] > r[4] else r[2] if r[4] > r[3] else (r[1] if r[5] == 1 else r[2])
            losers = {x for r in sf for x in (r[1], r[2]) if x != wn(r)}
            third = next((i for i in range(len(rows) - 2, -1, -1) if {rows[i][1], rows[i][2]} == losers), None)
        hosts = [c for c, n in ctry.most_common() if c and n >= max(3, len(rows) // 8)]
        host = HOST.get((k, y)) or WCHOST.get(y) if (k, y) in HOST or (k == 'wc' and y in WCHOST) else ' and '.join(hosts[:3]) or (ctry.most_common(1)[0][0] if ctry else '')
        seen[y] += 1
        eid, lab = (str(y), LABEL.get((k, y), str(y))) if seen[y] == 1 else (f'{y}-{seen[y]}', f'{y} ({host})')
        E.append({'y': y, 'id': eid, 'lab': lab, 'host': host, 'champ': ch[2] if ch else None, 'rr': bool(ch and ch[4]), 'R': R,
                  'rounds': [RNAME[d] for d in range(R, 0, -1)], 'games': rows, 'bracket': bracket, 'third': third,
                  'venues': by_ed[(k, y)]})
    out.append({'k': k, 'name': name, 'eds': E})
    print(k, len(E), 'editions', 'brackets', sum(1 for e in E if e['R']), [(e['id'], e['R']) for e in E if k != 'wc'], 'no champion', [e['id'] for e in E if not e['champ']])

# games with no ground get their city's point
need = collections.Counter()
for c in out:
    for e in c['eds']:
        for r in e['games']:
            if not r[7]:
                need[(r[6], r[10])] += 1
cities = []
cix = {}
for (c, co), n in sorted(need.items()):
    key = c + '|' + co
    if key in CITY:
        cix[key] = len(cities)
        cities.append([c, co] + CITY[key])
for c in out:
    for e in c['eds']:
        for r in e['games']:
            r.append(cix.get(r[6] + '|' + r[10], -1) if not r[7] else -1)
for v in venues:
    v['nm'] = SHOW.get(v['nm'], v['nm'])
    v['wd'] = sorted(v['wd'])
    v['eds'] = sorted(v['eds'])
gcity = collections.defaultdict(collections.Counter)
for c in out:
    for e in c['eds']:
        for r in e['games']:
            for vv in r[7]:
                gcity[vv][r[6]] += 1
for i, v in enumerate(venues):
    v['city'] = gcity[i].most_common(1)[0][0] if gcity[i] else (v['wd'] or [''])[0]
    v.pop('wd')
json.dump({'venues': venues, 'cities': cities, 'comps': out}, open('tournaments.json', 'w', encoding='utf-8'),
          ensure_ascii=False, separators=(',', ':'))
miss = {k: n for k, n in need.items() if k[0] + '|' + k[1] not in CITY}
print('games with no ground', sum(need.values()), 'cities', len(need), '| still unplaced', sum(miss.values()))
json.dump(sorted([list(k) for k in need]), open(os.path.join(RAW, 'wc', 'need_cities.json'), 'w', encoding='utf-8'), ensure_ascii=False)
