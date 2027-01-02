"""Authorized canvas inputs. Pixels remain ephemeral and never enter a design or a trace."""
import base64
import io
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import media_local
from orchard_language import tr


def _b64(data):
    return base64.b64encode(data).decode('ascii')


def prepare(data):
    try:
        if sys.platform != 'darwin':
            from PIL import Image, ImageOps
            with Image.open(io.BytesIO(data), formats=('PNG','JPEG')) as image:
                if image.width * image.height > 32_000_000:
                    raise ValueError
                image.thumbnail((1024, 1024))
                stream = io.BytesIO()
                ImageOps.exif_transpose(image).convert('RGB').save(stream, format='JPEG', quality=87)
                return dict(encoded=_b64(stream.getvalue()), width=image.width, height=image.height)
        # Use the same system image converter and MLX pixel layout as the gallery.
        with tempfile.TemporaryDirectory(prefix='orchard-canvas-') as tmp:
            src = Path(tmp)/('source.png' if data.startswith(b'\x89PNG') else 'source.jpg')
            thumb, grid = Path(tmp)/'small.png', Path(tmp)/'grid.png'
            src.write_bytes(data)
            def convert(source, dest, *resize):
                subprocess.run(['/usr/bin/sips', *resize, '-s','format','png',str(source),'--out',str(dest)],
                               check=True, timeout=12, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if dest.stat().st_size > 4*1024**2:
                    raise ValueError
                return dest.read_bytes()
            small = convert(src, thumb, '-Z', '640')
            w,h = struct.unpack_from('>II', small, 16)
            if not (0 < w <= 640 and 0 < h <= 640):
                raise ValueError
            dims = [str(max(32, round(n/32)*32)) for n in (h,w)]
            pixels = media_local.generated_picture(convert(thumb, grid, '-z', *dims))
            if not pixels:
                raise ValueError
            return dict(encoded=_b64(small), mlx=pixels, width=w, height=h)
    except (ValueError, OSError, struct.error, subprocess.SubprocessError, OverflowError):
        raise ValueError(tr('Não consegui preparar a imagem. Usa um PNG ou JPEG válido e mais pequeno.',
                            'Could not prepare the image. Use a smaller, valid PNG or JPEG.')) from None


def for_model(pic, model, catalog):
    if getattr(catalog, 'vision', False) or model.startswith('ollama:'):
        return [pic['encoded']]
    if model in ('4','9') and 'mlx' in pic:
        return pic['mlx']
    raise ValueError(tr('Este agente precisa de um modelo com visão para interpretar a imagem.',
                        'This agent needs a vision model to interpret the image.'))
