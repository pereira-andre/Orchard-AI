"""Pure data transforms for Agent Canvas. No project, model or persistent state."""
from decimal import Decimal, InvalidOperation
import json
import re
from typing import NamedTuple

import files
from orchard_language import tr


MAX_VALUE = 48_000
MAX_DESIGN = 256_000
REPORTS = {'first':('Primeiro valor','First value'),
           'unchanged':('Sem alterações','Unchanged'),
           'changed':('Alterado','Changed')}
SOURCES = {'number', 'decision', 'json', 'image'}
EXTERNAL = {'image', 'memory', 'compare', 'wait', 'database', 'library', 'notify', 'document'}
LABELS = {'number':('Número','Number'), 'decision':('Decisão','Decision'),
          'json':('JSON','JSON'), 'image':('Imagem','Image'), 'extract':('Extrair','Extract'),
          'memory':('Memória','Memory'), 'compare':('Comparar','Compare'),
          'wait':('Espera','Wait'), 'repeat':('Repetir','Repeat'), 'variable':('Variável','Variable'),
          'database':('Base de dados','Database'), 'library':('Biblioteca','Library'),
          'notify':('Notificação','Notification'), 'document':('Documento','Document'),
          'subcircuit':('Subcircuito','Subcircuit')}
FIELDS = {'number':{'value':250}, 'decision':{'value':5}, 'json':{'value':12000},
          'image':{'path':1024}, 'extract':{'path':250},
          'memory':{'key':64,'op':16}, 'compare':{'key':64,'op':16,'value':12000},
          'wait':{'mode':16,'seconds':3,'event':80},
          'repeat':{'limit':3,'op':16,'template':2000},
          'variable':{'op':16,'key':64,'template':2000},
          'database':{'op':16,'key':64,'table':64}, 'library':{'limit':2},
          'notify':{'title':80}, 'document':{'format':4,'name':80},
          'subcircuit':{'name':80,'design':MAX_DESIGN}}
DEFAULTS = {'decision':{'value':'true'}, 'memory':{'op':'remember'},
            'compare':{'op':'previous','key':'last'}, 'wait':{'mode':'timer','seconds':'1'},
            'repeat':{'limit':'10','op':'trim','template':'{{index}}. {{item}}'},
            'variable':{'op':'set','template':'{{input}}'}, 'database':{'op':'put'},
            'library':{'limit':'3'}, 'document':{'format':'md'}}
CHOICES = {'decision':('value', {'true','false'}), 'memory':('op', {'remember','exchange','recall'}),
           'compare':('op', {'previous','literal'}), 'wait':('mode', {'timer','event','alert'}),
           'repeat':('op', {'trim','upper','lower','template'}),
           'variable':('op', {'set','get','template'}), 'database':('op', {'put','get','list','delete'}),
           'document':('format', {'pdf','xlsx','md'})}
SINGLE = {'op','model','path','url','key','table','limit','seconds','mode','event','format','title','name'}


def _require(test, pt, en):
    if not test:
        raise ValueError(tr(pt,en))


def _limit(length):
    _require(length <= MAX_VALUE, 'O resultado excede 48 000 caracteres. Reduz a entrada ou divide o trabalho.',
             'The result exceeds 48,000 characters. Shorten the input or split the task.')


def _range(value, maximum):
    _require(re.fullmatch(r'[0-9]+', value) and 1 <= int(value) <= maximum,
             f'Usa um número inteiro entre 1 e {maximum}.', f'Use a whole number between 1 and {maximum}.')


class _Number(NamedTuple):
    # Retain exact JSON numeric tokens, including integers exceeding 53 bits.
    token: str


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def _reject(_):
    raise ValueError


