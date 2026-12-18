import unittest

from policy import policies, month_conflict, supported


class DecisionTests(unittest.TestCase):
    def decide(self, q='Ne zaman?', translated='When?', first='a', margin=3, original=-1):
        def candidate(sid, score):
            return dict(source_id=sid, text='2000', start=0, end=4, rank=1, margin=score)
        return policies(dict(original=q, english=translated),
                        dict(default_original=[candidate(first, original)],
                             default_english=[candidate('a', margin)]), {'a': '2000', 'b': '2000'})

    def test_positive_control(self):
        decisions = self.decide()
        self.assertIsNone(decisions['preserve'])
        self.assertEqual(decisions['typed']['text'], '2000')

    def test_guarded_variants(self):
        for args in [dict(q='Yapıldı mı?'), dict(first='b'), dict(margin=1)]:
            result = self.decide(**args)
            self.assertTrue(result['free'])
            self.assertIsNone(result['agreed'])
            self.assertIsNone(result['typed'])

    def test_missing_or_changed_numbers(self):
        for translated in ('In 2018 when?', 'When?', 'In 2019 when?'):
            self.assertIsNone(self.decide('2018 yılında ne zaman?', translated)['typed'])

    def test_do_not_replace_a_previous_answer(self):
        result = self.decide(first='b', original=3, margin=-2)
        self.assertTrue(all(r['source_id']=='b' for r in result.values()))


    def test_month_conflict(self):
        self.assertTrue(month_conflict('Şubat 2026', 'March 2026'))
        self.assertTrue(month_conflict('Şubat 2026', '2026-03-06'))
        self.assertFalse(month_conflict('Mart 2026', '2026-03-06'))
        self.assertFalse(month_conflict('Nisan', 'May 2026'))
        self.assertFalse(month_conflict('Ekim', 'February and July'))
        self.assertFalse(month_conflict('Mart', 'no date'))

    def test_different_sentence_cannot_supply_a_missing_constraint(self):
        source = 'The keys are stored. Daily backups are encrypted using AES-256.'
        span = {'start': source.index('AES'), 'end': source.index('AES') + 7}
        self.assertTrue(supported('What algorithm are daily backups encrypted with?', span, source))
        self.assertFalse(supported('What algorithm are daily keys encrypted with?', span, source))


if __name__ == '__main__':
    unittest.main()
