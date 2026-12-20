"""Strict historical replay and live checks. No gold labels enter policies()."""
from collections import Counter, defaultdict
from hashlib import sha256
import csv
import json
from statistics import median
from data import OUT, SPLITS, read, fresh
from live import CASES, TRAPS, CHALLENGE
from policy import policies
from kaynak_arama.evidence.config import load_config
from pathlib import Path


def sid(name):
    return sha256(name.encode()).hexdigest()


# Demo labels include acceptable complete fragments, ignoring Markdown markers.
DEMO = ['does not send telemetry']*3 + ['does not send telemetry, search queries'] + [
    'All daily archive backups are encrypted']*2 + ['PostgreSQL', 'was released in March 2026'] + [
    'telemetry, search queries, or document snippets']*2 + ['90 days']*2 + [
    'AES-256-GCM', 'March 2026', 'March 2026', 'Ankara laboratory',
    'PostgreSQL', 'Deniz Kaya', '2021', 'Poyraz']


def main():
    corpus, pairs, keys, prior = read()
    texts = {sid(k): v for k,v in corpus.items()}
    root = Path(load_config('.kaynak-arama/config.json')['archive_root'])
    texts.update({sid(p.name): p.read_bytes().decode() for p in root.glob('*.md')})
    records = []
    for group in SPLITS:
        for row in prior[group]:
            assert bool(row['absence']) == (group != 'extra')
            records.append((group, row, keys[row['id']]))
    if not all((OUT / name).exists() for name in ('live.jsonl', 'challenge.jsonl')):
        raise ValueError('Run live.py and live.py --challenge first')
    live = list(map(json.loads, (OUT / 'live.jsonl').read_text().splitlines()))
    expected = [('fresh', i, q) for i,q in fresh(pairs, keys)]
    expected += [('demo', str(i), q) for i,(_,_,q) in enumerate(CASES, 1)]
    expected += [('traps', str(i), q) for i,q in enumerate(TRAPS, 1)]
    assert [(r['group'],r['id'],r['queries']['original']) for r in live] == expected
    for r in live:
        records.append((r['group'],r,r['id'] if r['group']=='fresh' else None))
    print('extra search median seconds', median(r['extra_seconds'] for r in live if r['extra_seconds']))
    challenge = list(map(json.loads, (OUT / 'challenge.jsonl').read_text().splitlines()))
    assert [r['queries']['original'] for r in challenge] == CHALLENGE
    records.extend(('challenge', r, None) for r in challenge)
    delta = []
    counts = defaultdict(lambda: defaultdict(Counter))
    changes = []
    for group, row, key in records:
        question = row['queries']['original']
        if key:
            assert question in [' '.join(q['question'].split()) for d,q in pairs[key].values()]
            refs = {d['source_id']: q['answers'] for d,q in pairs[key].values()}
        for kind in ('positive','absence'):
            if not row.get(kind):
                continue
            absent = kind == 'absence' or group in ('traps', 'challenge') or (group == 'demo' and int(row['id'])>20)
            selections = policies(row['queries'], row[kind], texts)
            base = selections['preserve']
            if base != selections['month']:
                delta.append([group, row['id'], absent, (base or {}).get('text'),
                              (selections['month'] or {}).get('text')])
            for name, c in selections.items():
                assert not base or c == base or (name in ('combined', 'month') and c is None)
                bucket = counts[group + ('-' if absent else '+')][name]
                bucket['total'] += 1
                if not c:
                    bucket['abstain'] += 1
                    continue
                assert texts[c['source_id']][c['start']:c['end']] == c['text']
                if absent:
                    hit = False
                elif key:
                    hit = any(a['answer_start']==c['start'] and a['text']==c['text']
                              for a in refs.get(c['source_id'], []))
                else:
                    i = int(row['id']) - 1
                    hit = c['source_id']==sid(CASES[i][1]) and DEMO[i] in c['text'].replace('**','')
                bucket['hit' if hit else 'other'] += 1
                if not base and name == 'free':
                    changes.append(dict(group=group, id=row['id'], absent=absent, query=question,
                                        translation=row['queries'].get('english'), answer=c['text'],
                                        reference=[a['text'] for v in refs.values() for a in v] if key and not absent else [],
                                        exact=hit, agreed=bool(selections['agreed']), typed=bool(selections['typed']), sentence=bool(selections['sentence']),
                                        context=texts[c['source_id']][max(0,c['start']-175):c['end']+175]))
    for group, n, width in [('transfer', 8, 3), ('paired', 8, 2), ('dates', 6, 2)]:
        extra = list(map(json.loads, (OUT / f'{group}.jsonl').read_text().splitlines()))
        assert [(r['note'],r['case']) for r in extra] == [(i,j) for i in range(n) for j in range(width)]
        for row in extra:
            if row['answers']['preserve'] != row['answers']['month']:
                delta.append([group, str(row['note']) + '/' + str(row['case']), bool(row['case']),
                              row['answers']['preserve'], row['answers']['month']])
            for method, answer in row['answers'].items():
                bucket = counts[group + ('-' if row['case'] else '+')][method]
                bucket['total'] += 1
                bucket['abstain' if answer is None else 'hit' if row['hits'][method] else 'other'] += 1
    for split, pair in {'final':(39,1),'extra':(31,None),'stress':(20,14)}.items():
        assert counts[split+'+']['preserve']['hit']==pair[0]
        if pair[1] is not None:
            assert counts[split+'-']['preserve']['other']==pair[1]
    assert sum(m['preserve']['total'] for m in counts.values()) == 648
    for group, methods in counts.items():
        assert set(methods) == {'preserve', 'free', 'agreed', 'typed', 'sentence', 'combined', 'month'}
        print(group, *(f"{k}={c['hit']}/{c['other']}/{c['abstain']}" for k,c in methods.items()))
    with (OUT/'results.csv').open('w', newline='', encoding='utf8') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(['split','condition','method','total','hit','other','abstain'])
        for label, methods in counts.items():
            for method, bucket in methods.items():
                assert bucket['total'] == bucket['hit'] + bucket['other'] + bucket['abstain']
                writer.writerow([label[:-1], 'absent' if label.endswith('-') else 'positive',
                                 method, bucket['total'], bucket['hit'], bucket['other'], bucket['abstain']])
    for filename, value in [('counts',counts),('changes',changes),('delta',delta)]:
        (OUT / (filename+'.json')).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n')


if __name__ == '__main__':
    main()