def _json(text, *, design=False):
    """Reject ambiguous objects and escaped control characters before extraction."""
    def check(value, depth):
        if depth > 32:
            raise ValueError
        if isinstance(value, dict):
            for key, child in value.items():
                check(key, depth+1)
                check(child, depth+1)
        elif isinstance(value, list):
            for child in value:
                check(child, depth+1)
        elif isinstance(value, str) and (files.CONTROL.search(value)
                  or files.UNSAFE_CONTENT.search(value) or re.search(r'[\ud800-\udfff]', value)):
            raise ValueError
        elif isinstance(value, _Number) and len(value.token) > 250:
            raise ValueError
    try:
        # Coordinates in a saved design must remain ordinary int/float values.
        types = {} if design else dict(parse_int=_Number, parse_float=_Number)
        value = json.loads(text, object_pairs_hook=_unique, parse_constant=_reject, **types)
        check(value, 0)
        return value
    except (ValueError, RecursionError, OverflowError):
        raise ValueError(tr('JSON inválido. Confirma os campos, a profundidade e os nomes repetidos.',
                            'Invalid JSON. Check fields, nesting depth and duplicate keys.')) from None


def design(text):
    return _json(text, design=True)


def _dump(value):
    if isinstance(value, _Number):
        return value.token
    if isinstance(value, list):
        return '[' + ','.join(map(_dump, value)) + ']'
    if isinstance(value, dict):
        return '{' + ','.join(_dump(k) + ':' + _dump(v) for k,v in value.items()) + '}'
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def _value(value):
    if isinstance(value, str):
        return value, 'text'
    if isinstance(value, _Number):
        # Exponent notation is legal JSON. Bound it before decimal expansion.
        try:
            number = Decimal(value.token)
        except InvalidOperation:
            raise ValueError(tr('Número JSON inválido.', 'Invalid JSON number.')) from None
        _require(abs(number.as_tuple().exponent) <= 250 and number.adjusted() < 250,
                 'O número JSON é demasiado longo.', 'The JSON number is too long.')
        rendered = format(number, 'f')
        _require(len(rendered) <= 250, 'O número JSON é demasiado longo.', 'The JSON number is too long.')
        return rendered, 'number'
    return _dump(value), 'decision' if isinstance(value, bool) else 'json'


def _parts(path):
    key = path.strip()
    parts = re.sub(r'\[([0-9]+)\](?=\.|\[|$)', r'.\1', key)
    if key.startswith('['):
        parts = parts.removeprefix('.')
    parts = parts.split('.')
    _require(all(p and '[' not in p and ']' not in p for p in parts) and len(parts) <= 32,
             'Usa um caminho como produtos.0.preço.', 'Use a path such as products.0.price.')
    return parts


def extract(text, path):
    value = _json(text)
    for part in _parts(path):
        if isinstance(value, dict) and part in value:
            value = value[part]
        elif isinstance(value, list) and re.fullmatch(r'[0-9]+', part) and int(part) < len(value):
            value = value[int(part)]
        else:
            raise ValueError(tr('O campo ou índice não existe no JSON.', 'The JSON field or index does not exist.'))
    return _value(value)


def compact(text):
    return _dump(_json(text))


def _template(template, values=None, *, loop=False):
    """Single pass substitution. Only template literals are parsed, never the inserted data."""
    pieces, start, length = [], 0, 0
    for match in re.finditer(r'\{\{([^{}]+)\}\}', template):
        piece = template[start:match.start()]
        name = match[1].strip()
        _require('{{' not in piece and '}}' not in piece and 1 <= len(name) <= 64,
                 'Revê as referências entre chavetas.', 'Check references inside double braces.')
        if loop:
            _require(name in ('index','item'), 'Usa {{index}} ou {{item}}.', 'Use {{index}} or {{item}}.')
        if values is not None:
            _require(name in values,
                     f'Falta definir a variável «{name}» neste percurso.',
                     f'Define the variable “{name}” earlier on this path.')
            length += len(piece) + len(values[name])
            _limit(length)
            pieces.extend([piece, values[name]])
        start = match.end()
    tail = template[start:]
    _require('{{' not in tail and '}}' not in tail, 'Revê as referências entre chavetas.',
             'Check references inside double braces.')
    _limit(length + len(tail))
    return ''.join(pieces) + tail


class Value(NamedTuple):
    text: str
    kind: str = 'text'
    image: str = ''


def variable(cfg, source, variables):
    op, key = cfg['op'], cfg['key']
    if op == 'set':
        variables[key] = source
        return source
    if op == 'get':
        _require(key in variables, f'Falta definir a variável «{key}» neste percurso.',
                 f'Define the variable “{key}” earlier on this path.')
        return variables[key]
    context = {k:v.text for k,v in variables.items()}
    context['input'] = source.text
    return Value(_template(cfg['template'], context))


