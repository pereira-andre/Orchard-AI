"""Modelos locais do Orchard. O cliente só pode escolher um identificador conhecido."""
from orchard_language import tr
from pathlib import Path
import mlx_catalog

SUPPORT = Path.home() / "Library/Application Support"
BASE = SUPPORT / "Orchard Works/Pilotagem/v4"
EXTRA = SUPPORT / "Orchard AI/Models"


def originals():
    return {
        "4": dict(label="Qwen3.5 4B", detail=tr("Original · Respostas rápidas", 'Original · Quick replies')),
        "9": dict(label="Qwen3.5 9B", detail=tr("Original · Mais detalhe", 'Original · More detail')),
        "4-heretic": dict(label="Qwen3.5 4B Heretic", detail=tr("McG-221 · Menos restrições", 'McG-221 · Fewer restrictions')),
        "9-abliterated": dict(label="Qwen3.5 9B Abliterated", detail=tr("lukey03 · Menos restrições", 'lukey03 · Fewer restrictions')),
    }


CATALOG = originals()
PATHS = {
    "4": BASE / "qwen4",
    "9": BASE / "qwen9",
    "4-heretic": EXTRA / "4-heretic",
    "9-abliterated": EXTRA / "9-abliterated",
}


def refresh_mlx():
    """Atualizar só a secção adicional, sem tocar nos modelos de origem ou no Ollama."""
    found = mlx_catalog.discover(EXTRA)
    for key in tuple(CATALOG):
        if key.startswith("mlx:") and key[4:] not in found:
            CATALOG.pop(key)
            PATHS.pop(key, None)
    for name, item in found.items():
        CATALOG["mlx:" + name] = item
        PATHS["mlx:" + name] = EXTRA / name


def installed(model):
    if not isinstance(model, str):
        return False
    if model.startswith("mlx:"):
        # O motor e o ensaio MLX arrancam em processos novos, só com o identificador.
        name = model[4:]
        item = mlx_catalog.inspect_model(EXTRA, name)
        if not item:
            return False
        if model not in CATALOG:
            CATALOG[model] = item
            PATHS[model] = EXTRA / name
        return PATHS.get(model) == EXTRA / name
    root = PATHS.get(model)
    if root is None:
        return False
    files = ("config.json", "tokenizer.json", "tokenizer_config.json",
             "chat_template.jinja", "model.safetensors.index.json")
    weights = ("model-00001-of-00002.safetensors", "model-00002-of-00002.safetensors") if model == "9" else ("model.safetensors",)
    try:
        return all((root / name).is_file() and (root / name).stat().st_size > 0
                   for name in files + weights)
    except OSError:
        return False


def available():
    return [model for model in CATALOG if installed(model)]
