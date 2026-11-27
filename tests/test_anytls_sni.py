"""Round-trip AnyTLS through a running converter using a self-contained subscription."""
import base64
import os
import unittest
from urllib.parse import urlencode
from urllib.request import urlopen

import yaml


class AnyTLSSNITest(unittest.TestCase):
    def convert(self, target):
        proxies = []
        for name in ('jp08', 'jp09', 'plain'):
            node = dict(type='anytls', name=name, server='shared.example', port=443,
                        password='fixture')
            if name != 'plain':
                node['sni'] = name + '.example'
            proxies.append(node)
        source = yaml.safe_dump({'proxies': proxies})
        data_url = 'data:text/plain;base64,' + base64.b64encode(source.encode()).decode()
        query = urlencode({'target': target, 'url': data_url, 'list': 'true', 'emoji': 'false'})
        backend = os.getenv('SUBCONVERTER_URL', 'http://127.0.0.1:25500')
        with urlopen(backend + '/sub?' + query, timeout=20) as response:
            return response.read().decode()

    def test_clash_sni(self):
        nodes = yaml.safe_load(self.convert('clash'))['proxies']
        self.assertEqual({n['name']: n.get('sni') for n in nodes},
                         {'jp08': 'jp08.example', 'jp09': 'jp09.example', 'plain': None})

    def test_loon_sni(self):
        lines = self.convert('loon').splitlines()
        for name in ('jp08', 'jp09', 'plain'):
            line, = [s for s in lines if s.partition('=')[0].strip() == name]
            options = [s.strip() for s in line.split(',') if s.strip().startswith('sni=')]
            self.assertEqual(options, [] if name == 'plain' else ['sni=' + name + '.example'])


if __name__ == '__main__':
    unittest.main()
