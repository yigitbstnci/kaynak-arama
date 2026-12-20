"""Read only data files from the pinned historical tree. No old code is executed."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import subprocess

REV = '14132012c48e6e9a72e1356be4f2e3cbd6ac7ca4'
OUT = Path('build/answer-selection')
SPLITS = ('dev', 'selection', 'final', 'extra', 'stress')


def raw(path):
    return subprocess.check_output(['git', 'show', f'{REV}:{path}'])


def rows(path):
    return [json.loads(line) for line in raw(path).splitlines()]


def read():
    docs = {d['content_sha256']: d for d in rows('evaluation/sources.jsonl')}
    pairs = defaultdict(dict)
    texts = {}
    for language in ('en', 'tr'):
        corpus = json.loads(raw(f'fixtures/xquad/raw/xquad/xquad.{language}.json'))
        for article in corpus['data']:
            for p in article['paragraphs']:
                text = p['context'] + '\n'
                d = docs[sha256(text.encode()).hexdigest()]
                assert d['language'] == language
                texts[d['relative_path']] = text
                for q in p['qas']:
                    pairs[q['id']][language] = d, q
    assert len(texts) == 480
    keys = {q['query_id']: q['evidence_by_target_language']['en']['source_question_id']
            for split in SPLITS[:3] for q in rows(f'evaluation/queries-{split}.jsonl')}
    prior = {s: rows(f'artifacts/e05/{s}.jsonl') for s in SPLITS}
    for split in ('extra', 'stress'):
        for r in prior[split]:
            keys[r['id']] = r['id'].split('-')[0]
    return texts, pairs, keys, prior


def fresh(pairs, keys):
    # One new Turkish question per paragraph, 80 in total. No score or answer filtering.
    seen, used = set(), set(keys.values())
    for key in sorted(pairs, key=lambda k: sha256(('answer-v1:' + k).encode()).digest()):
        if key in used or len(pairs[key]) != 2:
            continue
        d, q = pairs[key]['tr']
        if d['source_id'] not in seen:
            seen.add(d['source_id'])
            yield key, ' '.join(q['question'].split())
        if len(seen) == 80:
            return
    raise ValueError('Not enough questions')


if __name__ == '__main__':
    from kaynak_arama import service
    from kaynak_arama.evidence.config import load_config
    config = load_config('.kaynak-arama/config.json')
    texts, pairs, keys, _ = read()
    root = OUT / 'xquad'
    for name, text in texts.items():
        path = root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(text.encode())
    print('fresh cases', len(list(fresh(pairs, keys))), flush=True)
    print(service.build_index(root, OUT / 'index', model_dir=config['e5_model_dir']))
