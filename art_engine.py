"""Geração local opcional com Draw Things. O pedido nunca entra na linha de comandos."""
import base64
import os
from orchard_language import english, tr
from pathlib import Path
import re
import signal
import stat
import struct
import subprocess
import tempfile
import time

ROOT = Path.home() / "Library/Application Support/Orchard AI/Art"
MODEL = "dreamshaper_v8_q6p_q8p.ckpt"
WEIGHTS = (MODEL, "dreamshaper_v8_clip_vit_l14_f16.ckpt", "vae_ft_mse_840000_f16.ckpt")
SHAPES = {"square": (512, 512), "portrait": (448, 640), "landscape": (640, 448)}
def styles():
    return {
        "Natural": "",
        tr("Fotografia", 'Photography'): "photograph, natural lighting, realistic detail",
        tr("Aguarela", 'Watercolor'): "watercolor painting, delicate brush strokes, textured paper",
        tr("Ilustração", 'Illustration'): "editorial illustration, simplified shapes, harmonious colors",
        tr("Esboço", 'Sketch'): "pencil sketch, fine graphite lines, white paper",
        tr("Animação", 'Animation'): "hand-drawn animation still, cel shading, clean outlines",
        tr("Arte pixel", 'Pixel art'): "pixel art, crisp pixels, limited color palette, retro 16-bit",
    }

STYLES = styles()
INVALID = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ud800-\udfff]")
TIMEOUT = 360


def _check_cancel(cancel):
    if cancel.is_set():
        raise InterruptedError(tr("Geração de imagem interrompida.", 'Image generation stopped.'))


def _run(args, work, cancel, timeout):
    _check_cancel(cancel)
    # Não herdar chaves, preferências de serviços remotos ou diretórios de modelos.
    env = dict(PATH="/usr/bin:/bin", LANG="en_US.UTF-8", HOME=str(work), TMPDIR=str(work) + "/")
    end = time.monotonic() + timeout
    with subprocess.Popen(args, cwd=work, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          start_new_session=True) as proc:
        try:
            while proc.poll() is None:
                _check_cancel(cancel)
                if time.monotonic() >= end:
                    raise ValueError(tr("A geração de imagem excedeu o tempo limite.", 'Image generation timed out.'))
                cancel.wait(0.1)
            _check_cancel(cancel)
            if proc.returncode:
                raise ValueError(tr("Não foi possível gerar a imagem neste Mac. Verifica o motor e os modelos locais.", 'Could not generate an image on this Mac. Check the local engine and models.'))
        finally:
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()


def _read(path, limit):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 0 < info.st_size <= limit:
            raise ValueError(tr("A imagem gerada é inválida ou demasiado grande.", 'The generated image is invalid or too large.'))
        data = stream.read(limit + 1)
        if len(data) != info.st_size:
            raise ValueError(tr("A imagem gerada foi alterada durante a leitura.", 'The generated image changed while being read.'))
        return data


class Generator:
    def __init__(self, root=ROOT):
        self.root = Path(os.path.abspath(root))
        self.cli = self.root / "draw-things-cli"
        self.models = self.root / "Models"

    def support(self):
        try:
            available = (self.root.resolve(strict=True) == self.root and not self.models.is_symlink()
                         and os.access(self.cli, os.X_OK)
                         and all(p.is_file() and not p.is_symlink() and p.stat().st_size
                                 and os.access(p, os.R_OK)
                                 for p in (self.cli, *(self.models / f for f in WEIGHTS))))
        except (OSError, RuntimeError):
            available = False
        return dict(available=available, styles=list(styles()))

    def create(self, text, style, shape, cancel):
        _check_cancel(cancel)
        if not isinstance(text, str) or not text.strip() or len(text) > 1200 or INVALID.search(text):
            raise ValueError(tr("Descreve a imagem em 1 a 1200 caracteres.", 'Describe the image in 1 to 1,200 characters.'))
        if not isinstance(style, str) or style not in styles() or not isinstance(shape, str) or shape not in SHAPES:
            raise ValueError(tr("Escolhe um estilo e um formato disponíveis.", 'Choose an available style and format.'))
        if not self.support()["available"]:
            raise ValueError(tr("O motor de imagem local e os três modelos DreamShaper têm de estar instalados.", 'Install the local image engine and all three DreamShaper models first.'))
        width, height = SHAPES[shape]
        prompt = ", ".join(filter(None, (styles()[style], text.strip())))
        try:
            with tempfile.TemporaryDirectory(prefix="orchard-art-") as tmp:
                work = Path(tmp).resolve()
                description = work / "descricao.txt"
                image = work / "imagem.png"
                thumb = work / "miniatura.jpg"
                description.write_text(prompt, encoding="utf-8")
                _run([self.cli, "generate", "--models-dir", self.models, "--model", MODEL,
                      "--offline", "--local", "--no-download-missing", "--disable-preview",
                      "--prompt-file", description, "--steps", "16", "--width", str(width),
                      "--height", str(height), "--output", image], work, cancel, TIMEOUT)
                png = _read(image, 4 * 1024**2)
                if not png.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + struct.pack(">II", width, height)):
                    raise ValueError(tr("O motor devolveu uma imagem com formato ou dimensões inesperadas.", 'The engine returned an unexpected image format or size.'))
                _run(["/usr/bin/sips", "-s", "format", "jpeg", "-Z", "180", image, "--out", thumb],
                     work, cancel, 20)
                jpg = _read(thumb, 256 * 1024)
                if not jpg.startswith(b"\xff\xd8") or not jpg.endswith(b"\xff\xd9"):
                    raise ValueError(tr("A miniatura da imagem é inválida.", 'Invalid image thumbnail.'))
                _check_cancel(cancel)
                return dict(image=base64.b64encode(png).decode("ascii"),
                            thumb=base64.b64encode(jpg).decode("ascii"), width=width, height=height)
        except InterruptedError:
            raise
        except OSError:
            raise ValueError(tr("Não consegui usar o motor de imagem local. Verifica a instalação e o espaço livre.", 'Could not use the local image engine. Check the installation and available disk space.')) from None
