"""Coordinates of host cities whose games have no ground from Wikidata: they place those games on the map, and
let build_tournaments.py match a city to grounds that Wikidata files under a district (Allianz Arena is in
Schwabing-Freimann, not Munich).

python -I scripts/fetch_cities.py raw     (reads raw/wc/need_cities.json from build_tournaments.py) -> raw/wc/wd_cities.json

Uses the Wikidata API (CC0): wbsearchentities for each city's English name, then wbgetentities for the hits'
coordinates (P625) and country (P17). The first hit in the right country with coordinates wins.
Run build_tournaments.py again afterwards.
"""
import json, os, sys, time, urllib.parse, urllib.request

RAW = sys.argv[1]
UA = 'cross-era-sim-builder/1.0 (static site data build)'
API = 'https://www.wikidata.org/w/api.php?'
# results.csv country -> Wikidata country labels it may be filed under today
COUNTRY = {'England': ['United Kingdom'], 'Scotland': ['United Kingdom'], 'Wales': ['United Kingdom'],
           'Northern Ireland': ['United Kingdom'], 'DR Congo': ['Democratic Republic of the Congo'], 'Zaïre': ['Democratic Republic of the Congo'],
           'Congo': ['Republic of the Congo'], 'China PR': ["People's Republic of China"], 'China': ["People's Republic of China"],
           'Czechoslovakia': ['Czech Republic', 'Slovakia'], 'Yugoslavia': ['Serbia', 'Croatia', 'Bosnia and Herzegovina', 'Slovenia', 'North Macedonia', 'Montenegro'],
           'Soviet Union': ['Russia', 'Ukraine', 'Georgia', 'Belarus'], 'German DR': ['Germany'], 'West Germany': ['Germany'],
           'Gambia': ['The Gambia'], 'Bahamas': ['The Bahamas'], 'Netherlands': ['Kingdom of the Netherlands', 'Netherlands'],
           'United States': ['United States of America', 'United States'], 'Denmark': ['Kingdom of Denmark', 'Denmark'],
           'Ivory Coast': ["Côte d'Ivoire", 'Ivory Coast'], 'Hong Kong': ["People's Republic of China", 'Hong Kong'],
           'Taiwan': ['Taiwan', 'Republic of China'], 'Palestine': ['State of Palestine', 'Palestine'], 'Israel': ['Israel', 'State of Palestine'],
           'Swaziland': ['Eswatini'], 'Burma': ['Myanmar'], 'Ceylon': ['Sri Lanka'], 'Dahomey': ['Benin'],
           'Upper Volta': ['Burkina Faso'], 'Tahiti': ['France', 'French Polynesia'], 'New Caledonia': ['France', 'New Caledonia'], 'United Arab Republic': ['Egypt'], 'Rhodesia': ['Zimbabwe'], 'Ethiopia': ['Ethiopia', 'Eritrea'], 'Sudan': ['Sudan', 'South Sudan']}


def get(params):
    url = API + urllib.parse.urlencode(dict(params, format='json'))
    for attempt in range(4):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60))
        except Exception as e:
            print('retry', attempt + 1, type(e).__name__, getattr(e, 'code', ''), params.get('action'))
            time.sleep(5 * (attempt + 1))
    return {}


need = json.load(open(os.path.join(RAW, 'wc', 'need_cities.json'), encoding='utf-8'))
outf = os.path.join(RAW, 'wc', 'wd_cities.json')
out = json.load(open(outf, encoding='utf-8')) if os.path.exists(outf) else {}
todo = [(c, co) for c, co in need if c and f'{c}|{co}' not in out]
hits = {}
for n, (c, co) in enumerate(todo):
    r = get({'action': 'wbsearchentities', 'search': c, 'language': 'en', 'type': 'item', 'limit': 8})
    hits[(c, co)] = [x['id'] for x in r.get('search', [])]
    time.sleep(1.2)
    if n % 25 == 0:
        print('searched', n, 'of', len(todo), flush=True)
ents, labels = {}, {}
qids = sorted({q for v in hits.values() for q in v})
for k in range(0, len(qids), 50):
    ents.update(get({'action': 'wbgetentities', 'ids': '|'.join(qids[k:k + 50]), 'props': 'claims'}).get('entities', {}))
    time.sleep(0.5)


def claim(e, p):
    vals = []
    for x in (e.get('claims') or {}).get(p, []):
        v = x.get('mainsnak', {}).get('datavalue', {}).get('value')
        if v:
            vals.append(v)
    return vals


cqs = sorted({v['id'] for e in ents.values() for v in claim(e, 'P17')})
for k in range(0, len(cqs), 50):
    r = get({'action': 'wbgetentities', 'ids': '|'.join(cqs[k:k + 50]), 'props': 'labels', 'languages': 'en'})
    for q, e in r.get('entities', {}).items():
        labels[q] = e.get('labels', {}).get('en', {}).get('value', '')
    time.sleep(0.5)
for (c, co), qs in hits.items():
    want = set(COUNTRY.get(co, [co]))
    for q in qs:
        e = ents.get(q, {})
        cs = {labels.get(v['id'], '') for v in claim(e, 'P17')}
        ll = claim(e, 'P625')
        if ll and cs & want:
            out[f'{c}|{co}'] = [round(ll[0]['longitude'], 4), round(ll[0]['latitude'], 4)]
            break
json.dump(out, open(outf, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print('placed', len(out), '| missing:', [f'{c}|{co}' for c, co in todo if f'{c}|{co}' not in out])
