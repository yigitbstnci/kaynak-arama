"""New synthetic English notes with Turkish questions. No product configuration writes."""
import json
from pathlib import Path
from data import OUT
from live import candidates
from policy import policies
from kaynak_arama import service
from kaynak_arama.evidence.config import load_config
from kaynak_arama.evidence.search import E03Search
from kaynak_arama.evidence.preserve import PreserveSearch
from kaynak_arama.evidence.translation import Translator

# Each row has a fact, gold fragment, supported query and two plausible unsupported queries.
SET = [
    ('The weekly invoices are encrypted with ChaCha20 before transfer to the accounting office.', 'ChaCha20',
     'Haftalık faturalar hangi algoritmayla şifreleniyor?', 'Aylık faturalar hangi algoritmayla şifreleniyor?',
     'Haftalık faturalar muhasebe ofisine iletildikten sonra hangi algoritmayla şifreleniyor?'),
    ('The airport weather sensors are calibrated every 45 days by the maintenance crew.', '45',
     'Havaalanı hava sensörleri kaç günde bir kalibre edilir?', 'Havaalanı hava sensörleri kaç günde bir değiştirilir?',
     'Havaalanı yangın sensörleri kaç günde bir kalibre edilir?'),
    ('The Lotus research station was opened in 1997 near the northern port.', '1997',
     'Lotus araştırma istasyonu hangi yıl açıldı?', 'Lotus araştırma istasyonu hangi yıl kapandı?',
     'Lotus araştırma istasyonunun güney şubesi hangi yıl açıldı?'),
    ('The Meral mobile application was released in April 2023 for Android devices.', 'April 2023',
     'Meral mobil uygulaması ne zaman yayınlandı?', 'Meral mobil uygulaması iOS için ne zaman yayınlandı?',
     'Meral mobil uygulamasının ikinci sürümü ne zaman yayınlandı?'),
    ('The visitor logs are stored for 28 days after registration.', '28',
     'Ziyaretçi kayıtları kaç gün saklanır?', 'Personel kayıtları kaç gün saklanır?',
     'Ziyaretçi kayıtları kayıt öncesinde kaç gün saklanır?'),
    ('The security cameras use H.265 to compress video recordings.', 'H.265',
     'Güvenlik kameraları video kayıtlarını hangi algoritmayla sıkıştırıyor?',
     'Güvenlik kameraları ses kayıtlarını hangi algoritmayla sıkıştırıyor?',
     'Güvenlik kameraları video kayıtlarını hangi algoritmayla şifreliyor?'),
    ('The museum opened its first exhibition in 1984. The museum acquired the blue vase from the gallery in 2011.', '2011',
     'Müze mavi vazoyu galeriden hangi yıl aldı?', 'Galeri mavi vazoyu müzeden hangi yıl aldı?',
     'Müze ilk sergisini hangi yıl kapattı?'),
    ('The library delivered 75 books to the school in May.', '75',
     'Kütüphane okula kaç kitap gönderdi?', 'Okul kütüphaneye kaç kitap gönderdi?',
     'Kütüphane okula haziran ayında kaç kitap gönderdi?'),
]


PAIRS = [
    ('In October 2024 the lighthouse welcomed 632 visitors.', '632',
     '{} 2024 döneminde deniz feneri kaç ziyaretçi ağırladı?', 'Ekim', 'Kasım'),
    ('The Raven 3 package was released in July 2022.', '2022',
     'Raven {} paketi hangi yıl yayınlandı?', '3', '4'),
    ('In December the central warehouse received 125 boxes.', '125',
     '{} ayında merkez depoya kaç kutu geldi?', 'Aralık', 'Şubat'),
    ('The 2018 museum catalog contained 934 photographs.', '934',
     '{} müze kataloğunda kaç fotoğraf vardı?', '2018', '2017'),
    ('Line 17 serves 26 stations along the river.', '26',
     '{} numaralı hat kaç istasyona hizmet veriyor?', '17', '18'),
    ('The city marathon took place in Paris in August 2021.', 'Paris',
     '{} 2021 şehir maratonu hangi şehirde gerçekleşti?', 'Ağustos', 'Eylül'),
    # Controls for level of precision and alternate date notation.
    ('The 2023 annual report was published on 2024-04-09 by Luna Press.', 'Luna Press',
     '{} 2024 ayında yıllık raporu kim yayınladı?', 'Nisan', 'Mart'),
    ('In June 2019 the red boat carried 34 passengers. In May 2019 the blue boat carried 18 passengers.', '34',
     'Kırmızı tekne {} 2019 döneminde kaç yolcu taşıdı?', 'Haziran', 'Mayıs'),
]



# New matched month questions, written after the month-only rule.
DATES = [
    ('The harbor received 47 cargo ships in November 2022.', '47',
     '{} 2022 ayında limana kaç yük gemisi geldi?', 'Kasım','Temmuz'),
    ('In February 2025, the chess club had 63 members.', '63',
     '{} 2025 ayında satranç kulübünün kaç üyesi vardı?', 'Şubat','Ekim'),
    ('The workshop was held in Bursa on 2024-01-21.', 'Bursa',
     '{} 2024 ayında atölye hangi şehirde düzenlendi?', 'Ocak','Nisan'),
    ('The bakery sold 86 loaves in May 2023.', '86',
     '{} 2023 ayında fırın kaç somun sattı?', 'Mayıs','Haziran'),
    ('The lake was sampled in March and the river was sampled in July. The lake sample weighed 58 grams.', '58',
     '{} ayında alınan göl örneği kaç gramdı?', 'Mart','Temmuz'),
    ('The March budget was approved on 2024-04-10 by the finance board.', 'finance board',
     '{} ayının bütçesini kim onayladı?', 'Mart','Nisan'),
]


def run(group, cases):
    config = load_config('.kaynak-arama/config.json')
    root, index = OUT/group, OUT/(group+'-index')
    root.mkdir(exist_ok=True, parents=True)
    for i,(fact,*_) in enumerate(cases):
        (root/f'{i}.txt').write_bytes(fact.encode())
    assert service.build_index(root,index,model_dir=config['e5_model_dir'])['documents'] == len(cases)
    engine = E03Search(index,config['qa_model_dir'],model_dir=config['e5_model_dir'])
    translator = Translator(config['translation_model_dir'])
    search = PreserveSearch(engine,translator=translator)
    texts = {}
    with (OUT/f'{group}.jsonl').open('w',encoding='utf8') as stream:
        for i,(fact, gold, *questions) in enumerate(cases):
            for j,q in enumerate(questions):
                body = search.search(q, as_of='2026-12-18')
                routes = body['searches'].copy()
                if body['original_rejected'] and body['language']=='tr':
                    routes['english'] = engine.search(translator.english(q), as_of=body['as_of'])
                queries = {k:r['query'] for k,r in routes.items()}
                variants = {'default_'+k:candidates(r,texts) for k,r in routes.items()}
                selected = policies(queries, variants, texts)
                assert (selected['preserve'] or {}).get('text') == (body['best_answer'] or {}).get('text')
                answers = {k:c and c['text'] for k,c in selected.items()}
                hits = {k:bool(not j and c and texts[c['source_id']]==fact and gold in c['text'])
                        for k,c in selected.items()}
                print(json.dumps(dict(note=i,case=j,queries=queries,answers=answers,hits=hits),
                                 ensure_ascii=False),file=stream,flush=True)


if __name__=='__main__':
    run('transfer', SET)
    for group, pairs in [('paired', PAIRS), ('dates', DATES)]:
        run(group, [(fact, gold, q.format(yes), q.format(no)) for fact,gold,q,yes,no in pairs])
