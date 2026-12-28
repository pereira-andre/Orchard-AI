"""Observações opcionais e limitadas dos agentes. Sem acesso à rede ou ao sistema de ficheiros."""
from dataclasses import dataclass
import re
import unicodedata

from orchard_language import tr
import files


MAX_PRICE = 99_999_999_999  # cêntimos
SAMPLE = 4096
EXCERPT = 320
# O texto do monitor já tem os espaços consecutivos reduzidos a um.
_AMOUNT = (r'(?:[0-9]{1,3}(?:[.][0-9]{3}){1,2}(?:,[0-9]{2})?'
           r'|[0-9]{1,3}(?: [0-9]{3}){1,2}(?:[,.][0-9]{2})?'
           r'|[0-9]{1,9}(?:[,.][0-9]{2})?)')
_MONEY = re.compile(
    r'(?<![\w.,+−-])(?:(?:€|EUR) ?(' + _AMOUNT + r')(?!\w|[.,][0-9])'
    r'|(' + _AMOUNT + r') ?(?:€|EUR)(?!\w))', re.IGNORECASE)
_PRIVATE = re.compile(
    r'\b(?:token|bearer|password|passwd|secret|senha|chave|palavra[ _-]?passe|'
    r'authorization|cookie|api[ _-]?key|credenciais|iban|nif)\b|'
    r'\S@\S|[a-zA-Z0-9_+/-]{40}|\b[0-9]{9,}\b', re.IGNORECASE)


@dataclass(frozen=True)
class Observation:
    marker: str
    sample: str | None
    truncated: bool


def euros(cents):
    return tr(f'{cents // 100},{cents % 100:02d} €', f'€{cents // 100}.{cents % 100:02d}')


def price(text, term):
    """Recusar preços duvidosos. Só comparar montantes com unidade em euros."""
    label = unicodedata.normalize('NFC', ' '.join(term.split())).casefold()
    seen = None
    for match in _MONEY.finditer(text):
        start = match.start()
        previous = text[max(0, start-80-len(label)):start]
        if label and label not in previous.casefold():
            continue
        # Não tomar o fim de um valor mal agrupado por um segundo preço.
        if match[2] and re.search(r'(?<!\w)[0-9]+ $', previous):
            return None
        raw = (match[1] or match[2]).replace(' ', '')
        decimal = len(raw) >= 4 and raw[-3] in ',.'
        major = (raw[:-3] if decimal else raw).replace('.', '')
        amount = int(major)*100 + (int(raw[-2:]) if decimal else 0)
        if seen is not None and seen != amount:
            return None
        seen = amount
    return seen


def observe(marker, text):
    """Só tarefas com autorização de excertos chegam aqui. Validar antes do corte."""
    text = unicodedata.normalize('NFC', text)
    if (files.HIDDEN.search(text.replace('\n', '').replace('\t', ''))
            or files.CREDENTIAL.search(text) or files.SENSITIVE.search(text.casefold()) or _PRIVATE.search(text)):
        return Observation(marker, None, False)
    if len(text) > SAMPLE:
        return Observation(marker, text[:SAMPLE//2] + ' … ' + text[-(SAMPLE//2-3):], True)
    return Observation(marker, text, False)


def compare(db, rid, reading):
    previous = db.execute('SELECT value,cropped FROM routine_samples WHERE rid=?', (rid,)).fetchone()
    if reading.sample is None:
        db.execute('DELETE FROM routine_samples WHERE rid=?', (rid,))
        return None, tr('Excertos omitidos por precaução.', 'Excerpts omitted for privacy.')
    db.execute('INSERT OR REPLACE INTO routine_samples VALUES(?,?,?)',
               (rid,reading.sample,int(reading.truncated)))
    if not previous or previous[0] == reading.sample:
        return None, ''
    # Destacar a primeira divergência com algum contexto. O custo é linear.
    old, new = previous[0], reading.sample
    start = 0
    while start < min(len(old),len(new)) and old[start] == new[start]:
        start += 1
    offset = max(0, start-75) if max(len(old),len(new)) > EXCERPT else 0
    def excerpt(text):
        left = min(offset,max(len(text)-EXCERPT,0))
        return text[left:left+EXCERPT]
    cropped = bool(previous[1] or reading.truncated or max(len(old),len(new)) > EXCERPT)
    return (excerpt(old),excerpt(new),int(cropped)), ''
