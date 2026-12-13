"""Club spells of internationals at the 324 clubs of the club site, for rating players in the alternate-borders XIs.

python -I -X utf8 scripts/fetch_player_clubs.py [path to the club site's clubs.json]
    (default ../soccer-cross-era-sim/clubs.json; after fetch_players.py)
    -> raw/players/clubitems.json (club id -> Wikidata item), raw/players/clubspells.json, raw/players/nothuman.json

Each club's Wikidata item comes from its English Wikipedia article (likely titles first, checked to be an association
football club, then a search). One SPARQL query per batch of clubs lists every player with a spell there (P54 with
start and end), looked up for the national-team players in batches. A last set of queries lists the "players" of the national teams
who are not humans (fictional footballers such as Roy Race), so they can be dropped.
"""
import json, os, re, sys, time, urllib.parse, urllib.request

UA = {'User-Agent': 'cross-era-sim-builder/1.0 (static site data build)'}
OUT = 'raw/players'
CLUBS = sys.argv[1] if len(sys.argv) > 1 else '../soccer-cross-era-sim/clubs.json'


def get(url, tries=6):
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


def wd(**kw):
    kw.update(format='json')
    return get('https://www.wikidata.org/w/api.php?' + urllib.parse.urlencode(kw))


def sparql(q, tries=6):
    """POST, since a batch of player items makes the query too long for a URL"""
    data = urllib.parse.urlencode({'query': q, 'format': 'json'}).encode()
    for k in range(tries):
        try:
            req = urllib.request.Request('https://query.wikidata.org/sparql', data=data, headers=dict(UA, **{'Content-Type': 'application/x-www-form-urlencoded'}))
            return json.load(urllib.request.urlopen(req, timeout=120))['results']['bindings']
        except Exception as e:
            print('retry', k + 1, e, file=sys.stderr, flush=True)
            time.sleep(5 * (k + 1))
    raise SystemExit('gave up on a SPARQL query')


COUNTRY = {'eng': 'England', 'esp': 'Spain', 'ita': 'Italy', 'fra': 'France', 'ger': 'Germany'}
SUFFIX = {'eng': [' F.C.', ' A.F.C.'], 'esp': [' CF', ' FC', 'CD '], 'ita': [' FC', ' Calcio', 'AC ', 'US ', 'SS '], 'fra': [' FC', 'FC ', 'AS ', 'Olympique '], 'ger': [' FC', 'FC ', 'VfB ', 'SV ', 'TSV ']}
FOOTBALL_CLUB = {'Q476028', 'Q103229495', 'Q15944511', 'Q1194951'}   # association football club and kin

C = json.load(open(CLUBS, encoding='utf-8'))
crests = {}
cp = os.path.join(os.path.dirname(CLUBS), 'crests.json')
if os.path.exists(cp):
    crests = {k: v['article'] for k, v in json.load(open(cp, encoding='utf-8')).items()}

PATH = f'{OUT}/clubitems.json'
item = json.load(open(PATH, encoding='utf-8')) if os.path.exists(PATH) else {}
todo = [t for t in C['teams'] if t['id'] not in item]
cand = {}
for t in todo:
    nm = t['nm']
    v = [crests[t['id']]] if t['id'] in crests else []
    v += [nm] + [nm + s if s.startswith(' ') else s + nm for s in SUFFIX[t['lg']]]
    cand[t['id']] = v
titles = sorted({x for v in cand.values() for x in v})
got = {}
for k in range(0, len(titles), 25):
    part = titles[k:k + 25]
    r = wp(action='query', titles='|'.join(part), redirects=1, prop='pageprops', ppprop='wikibase_item')['query']
    back = {}
    for m in r.get('normalized', []) + r.get('redirects', []):
        back[m['to']] = m['from']
    for pg in r.get('pages', []):
        it = pg.get('pageprops', {}).get('wikibase_item')
        if it:
            tt = pg['title']
            got[tt] = it
            while tt in back:
                tt = back[tt]
                got[tt] = it
    time.sleep(1)
