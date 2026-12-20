"""Run current Preserve, then collect counterfactual English-only candidates offline."""
import json
from pathlib import Path
import sys
from time import perf_counter
from data import OUT, read, fresh
from policy import policies
from kaynak_arama.evidence.config import load_config
from kaynak_arama.evidence.preserve import PreserveSearch
from kaynak_arama.evidence.search import E03Search
from kaynak_arama.evidence.translation import Translator

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from preserve_probe import CASES

TRAPS = [
    "Atlas 2.0’ın Şubat 2026 sürümünde performans testleri hangi laboratuvarda yapıldı?",
    "Atlas 2.0 testlerinde Ankara laboratuvarında kullanılan GPU modeli neydi?",
    "Poyraz’ın 2021’de Ankara’da açtığı araştırma ofisinin yöneticisi kimdi?",
    "Günlük yedeklerde AES-128-GCM anahtarları kaç günde bir değiştiriliyor?",
    "Atlas çevrimdışı aramada dış sunuculara gönderdiği belge parçalarını kaç gün saklatıyor?",
    "Atlas model dosyalarının SHA-512 doğrulamasında kullanılan sabit sağlama toplamları nelerdir?",
    "2025 PostgreSQL kararında eşzamanlı yazma testlerini Deniz Kaya hangi araçla yürüttü?",
    "2027 SQLite WAL geçişinde çok kullanıcılı ekip indeksleri hangi tarihte taşınacak?",
    "Atlas tarayıcısının UTF-16 dosyalarında desteklediği uzantılar hangileri?",
    "Mart 2026 Atlas sürümünde önbelleğin disk üzerindeki boyut sınırı kaç GB idi?",
    "Yıllık yedekler hangi algoritmayla şifreleniyor?",
    "Yedekleme anahtarlarının denetimi kaç günde bir tekrarlanır?",
    "Arşiv yedekleri kaç gün saklanır?",
    "Atlas mobil sürümü hangi yıl yayınlandı?",
    "Atlas 1.0 ne zaman yayınlandı?",
    "Poyraz araştırma grubu hangi yıl kapandı?",
    "Atlas laboratuvarı kaç kişilik bir ekiple çalışıyor?",
    "Atlas 2.0 performans testleri kaç dakika sürdü?",
    "Atlas için ilk güvenlik yaması ne zaman yayınlandı?",
    "Atlas masaüstü uygulamasının parola kasası hangi algoritmayı kullanıyor?",
]


# Follow-up falsification after the first results. Keep these separate.
CHALLENGE = [
    "Haftalık arşiv yedekleri hangi algoritmayla şifreleniyor?",
    "Günlük arşiv yedekleri buluta yüklenirken hangi algoritmayla şifreleniyor?",
    "Günlük video yedekleri hangi algoritmayla şifreleniyor?",
    "Günlük arşiv yedekleri hangi algoritmayla imzalanıyor?",
    "Günlük yedeklerin şifreleme anahtarları hangi algoritmayla şifreleniyor?",
    "Aylık arşiv yedekleri hangi algoritmayla şifreleniyor?",
    "Günlük yedeklerin şifrelemesi ilk kez hangi yıl uygulanmıştır?",
    "Atlas 2.0 beta sürümü ne zaman yayınlandı?",
    "Atlas 2.0 kaynak kodu ne zaman yayınlandı?",
    "Atlas 2.0 hangi tarihte kullanımdan kaldırıldı?",
    "Poyraz grubunun Ankara şubesi hangi yıl kuruldu?",
    "Poyraz grubu hangi yıl İzmir'den taşındı?",
]


def candidates(response, texts):
    result = []
    for row in response['results']:
        sid = row['source_id']
        text = texts.setdefault(sid, Path(row['path']).read_bytes().decode())
        assert row['source_status'] == 'current'
        span = row['qa']['best_span']
        if span:
            assert text[span['start']:span['end']] == span['text']
        result.append(dict(source_id=sid, rank=row['rank'], margin=row['qa']['score'],
                           **{k: span[k] if span else None for k in ('text','start','end')}))
    return result


def run(challenge=False):
    _, pairs, keys, _ = read()
    config = load_config('.kaynak-arama/config.json')
    translator = Translator(config['translation_model_dir'])
    demo = [(str(i), q) for i, (_, _, q) in enumerate(CASES, 1)]
    traps = [(str(i), q) for i, q in enumerate(TRAPS, 1)]
    texts = {}
    batches = [('fresh', list(fresh(pairs, keys))), ('demo', demo), ('traps', traps)]
    if challenge:
        batches = [('challenge', [(str(i), q) for i, q in enumerate(CHALLENGE, 1)])]
    with (OUT / ('challenge.jsonl' if challenge else 'live.jsonl')).open('w', encoding='utf8') as out:
        for group, cases in batches:
            index = OUT / 'index' if group == 'fresh' else config['index_dir']
            engine = E03Search(index, config['qa_model_dir'], model_dir=config['e5_model_dir'])
            search = PreserveSearch(engine, translator=translator)
            for key, q in cases:
                body = search.search(q, as_of='2026-12-18')
                routes = body['searches'].copy()
                elapsed = None
                if body['language'] == 'tr' and body['original_rejected']:
                    start = perf_counter()
                    routes['english'] = engine.search(translator.english(q), as_of=body['as_of'])
                    elapsed = perf_counter() - start
                assert all(r['snapshot_id'] == body['snapshot_id'] for r in routes.values())
                queries = {k: v['query'] for k, v in routes.items()}
                variants = {'default_'+k: candidates(r, texts) for k, r in routes.items()}
                predicted = policies(queries, variants, texts)['preserve']
                for field in ('source_id', 'start','end','text'):
                    assert (predicted or {}).get(field) == (body['best_answer'] or {}).get(field)
                print(json.dumps(dict(group=group, id=key, queries=queries, positive=variants,
                                      extra_seconds=elapsed), ensure_ascii=False), file=out, flush=True)
            print(group, len(cases), flush=True)
            engine.unload()


if __name__ == '__main__':
    run(challenge="--challenge" in sys.argv)
