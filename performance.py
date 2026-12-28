"""Medições locais. Só a fila principal lê e escreve na base do utilizador."""
from orchard_language import tr
import json
import threading
import time

import benchmark_local

SCHEMA = """
CREATE TABLE IF NOT EXISTS model_tests(
    model TEXT PRIMARY KEY, version TEXT NOT NULL, result TEXT NOT NULL
);
"""


def _revision(item):
    return item.get('digest') or str(item.get('size', 0))


def _version(catalog, model):
    # Uma nova transferência pode manter o identificador da versão anterior.
    if model.startswith('lmx:') and hasattr(catalog, 'PATHS'):
        fingerprint = getattr(catalog, 'lmx_enabled', '')
        item = catalog.CATALOG[model]
        if not fingerprint or item.get('engine') != 'LocalMaxxer' or not item.get('digest'):
            return None
        return json.dumps([fingerprint, item['digest']])
    if hasattr(catalog, 'PATHS') and model.startswith('ollama:'):
        return _revision(catalog.CATALOG[model])
    if hasattr(catalog, 'PATHS'):
        root = catalog.PATHS.get(model)
        if not root:
            return None
        try:
            files = sorted(root.glob('*.safetensors')) + [root/'config.json']
            return str([(s.st_size, s.st_mtime_ns) for s in (f.stat() for f in files)])
        except OSError:
            return None
    return _revision(catalog.CATALOG[model])


def results(db, catalog, models):
    current = set(models)
    return {name: json.loads(data)
            for name, version, data in db.execute('SELECT model,version,result FROM model_tests')
            if name in current and version == _version(catalog, name)}


class Comparison:
    def __init__(self, req, models, catalog, inbox):
        if not (isinstance(models, list) and 1 <= len(models) <= 8
                and all(isinstance(m, str) and catalog.installed(m) for m in models)
                and len(set(models)) == len(models)):
            raise ValueError(tr('Escolhe entre um e oito modelos locais distintos.', 'Choose one to eight distinct local models.'))
        self.req, self.models = req, models
        self.versions = {m: _version(catalog, m) for m in models}
        self.desktop = getattr(catalog, 'direct_offline', False)
        self.mac_ollama = {m for m in models if not self.desktop and m.startswith('ollama:')}
        self.mac_lmx = {m for m in models if not self.desktop and m.startswith('lmx:')}
        self.lmx_fingerprint = getattr(catalog, 'lmx_enabled', '')
        if self.mac_lmx and (not hasattr(catalog, 'PATHS') or not all(self.versions[m] for m in self.mac_lmx)):
            raise ValueError(tr('Confirma o LocalMaxxer no gestor de modelos antes de testar.', 'Confirm LocalMaxxer in the model manager before testing.'))
        self.inventory = getattr(catalog, 'inventory', None)
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._run, args=(inbox,), daemon=True)

    def _run(self, inbox):
        done, errors = {}, {}
        try:
            for index, name in enumerate(self.models, 1):
                if self.stop.is_set():
                    break
                inbox.put(('testProgress', self, dict(model=name, index=index, total=len(self.models))))
                try:
                    if name in self.mac_lmx:
                        row = benchmark_local.measure(name, self.stop, lmx_fingerprint=self.lmx_fingerprint)
                    elif name in self.mac_ollama:
                        row = benchmark_local.measure(name.removeprefix('ollama:'), self.stop, desktop=True)
                    else:
                        row = benchmark_local.measure(name, self.stop, desktop=self.desktop)
                    if not self.stop.is_set():
                        done[name] = dict(row, measuredAt=int(time.time()))
                except ValueError as exc:
                    if not self.stop.is_set():
                        errors[name] = str(exc)[:280]
                except Exception:
                    errors[name] = tr('Não foi possível testar este modelo.', 'Could not test this model.')
            if self.mac_ollama.intersection(done):
                from orchard_ollama import client
                current = client.discover()
                for name in self.mac_ollama.intersection(done):
                    item = current.get(name.removeprefix('ollama:'))
                    if not item or self.versions[name] != _revision(item):
                        del done[name]
                        errors[name] = tr('O modelo mudou durante o teste. Atualiza a lista.', 'The model changed during the test. Refresh your list.')
            if done and self.inventory:
                # Outra aplicação pode substituir um modelo no Ollama durante a medição.
                try:
                    current = self.inventory()
                except Exception:
                    current = {}
                for name in list(done):
                    if name not in current or self.versions[name] != _revision(current[name]):
                        del done[name]
                        errors[name] = tr('Não consegui confirmar a versão do modelo. Atualiza a lista e repete o teste.', 'Could not verify the model version. Refresh your list and test again.')
        finally:
            inbox.put(('testComplete', self, done, errors))

    def save(self, db, catalog, done, errors):
        with db:
            for name, row in done.items():
                version = self.versions[name]
                if not version or not catalog.installed(name) or version != _version(catalog, name):
                    errors[name] = tr('O modelo mudou durante o teste. Volta a testar.', 'The model changed during the test. Test it again.')
                    continue
                db.execute('INSERT OR REPLACE INTO model_tests VALUES(?,?,?)',
                           (name, version, json.dumps(row, allow_nan=False)))
        return dict(performance=results(db, catalog, catalog.available()),
                    errors=errors, cancelled=self.stop.is_set())
