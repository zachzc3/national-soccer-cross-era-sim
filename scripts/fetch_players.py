"""National-team players from Wikidata, for the alternate-borders XIs.

python -I -X utf8 scripts/fetch_players.py      -> raw/players/teams.json, raw/players/players.json

Each nation in nations.json is matched to its English Wikipedia "<name> national football team" article and that
article's Wikidata item (Russia also takes the Soviet Union and CIS teams, Serbia takes Serbia and Montenegro).
Then one SPARQL query per batch of team items lists every player with a member-of-sports-team (P54) statement for
the team: caps (P1350) and goals (P1351) qualifiers, start and end years, positions (P413), birthplace country
(P19/P17) and date of birth. Wikidata is CC0.
"""
import json, os, sys, time, urllib.parse, urllib.request

UA = {'User-Agent': 'cross-era-sim-builder/1.0 (static site data build)'}
OUT = 'raw/players'
os.makedirs(OUT, exist_ok=True)


def get(url, tries=5):
    for k in range(tries):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120))
        except Exception as e:
            print('retry', k + 1, e, file=sys.stderr, flush=True)
            time.sleep(5 * (k + 1))
    raise SystemExit('gave up: ' + url[:120])


def wp(**kw):
    kw.update(format='json', formatversion=2)
    return get('https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode(kw))


def sparql(q):
    return get('https://query.wikidata.org/sparql?' + urllib.parse.urlencode({'query': q, 'format': 'json'}))['results']['bindings']


TITLE = {'German DR': 'East Germany', 'Vietnam Republic': 'South Vietnam', 'Yemen DPR': 'South Yemen',
         'Taiwan': 'Chinese Taipei', 'Congo': 'Congo', 'Georgia': 'Georgia', 'Bonaire': 'Bonaire', 'Saint Martin': 'Saint Martin'}
EXTRA = {'Russia': ['Soviet Union', 'CIS'], 'Serbia': ['Serbia and Montenegro']}

names = json.load(open('nations.json', encoding='utf-8'))['names']
want = []   # (title, nation index)
for i, n in enumerate(names):
    want.append((TITLE.get(n, n) + ' national football team', i))
    for x in EXTRA.get(n, []):
        want.append((x + ' national football team', i))

qid = {}   # team item -> nation index
for k in range(0, len(want), 25):
    part = want[k:k + 25]
    r = wp(action='query', titles='|'.join(t for t, _ in part), redirects=1, prop='pageprops', ppprop='wikibase_item')['query']
    back = {}
    for m in r.get('normalized', []) + r.get('redirects', []):
        back[m['to']] = m['from']
    got = {}
    for pg in r.get('pages', []):
        it = pg.get('pageprops', {}).get('wikibase_item')
        if not it:
            continue
        t = pg['title']
        got[t] = it
        while t in back:
            t = back[t]
            got[t] = it
    for t, i in part:
        if t in got:
            qid[got[t]] = i
        else:
            print('no team item:', t, file=sys.stderr)
    time.sleep(1)
print('team items', len(qid), 'of', len(want), flush=True)

# each team's country, so birthplaces can be matched to a nation
items = list(qid)
country = {}
for k in range(0, len(items), 50):
    r = get('https://www.wikidata.org/w/api.php?' + urllib.parse.urlencode({'action': 'wbgetentities', 'ids': '|'.join(items[k:k + 50]), 'props': 'claims', 'format': 'json'}))
    for q, e in r.get('entities', {}).items():
        for p in ('P1532', 'P17'):
            cs = e.get('claims', {}).get(p, [])
            if cs and cs[0]['mainsnak'].get('datavalue'):
                country[q] = cs[0]['mainsnak']['datavalue']['value']['id']
                break
    time.sleep(1)
json.dump({'team': qid, 'country': country}, open(f'{OUT}/teams.json', 'w', encoding='utf-8'))

Q = """SELECT ?p ?pL ?team ?caps ?goals ?start ?end ?dob (GROUP_CONCAT(DISTINCT STRAFTER(STR(?pos), "entity/"); separator=",") AS ?poss)
  (SAMPLE(STRAFTER(STR(?bc), "entity/")) AS ?bcs) WHERE {
  VALUES ?team { %s }
  ?p p:P54 ?st. ?st ps:P54 ?team.
  OPTIONAL{?st pq:P1350 ?caps} OPTIONAL{?st pq:P1351 ?goals} OPTIONAL{?st pq:P580 ?start} OPTIONAL{?st pq:P582 ?end}
  OPTIONAL{?p wdt:P413 ?pos} OPTIONAL{?p wdt:P19/wdt:P17 ?bc} OPTIONAL{?p wdt:P569 ?dob}
  OPTIONAL{?p rdfs:label ?pL FILTER(lang(?pL)='en')}
} GROUP BY ?p ?pL ?team ?caps ?goals ?start ?end ?dob"""
rows = []
for k in range(0, len(items), 8):
    part = items[k:k + 8]
    b = sparql(Q % ' '.join('wd:' + x for x in part))
    for x in b:
        v = {kk: vv['value'] for kk, vv in x.items()}
        rows.append([v['p'].rsplit('/', 1)[1], v.get('pL', ''), v['team'].rsplit('/', 1)[1], v.get('caps'), v.get('goals'),
                     (v.get('start') or '')[:4], (v.get('end') or '')[:4], (v.get('dob') or '')[:4], v.get('poss', ''), v.get('bcs', '')])
    print('teams', k + len(part), 'of', len(items), 'rows', len(rows), flush=True)
    time.sleep(2)
json.dump(rows, open(f'{OUT}/players.json', 'w', encoding='utf-8'), ensure_ascii=False)

# position labels
pos = sorted({p for r in rows for p in r[8].split(',') if p})
lab = {}
for k in range(0, len(pos), 50):
    r = get('https://www.wikidata.org/w/api.php?' + urllib.parse.urlencode({'action': 'wbgetentities', 'ids': '|'.join(pos[k:k + 50]), 'props': 'labels', 'languages': 'en', 'format': 'json'}))
    for q, e in r.get('entities', {}).items():
        lab[q] = e.get('labels', {}).get('en', {}).get('value', '')
    time.sleep(1)
json.dump(lab, open(f'{OUT}/positions.json', 'w', encoding='utf-8'), ensure_ascii=False)
print('players rows', len(rows), 'positions', len(lab))