def repeat(cfg, text):
    array = text.lstrip().startswith('[')
    items = _json(text) if array else text.splitlines()
    _require(isinstance(items, list) and not any(isinstance(i, (dict,list)) for i in items),
             'Usa uma lista de linhas ou um array JSON de valores simples.',
             'Use a list of lines or a JSON array of simple values.')
    limit = int(cfg['limit'])
    _require(len(items) <= limit, f'A lista excede o limite de {limit} elementos. Revê o limite ou a lista.',
             f'The list exceeds the limit of {limit} items. Review the limit or the list.')
    operations = {'trim':str.strip, 'upper':str.upper, 'lower':str.lower}
    results, size = [], 2 if array else 0
    for i, item in enumerate(items, 1):
        content = _value(item)[0]
        if cfg['op'] == 'template':
            result = _template(cfg['template'], {'item':content, 'index':str(i)}, loop=True)
        else:
            result = operations[cfg['op']](content)
        rendered = _dump(result) if array else result
        size += len(rendered) + (1 if results else 0)
        _limit(size)
        results.append(rendered)
    return Value('[' + ','.join(results) + ']', 'json') if array else Value('\n'.join(results))


def compare(previous, text):
    """Describe the first difference in linear time, with bounded context for long lines."""
    if previous is None:
        return tr(*REPORTS['first'])
    if previous == text:
        return tr(*REPORTS['unchanged'])
    pos = next((i for i,(a,b) in enumerate(zip(previous,text)) if a != b), min(len(previous),len(text)))
    line = previous.count('\n', 0, pos) + 1
    column = pos - previous.rfind('\n', 0, pos)
    def excerpt(s):
        start, end = max(0, pos-120), min(len(s), pos+400)
        return ('…' if start else '') + json.dumps(s[start:end], ensure_ascii=False) + ('…' if end < len(s) else '')
    return '\n'.join([tr(*REPORTS['changed']),
                      tr(f'Linha {line}, coluna {column}', f'Line {line}, column {column}'),
                      '− ' + excerpt(previous), '+ ' + excerpt(text)])


def ready(kind, cfg):
    """Check execution settings on a private copy. Incomplete drafts remain editable."""
    for field in ('key','table','title','event','name'):
        if field in cfg:
            cfg[field] = cfg[field].strip()
            _require(not cfg[field] or cfg[field].isprintable(),
                     'Usa um nome visível numa só linha.', 'Use a visible name on one line.')
    op = cfg.get('op')
    if kind == 'json':
        compact(cfg['value'])
    elif kind == 'extract':
        _parts(cfg['path'])
    elif kind == 'repeat':
        _range(cfg['limit'], 100)
    elif kind == 'wait':
        _range(cfg['seconds'], 300)
        _require(cfg['mode'] != 'event' or cfg['event'], 'Dá um nome ao sinal.', 'Name the signal.')
    elif kind == 'library':
        _range(cfg['limit'], 10)
    elif kind == 'notify':
        _require(cfg['title'], 'Indica o título do aviso.', 'Enter a notification title.')
    elif kind == 'document':
        from mesa_delivery import _filename
        _filename(cfg['name'], cfg['format'])
    elif kind == 'database':
        _require(cfg['table'], 'Dá um nome à tabela.', 'Name the table.')
    elif kind == 'subcircuit':
        _require(cfg['design'], 'Escolhe um circuito guardado.', 'Choose a saved circuit.')
    if op == 'template':
        _require(cfg['template'].strip(), 'Escreve o modelo de texto.', 'Enter a text template.')
        _template(cfg['template'], loop=kind == 'repeat')
    if kind == 'memory' or (kind == 'compare' and op == 'previous') or (
            kind == 'database' and op != 'list') or (kind == 'variable' and op != 'template'):
        _require(cfg['key'], 'Indica uma chave.', 'Enter a key.')
        if kind == 'variable':
            _require(cfg['key'] != 'input' and not re.search(r'[{}]',cfg['key']),
                     'Usa um nome sem chavetas. O nome input está reservado.',
                     'Choose a name without braces. The name input is reserved.')
