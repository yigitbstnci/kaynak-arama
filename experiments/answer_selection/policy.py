"""Post-rejection experiments only. No gold data or source names used."""
from math import log2
import re


def winner(candidates):
    accepted = (r for r in candidates if r['margin'] > 0)
    return min(accepted, key=lambda r: (2*log2(r['rank']) - r['margin'],
               r['source_id'], r['start'], r['end']), default=None)


def policies(queries, routes, texts):
    original = routes['default_original']
    english = routes.get('default_english', [])
    base = winner(original)
    translated = winner(english)
    preserve = (translated or base) if base else None
    q = queries['original'].lower()
    polar = re.search(r'\b(m[ıiuü](?:d[ıiuü]r)?)\s*\??$', q)
    agreed = (translated and translated['rank'] == 1 and
              translated['source_id'] == min(original, key=lambda c: c['rank'])['source_id'])
    cautious = translated if agreed and translated['margin'] >= 2 and not polar else None
    typed = None
    if cautious:
        nums = set(re.findall(r'\d+', q))
        source_nums = set(re.findall(r'\d+', texts[cautious['source_id']]))
        trans_nums = set(re.findall(r'\d+', queries['english']))
        specific = re.search(r'\b(kaç\w*|ne zaman|hangi (?:yıl\w*|tarih\w*|algoritma\w*))\b', q)
        if (specific and nums == trans_nums and nums <= source_nums
                and re.search(r'\d', cautious['text'])):
            typed = cautious
    sentence = typed if typed and supported(queries['english'], typed, texts[typed['source_id']]) else None
    combined = preserve or sentence
    month = combined
    if month and month_conflict(q, texts[month['source_id']]):
        month = None
    if combined and not anchors_match(q, texts[combined['source_id']]):
        combined = None
    return {'preserve': preserve, 'free': preserve or translated,
            'agreed': preserve or cautious, 'typed': preserve or typed, 'sentence': preserve or sentence, 'combined': combined, 'month': month}


# Exploratory veto added after challenge. Strict lexical containment, not entailment.
FUNCTION = set("what which when how many much year date algorithm the a an of with did does do was were is are in at on to by for".split())


def supported(query, candidate, text):
    def terms(value):
        return set(re.findall(r"[^\W_]+", value.casefold())) - FUNCTION
    left = max(text.rfind(mark, 0, candidate['start']) for mark in ('\n', '. ', '? ', '! '))
    right = re.search(r'\n|[.?!](?:\s|$)', text[candidate['end']:])
    end = candidate['end'] + right.start() if right else len(text)
    needed = terms(query)
    return len(needed) >= 2 and needed <= terms(text[left+1:end])


MONTHS = list(zip(
    'ocak şubat mart nisan mayıs haziran temmuz ağustos eylül ekim kasım aralık'.split(),
    'january february march april may june july august september october november december'.split(),
))


def anchors_match(query, text):
    """Ablation: a missing explicit year/month/number vetoes the entire candidate."""
    def tokens(value):
        return set(re.findall(r'[^\W_]+', value.lower().replace('i\u0307', 'i')))
    q, d = tokens(query), tokens(text)
    if not set(re.findall(r'\d+', query)) <= set(re.findall(r'\d+', text)):
        return False
    return all(not q.intersection(pair) or d.intersection(pair) for pair in MONTHS)


def month_conflict(query, text):
    """Only a single explicit Turkish month vs one different, explicit source month."""
    def months(value, source=False):
        tokens = set(re.findall(r'[^\W_]+', value.lower().replace('i\u0307', 'i')))
        result = {i for i,(tr,en) in enumerate(MONTHS,1)
                  if tr in tokens or (source and en in tokens and en != 'may')}
        if source:
            # English 'may' is ambiguous. Do not reject on an ambiguous month.
            if 'may' in tokens:
                return set()
            result.update(int(m) for m in re.findall(r'\b[0-9]{4}-(0[1-9]|1[0-2])-[0-9]{2}\b', value))
        return result
    asked, stated = months(query), months(text, True)
    return len(asked) == len(stated) == 1 and asked != stated
