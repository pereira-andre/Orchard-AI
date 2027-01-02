"""Capabilities of the bundled MLX definitions without installed weights."""
from types import SimpleNamespace
import unittest

import model_catalog
import model_manager


class NativeCapabilities(unittest.TestCase):
    def test_native_capabilities_survive_a_catalog_refresh(self):
        mlx = SimpleNamespace(CATALOG=model_catalog.originals(), PATHS={},
                              installed=lambda key: key == '4', refresh_mlx=lambda: None)
        catalog = model_manager.MacCatalog(mlx)
        mlx.CATALOG['mlx:custom'] = dict(label='Custom', textOnly=True)
        catalog.update({'local': dict(label='Local', capabilities=['completion'])})
        for key in ('4', '9', '4-heretic', '9-abliterated'):
            caps = catalog.CATALOG[key]['capabilities']
            self.assertTrue({'completion', 'tools', 'thinking'}.issubset(caps))
            self.assertEqual('vision' in caps, key in ('4', '9'))
        self.assertNotIn('capabilities', catalog.CATALOG['mlx:custom'])
        self.assertEqual(catalog.CATALOG['ollama:local']['capabilities'], ['completion'])
        self.assertEqual(catalog.available(), ['4', 'ollama:local'])