# keep the first candidate whose item is a football club
qs = sorted(set(got.values()))
isclub = set()
for k in range(0, len(qs), 50):
    r = wd(action='wbgetentities', ids='|'.join(qs[k:k + 50]), props='claims')
    for q, e in r.get('entities', {}).items():
        p31 = {c['mainsnak'].get('datavalue', {}).get('value', {}).get('id') for c in e.get('claims', {}).get('P31', [])}
        if p31 & FOOTBALL_CLUB:
            isclub.add(q)
    time.sleep(1)
for i, v in cand.items():
    for x in v:
        if got.get(x) in isclub:
            item[i] = got[x]
            break
miss = [t for t in todo if t['id'] not in item]
print('by title', len(todo) - len(miss), 'of', len(todo), flush=True)
for t in miss:
    r = wp(action='query', list='search', srsearch=f"{t['nm']} football club {COUNTRY[t['lg']]}", srlimit=3)
    for h in r.get('query', {}).get('search', []):
        pp = wp(action='query', titles=h['title'], redirects=1, prop='pageprops', ppprop='wikibase_item')['query'].get('pages', [{}])[0]
        it = pp.get('pageprops', {}).get('wikibase_item')
        if it:
            e = wd(action='wbgetentities', ids=it, props='claims')['entities'][it]
            p31 = {c['mainsnak'].get('datavalue', {}).get('value', {}).get('id') for c in e.get('claims', {}).get('P31', [])}
            if p31 & FOOTBALL_CLUB:
                item[t['id']] = it
                break
        time.sleep(2)
    time.sleep(3)
json.dump(item, open(PATH, 'w', encoding='utf-8'), indent=0)
print('club items', len(item), 'of', len(C['teams']), 'none:', [t['nm'] for t in C['teams'] if t['id'] not in item], flush=True)

# club spells, looked up for the internationals in batches (far quicker than asking each club for its internationals)
Q = """SELECT ?p ?club ?start ?end WHERE {
  VALUES ?p { %s } VALUES ?club { %s }
  ?p p:P54 ?st. ?st ps:P54 ?club. OPTIONAL{?st pq:P580 ?start} OPTIONAL{?st pq:P582 ?end}
}"""
inv = {}
for k, v in item.items():
    inv.setdefault(v, k)
clubs = ' '.join('wd:' + x for x in sorted(inv))
players = sorted({r[0] for r in json.load(open(f'{OUT}/players.json', encoding='utf-8'))})
spells = []
for k in range(0, len(players), 250):
    b = sparql(Q % (' '.join('wd:' + x for x in players[k:k + 250]), clubs))
    for x in b:
        spells.append([x['p']['value'].rsplit('/', 1)[1], inv[x['club']['value'].rsplit('/', 1)[1]],
                       x.get('start', {}).get('value', '')[:4], x.get('end', {}).get('value', '')[:4]])
    if k % 5000 == 0:
        print('players', k, 'of', len(players), 'spells', len(spells), flush=True)
    time.sleep(1)
json.dump(spells, open(f'{OUT}/clubspells.json', 'w', encoding='utf-8'))

T = json.load(open(f'{OUT}/teams.json', encoding='utf-8'))['team']
teams = sorted(T)
nh = set()
for k in range(0, len(teams), 30):
    b = sparql("""SELECT DISTINCT ?p WHERE { VALUES ?team { %s } ?p wdt:P54 ?team. FILTER NOT EXISTS { ?p wdt:P31 wd:Q5 } }""" % ' '.join('wd:' + x for x in teams[k:k + 30]))
    nh |= {x['p']['value'].rsplit('/', 1)[1] for x in b}
    time.sleep(2)
json.dump(sorted(nh), open(f'{OUT}/nothuman.json', 'w'))
print('spells', len(spells), 'not human', len(nh))
