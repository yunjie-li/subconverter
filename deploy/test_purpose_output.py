import unittest

from purpose_output import canonical_nodes, finalize_members, loon


class PurposeOutputTests(unittest.TestCase):
    def test_dedup_keeps_distinct_transport_and_group_names(self):
        nodes = [('[AI] JP', {'server': 'a'}), ('[MEDIA] JP', {'server': 'a'}),
                 ('[EMBY] JP', {'server': 'b'})]
        kept, aliases = canonical_nodes(nodes, {'JP'})
        self.assertEqual(list(kept), ['JP (2)', 'JP (3)'])
        self.assertEqual(aliases['[AI] JP'], aliases['[MEDIA] JP'])
        self.assertNotEqual(aliases['[AI] JP'], aliases['[EMBY] JP'])

    def test_skip_empty_automatic_tiers_keep_manual_option(self):
        groups = {'KR': ('fallback', ['REJECT']), 'JP': ('fallback', ['node', 'REJECT']),
                  'Asia': ('fallback', ['KR', 'JP']), 'Manual': ('select', ['Asia', 'KR'])}
        self.assertEqual(finalize_members(groups, {}), {'KR': ['REJECT'], 'JP': ['node'],
                         'Asia': ['JP'], 'Manual': ['Asia', 'KR']})

    def test_loon_preserves_non_proxy_sections(self):
        body = ('[Proxy]\n[DAILY] JP = spec1\n[MEDIA] JP = spec1\n[Proxy Group]\n'
                '日常自动 = fallback,[DAILY] JP,REJECT,url=https://example.org\n'
                '海外AI = select,AI自动\nAI自动 = fallback,[DAILY] JP\n'
                'WM_EMBY = select,[MEDIA] JP\n[Mitm]\nca-p12 = sample\n').encode()
        result = loon(body).decode()
        self.assertEqual(result.count(' = spec1'), 1)
        self.assertIn('日常自动 = fallback,JP,url=https://example.org', result)
        self.assertIn('WM_EMBY = select,JP', result)
        self.assertTrue(result.endswith('[Mitm]\nca-p12 = sample\n'))
