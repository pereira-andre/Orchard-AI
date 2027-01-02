"""Circuitos da Mesa. O motor só trabalha em memória, sem ferramentas nem acesso a dados externos."""
import ast
from collections import deque
from decimal import Decimal
import json
import operator
import re
import unicodedata

from orchard_language import tr
import files
import monitor
import mesa_data as data


MAX_NODES = 32
MAX_EDGES = 64
MAX_VALUE = data.MAX_VALUE
MAX_DEPTH = 3
MAX_EXPANDED = 128
SOURCES = {'text', 'project', 'file', 'site'} | data.SOURCES
REVIEWERS = {'approval', 'supervisor'}
MODELS = {'agent', 'supervisor'}
EXTERNAL = {'project', 'file', 'site', 'agent'} | REVIEWERS | data.EXTERNAL
LABELS = {'text':('Texto', 'Text'), 'project':('Projeto', 'Project'), 'file':('Ficheiro', 'File'), 'site':('Site', 'Website'),
          'approval':('Aprovação', 'Approval'), 'supervisor':('Supervisor', 'Supervisor'),
          'agent':('Agente', 'Agent'), 'fn':('Função', 'Function'), 'code':('Código', 'Code'), 'condition':('Condição', 'Condition'),
          'merge':('Juntar', 'Merge'), 'output':('Resultado', 'Result'), **data.LABELS}
FIELDS = {'text':{'text':12000}, 'file':{'path':1024}, 'site':{'url':2048},
          'approval':{'question':500}, 'supervisor':{'role':2000, 'model':256, 'member':32},
          'agent':{'role':2000, 'model':256, 'member':32}, 'fn':{'op':16}, 'code':{'expr':2000},
          'condition':{'contains':250, 'op':16}, **data.FIELDS}
NUMERIC = {'gt':operator.gt, 'gte':operator.ge, 'lt':operator.lt, 'lte':operator.le}
CONDITIONS = {'contains', 'not_contains', 'equals', 'affirmed', *NUMERIC, *data.REPORTS}
FUNCTIONS = {
    'trim':str.strip, 'upper':str.upper, 'lower':str.lower,
    'sort':lambda s:'\n'.join(sorted(s.splitlines(), key=str.casefold)),
    'unique':lambda s:'\n'.join(dict.fromkeys(s.splitlines())),
    'count':lambda s:str(len(s.split())),
    'first':lambda s:s.splitlines()[0] if s else '',
    'lines':lambda s:str(len(s.splitlines())),
}
_METHODS = {f.__name__:f for f in (str.strip, str.lstrip, str.rstrip, str.upper, str.lower,
                                   str.title, str.capitalize, str.casefold)}
_INVALID_CODE = ("Usa text e métodos de texto simples, como text.strip().replace('a','b').upper().",
                "Use text with simple string methods such as text.strip().replace('a','b').upper().")
_TOO_LONG = ('O resultado excede 48 000 caracteres. Reduz a entrada ou divide o trabalho.',
            'The result exceeds 48,000 characters. Shorten the input or split the task.')


def _check(test, message):
    if not test:
        raise ValueError(message)


def _string(s, limit, single=False):
    _check(isinstance(s, str) and len(s) <= limit and not files.CONTROL.search(s)
           and not files.UNSAFE_CONTENT.search(s) and not re.search(r'[\ud800-\udfff]', s)
           and not (single and files.HIDDEN.search(s)),
           tr(f'Usa texto válido até {limit} caracteres.', f'Use valid text up to {limit:,} characters.'))
    return s


def checked_value(text):
    _check(isinstance(text, str), tr('O bloco não devolveu texto.', 'The block did not return text.'))
    _check(len(text) <= MAX_VALUE, tr(*_TOO_LONG))
    return _string(text, MAX_VALUE)


def _number(text):
    value = text.strip()
    _check(len(value) <= 250 and re.fullmatch(r'[+-]?[0-9]+(?:[.,][0-9]+)?', value),
           tr('Usa apenas um número, como 10 ou 12,5, sem unidades nem separadores de milhares.',
              'Use a single number, such as 10 or 12.5, without units or thousands separators.'))
    return Decimal(value.replace(',', '.'))


# Uma negação direta pode incluir um verbo ou intensificadores. Não atravessar
# pontuação ou mudar de linha. Cada ocorrência é independente.
_NEGATION = re.compile(
    r"(?:\b(?:não|nao|nunca|nem|sem|not|never|no|non)|n['’]t)\b"
    r"(?:[ \t-]+(?:é|e|era|foi|são|esta|está|ser|(?:(?:me|nos)[ \t]+)?parece|"
    r"muito|tão|nada|assim|mesmo|um|uma|pedido|"
    r"is|was|be|seem|seemed|look|longer|very|that|at|all|really|particularly|especially|a|an)\b){0,4}[ \t‑–-]+\Z")


def _condition(cfg, text):
    op, value = cfg.get('op', 'contains'), cfg['contains']
    if op in data.REPORTS:
        return text.partition('\n')[0] in data.REPORTS[op]
    if op in NUMERIC:
        return NUMERIC[op](_number(text), _number(value))
    text, value = text.casefold(), value.casefold()
    if op == 'equals':
        return text.strip() == value.strip()
    if op == 'affirmed':
        text = unicodedata.normalize('NFC', text).replace('\xa0', ' ')
        term = unicodedata.normalize('NFC', value.strip())
        matches = re.finditer(r'(?<!\w)' + re.escape(term) + r'(?!\w)', text)
        return any(not _NEGATION.search(text, max(0, m.start()-128), m.start()) for m in matches)
    return value not in text if op == 'not_contains' else value in text


def _expression(expr, text):
    """Ler a sintaxe sem compilar nem executar a expressão. Só chamar métodos fixos de str."""
    try:
        tree = ast.parse(expr.strip(), mode='eval').body
    except (SyntaxError, ValueError, RecursionError, OverflowError):
        raise ValueError(tr(*_INVALID_CODE)) from None
    calls = []
    while isinstance(tree, ast.Call):
        _check(len(calls) < 12 and isinstance(tree.func, ast.Attribute) and not tree.keywords,
               tr(*_INVALID_CODE))
        name = tree.func.attr
        if name == 'replace':
            _check(len(tree.args) == 2 and all(isinstance(a, ast.Constant)
                   and isinstance(a.value, str) for a in tree.args), tr(*_INVALID_CODE))
        else:
            _check(name in _METHODS and not tree.args, tr(*_INVALID_CODE))
        calls.append((name, [_string(a.value, 2000) for a in tree.args]))
        tree = tree.func.value
    _check(isinstance(tree, ast.Name) and tree.id == 'text', tr(*_INVALID_CODE))
    for name, args in reversed(calls):
        if name == 'replace':
            old, new = args
            _check(len(text) + text.count(old) * (len(new) - len(old)) <= MAX_VALUE, tr(*_TOO_LONG))
            text = text.replace(old, new)
        else:
            text = checked_value(_METHODS[name](text))
    return text


def _identifier(value):
    # Os identificadores também são chaves de objetos na janela.
    _check(isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9_-]{1,64}', value)
           and value not in ('__proto__', 'constructor', 'prototype', 'toString', 'valueOf',
                             'hasOwnProperty', 'isPrototypeOf', 'propertyIsEnumerable', 'toLocaleString',
                             '__defineGetter__', '__defineSetter__', '__lookupGetter__', '__lookupSetter__'),
           tr('Identificador de bloco inválido.', 'Invalid block ID.'))
    return value


def _node(raw):
    _check(isinstance(raw, dict) and raw.keys() <= {'id','type','name','x','y','config'},
           tr('Definição de bloco inválida.', 'Invalid block definition.'))
    ident = _identifier(raw.get('id'))
    kind = raw.get('type')
    _check(isinstance(kind, str) and kind in LABELS, tr('Tipo de bloco desconhecido.', 'Unknown block type.'))
    name = _string(raw.get('name', ''), 80, True).strip() or tr(*LABELS[kind])
    x, y = raw.get('x', 0), raw.get('y', 0)
    _check(all(type(v) in (float, int) and -100000 <= v <= 100000 for v in (x, y)),
           tr('Posição de bloco inválida.', 'Invalid block position.'))
    cfg = raw.get('config', {})
    fields = FIELDS.get(kind, {})
    _check(isinstance(cfg, dict) and cfg.keys() <= fields.keys(), tr(f'Confirma as opções de «{name}».', f'Check the settings for “{name}”.'))
    defaults = data.DEFAULTS.get(kind, {'op':'contains' if kind == 'condition' else 'trim'})
    config = {k:_string(cfg.get(k, defaults.get(k,'')), size, k in data.SINGLE)
              for k, size in fields.items()}
    if kind in MODELS:
        if not config['member']:
            del config['member']  # Preserve older designs byte for byte.
        else:
            _check((config['member']=='unbound' or re.fullmatch('[a-f0-9]{32}', config['member']))
                   and not config['model'], tr('Escolhe o modelo no perfil da equipa.',
                                              'Choose the model in the team profile.'))
    if kind == 'fn':
        _check(config['op'] in FUNCTIONS, tr(f'Escolhe uma função em «{name}».', f'Choose a function for “{name}”.'))
    elif kind == 'condition':
        _check(config['op'] in CONDITIONS, tr(f'Escolhe uma condição em «{name}».', f'Choose a condition for “{name}”.'))
        if config['op'] == 'contains':
            del config['op']  # Manter a forma dos circuitos anteriores.
        elif config['op'] in data.REPORTS:
            config['contains'] = ''
    elif kind in data.CHOICES:
        key, choices = data.CHOICES[kind]
        _check(config[key] in choices, tr(f'Confirma as opções de «{name}».', f'Check the settings for “{name}”.'))
    return dict(id=ident, type=kind, name=name, x=x, y=y, config=config)


def _ready(node):
    """Validar os campos obrigatórios só ao executar. Um rascunho pode estar incompleto."""
    cfg = node['config']
    kind = node['type']
    if kind == 'site':
        cfg['url'] = monitor.validate_url(cfg['url'])
    elif kind in ('file','image'):
        cfg['path'] = '/'.join(files._parts(cfg['path']))
        if kind == 'image':
            _check(files._kind(cfg['path']) in ('jpg','jpeg','png'),
                   tr('Escolhe uma imagem PNG ou JPEG.', 'Choose a PNG or JPEG image.'))
    elif kind == 'number':
        _number(cfg['value'])
    elif kind in data.LABELS:
        data.ready(kind, cfg)
    elif kind == 'text':
        _check(cfg['text'].strip(), tr('Escreve o texto de entrada.', 'Enter the input text.'))
    elif kind == 'approval':
        _check(cfg['question'].strip(), tr('Indica o que queres confirmar.', 'Describe what to confirm.'))
    elif kind in MODELS and cfg.get('member'):
        # Profiles are resolved in the project at review time. Imported links remain unbound.
        return
    elif kind == 'supervisor':
        _check(cfg['role'].strip(), tr('Define os critérios de revisão.', 'Describe the review criteria.'))
    elif kind == 'agent':
        _check(cfg['role'].strip(), tr('Define a tarefa do agente.', 'Describe the agent’s task.'))
    elif kind == 'condition':
        if cfg.get('op') in NUMERIC:
            _number(cfg['contains'])
        elif cfg.get('op') not in data.REPORTS:
            _check(cfg['contains'].strip(), tr('Indica o texto a procurar.', 'Enter the text to find.'))
    elif kind == 'code':
        _expression(cfg['expr'], '')


def _ordered(graph):
    """Ordenação estável. A ordem das ligações de entrada determina a ordem da junção."""
    incoming = {n['id']:[] for n in graph['nodes']}
    outgoing = {ident:[] for ident in incoming}
    for edge in graph['edges']:
        incoming[edge['to']].append(edge)
        outgoing[edge['from']].append(edge['to'])
    indegree = {ident:len(links) for ident, links in incoming.items()}
    ready = deque(ident for ident, degree in indegree.items() if not degree)
    order = []
    while ready:
        ident = ready.popleft()
        order.append(ident)
        for dest in outgoing[ident]:
            indegree[dest] -= 1
            if not indegree[dest]:
                ready.append(dest)
    _check(len(order) == len(incoming), tr('O circuito tem um ciclo. Retira a ligação de regresso.', 'The circuit contains a cycle. Remove the connection that loops back.'))
    return order, incoming, outgoing


def embedded(node, *, _depth=1, _budget=None):
    """A snapshot carries a design only. Its single Text input is bound by the caller."""
    try:
        _check(_depth <= MAX_DEPTH, tr('Usa no máximo três níveis de subcircuitos.',
                                       'Use at most three nested subcircuit levels.'))
        raw = data.design(node['config']['design'])
        child = validate(raw, strict=True, _depth=_depth, _budget=_budget)
        _check(sum(n['type'] == 'text' for n in child['nodes']) == 1,
               tr('O subcircuito precisa de uma única entrada de Texto.',
                  'A subcircuit needs exactly one Text input.'))
        # The caller supplies this input. Do not copy the original text to
        # the user's other projects, templates or portable exports.
        for n in child['nodes']:
            if n['type'] == 'text':
                n['config']['text'] = ''
        return child
    except ValueError as exc:
        raise StepError(node, str(exc)) from None


def validate(graph, strict=False, target='', *, _depth=0, _budget=None):
    """Normaliza uma cópia. Para um ensaio parcial devolve apenas o alvo e os antecessores."""
    _check(isinstance(graph, dict) and {'nodes', 'edges'} <= graph.keys() <= {'nodes', 'edges', 'groups', 'notes'},
           tr('Circuito inválido.', 'Invalid circuit.'))
    _check(isinstance(graph['nodes'], list) and len(graph['nodes']) <= MAX_NODES and
           isinstance(graph['edges'], list) and len(graph['edges']) <= MAX_EDGES,
           tr('Usa até 32 blocos e 64 ligações por circuito.', 'Use up to 32 blocks and 64 connections per circuit.'))
    budget = _budget if _budget is not None else [MAX_EXPANDED]
    budget[0] -= len(graph['nodes'])
    _check(budget[0] >= 0, tr('Limite de 128 blocos, incluindo subcircuitos.',
                              'Limit of 128 blocks, including subcircuits.'))
    nodes = {}
    for raw in graph['nodes']:
        node = _node(raw)
        _check(node['id'] not in nodes, tr('Há dois blocos com o mesmo identificador.', 'Two blocks have the same ID.'))
        nodes[node['id']] = node
        if node['type'] == 'subcircuit' and node['config']['design']:
            child = embedded(node, _depth=_depth+1, _budget=budget)
            design = json.dumps(child, ensure_ascii=False, separators=(',',':'), allow_nan=False)
            if len(design) > data.MAX_DESIGN:
                raise StepError(node, tr('Reduz o desenho incorporado para 256 000 caracteres.',
                                         'Reduce the embedded design to 256,000 characters.'))
            node['config']['design'] = design
    import mesa_library
    visuals = mesa_library.visuals(graph, nodes)
    edges = []
    for edge in graph['edges']:
        _check(isinstance(edge, dict) and edge.keys() == {'from','to','port'}, tr('Ligação inválida.', 'Invalid connection.'))
        start, end = _identifier(edge['from']), _identifier(edge['to'])
        _check(start in nodes and end in nodes, tr('Uma ligação aponta para um bloco inexistente.', 'A connection points to a missing block.'))
        source, dest = nodes[start]['type'], nodes[end]['type']
        _check(source != 'output' and dest not in SOURCES, tr('Confirma o sentido da ligação.', 'Check the direction of the connection.'))
        _check(edge['port'] in (('yes','no') if source == 'condition' else ('out',)),
               tr('Porta de saída inválida.', 'Invalid output port.'))
        _check(edge not in edges, tr('A ligação já existe.', 'This connection already exists.'))
        edges.append(dict(edge))
    result = dict(nodes=list(nodes.values()), edges=edges)
    if not strict and not target:
        result.update(visuals)
    order, incoming, outgoing = _ordered(result)
    for ident, links in incoming.items():
        _check(len(links) <= 1 or nodes[ident]['type'] == 'merge',
               tr('Usa o bloco Juntar para receber várias entradas.', 'Use a Merge block to receive multiple inputs.'))
    if target != '':
        _check(_identifier(target) in nodes, tr('Seleciona um bloco existente.', 'Select an existing block.'))
        keep = {target}
        for ident in reversed(order):
            if ident in keep:
                keep.update(link['from'] for link in incoming[ident])
        result['nodes'] = [n for n in result['nodes'] if n['id'] in keep]
        result['edges'] = [e for e in edges if e['to'] in keep]
    if strict:
        problem = next(issues(result, target, _bound=bool(_depth)), None)
        if problem:
            raise problem
    return result


def issues(graph, target='', automatic=False, *, _bound=False):
    """Report each incomplete block and normalize fields on a validated private copy."""
    if not target and not any(n['type'] == 'output' for n in graph['nodes']):
        yield ValueError(tr('Adiciona um bloco de resultado ao circuito.', 'Add a Result block to the circuit.'))
    _, incoming, outgoing = _ordered(graph)
    for node in graph['nodes']:
        ident, kind = node['id'], node['type']
        try:
            _check(kind in SOURCES or incoming[ident], tr('Liga uma entrada.', 'Connect an input.'))
            _check(kind != 'merge' or len(incoming[ident]) >= 2, tr('Liga pelo menos duas entradas.', 'Connect at least two inputs.'))
            _check(kind == 'output' or ident == target or outgoing[ident], tr('Liga a saída.', 'Connect the output.'))
            if not (_bound and kind == 'text'):
                _ready(node)
            if automatic:
                unattended(node)
        except StepError as exc:
            yield exc
        except ValueError as exc:
            yield StepError(node, str(exc))


def unattended(node):
    if node['type'] == 'subcircuit':
        child = embedded(node)
        try:
            for n in child['nodes']:
                unattended(n)
        except StepError as exc:
            raise StepError(node, str(exc)) from None
    if node['type'] == 'wait' and node['config']['mode'] == 'event':
        raise StepError(node, tr('Um sinal manual exige uma execução manual.',
                                 'A named signal requires a manual run.'))
    if node['type'] == 'approval':
        raise StepError(node, tr('A aprovação humana exige uma execução manual.',
                                 'Human approval requires a manual run.'))


def _children(graph):
    """Assign collision-free IDs once, identically in access review and execution."""
    used = {n['id'] for n in graph['nodes']}
    counter = 0

    def unique():
        nonlocal counter
        while True:
            counter += 1
            key = '_inner' + str(counter)
            if key not in used:
                used.add(key)
                return key

    def children(current):
        for node in current['nodes']:
            if node['type'] != 'subcircuit' or not node['config']['design']:
                continue
            child = embedded(node)
            renamed = {n['id']:unique() for n in child['nodes']}
            for n in child['nodes']:
                n['id'] = renamed[n['id']]
            for edge in child['edges']:
                edge.update({'from':renamed[edge['from']], 'to':renamed[edge['to']]})
            yield node['id'], child
            yield from children(child)
    return dict(children(graph))


def expand(graph, target=''):
    """For capability review only. Run the original design to honor branch gates."""
    valid = validate(graph, target=target)
    flat = dict(nodes=list(valid['nodes']), edges=list(valid['edges']))
    parents = {}
    for ident, sub in _children(valid).items():
        parents.update({n['id']:parents.get(ident, ident) for n in sub['nodes']})
        flat['nodes'].extend(sub['nodes'])
        flat['edges'].extend(sub['edges'])
    if parents:
        flat['parents'] = parents
    return flat


class StepError(ValueError):
    """Falha de cálculo antes do primeiro evento de um bloco."""
    def __init__(self, node, message):
        super().__init__(tr(f'«{node["name"]}» · {message}', f'“{node["name"]}” · {message}'))
        self.node_id = node['id']


class ReplyFormatError(StepError):
    """Only these failures permit one private request to correct the format."""
    def __init__(self, node, message, expected=''):
        super().__init__(node, message)
        self.expected = expected


class PlanFormatError(ValueError):
    """Malformed JSON, distinct from an invalid or unauthorized circuit."""


# Restrict automatic checks to single-field extraction roles. Translation, calculations
# and free-form summaries need their own review, not a literal comparison.
_DAYS = re.compile(r'\b(?:(?:segunda|terça|terca|quarta|quinta|sexta)(?:[- ‑]feira)?|s[áa]bado|domingo|'
                   r'monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b', re.I)
_DAY_ROLE = re.compile(r'\b(?:dia da semana|weekday|day of the week|day of week)\b', re.I)
_ONLY = r'\b(?:só|somente|apenas|unicamente|only|just)\b'
_FIELD = r'\b(?:nome|name|data|date|valor|amount|número|number|preço|price|e-?mail)\b'
_SINGLE_FIELD = re.compile(_ONLY + r'\s+(?:(?:the|o|a|com|with)\s+){0,2}' + _FIELD
                           + '|' + _FIELD + r'\s+only\b', re.I)
_EXTRACTION = re.compile(r'\b(?:extract|extrai|extrair|responde|responda|devolve|reply|respond|return|give|provide|indica)\b', re.I)
_NO_EXTRACTION = re.compile(r'\b(?:traduz\w*|calcul\w*|convert\w*|translate\w*|invent\w*|guess|infer\w*)\b', re.I)
_JSON_ONLY = re.compile(r'\bjson\s+only\b|(?:^|\b(?:responde|responda|devolve|gera|escreve|reply|respond|return|'
                        r'write|output|give)\s+(?:(?:com|em|with|in)\s+)?)' + _ONLY
                        + r'\s+(?:(?:com|em|with|in|valid)\s+){0,2}json\b', re.I)


def constrained_reply(role):
    """Use greedy decoding for single fields and JSON without changing ordinary writing."""
    return bool(_JSON_ONLY.search(role) or _SINGLE_FIELD.search(role)
                or (_DAY_ROLE.search(role) and re.search(_ONLY, role, re.I)))


def _literal(source, plain):
    if not plain or len(plain) > 500:
        return ''
    # Do not accept part of a numeric date or amount as the entire field.
    match = re.search(r'(?<!\w)(?<!\d[.,/-])' + re.escape(plain) + r'(?!\w|[.,/-]\d)', source, re.I)
    return match.group() if match else ''


def _wrapped_literal(source, text):
    """Only retry an identifiable wrapper around a value already present in the input."""
    if len(text) > 2000:
        return ''
    fence = re.fullmatch(r'```(?:json|text|plaintext)?\s*(.*?)\s*```', text, re.S | re.I)
    if fence:
        text = fence[1]
    if text.startswith(('{','[')):
        try:
            # Keep duplicate keys as separate values so they cannot hide ambiguity.
            data = json.loads(text, object_pairs_hook=lambda pairs: [v for _, v in pairs])
        except (ValueError, RecursionError):
            return ''
        if not isinstance(data, list) or len(data) != 1 or not isinstance(data[0], str):
            return ''
        return _literal(source, data[0].strip())
    # A label, a short declarative sentence or a separate explanation.
    parts = re.split(r'\s+(?:é|is)\s+|(?<!\d)[:=]|\n', text, maxsplit=1, flags=re.I)
    if len(parts) == 1 and not fence:
        return ''
    if ':' in text or '=' in text or re.search(r'\d', text):
        parts = parts[-1:]  # A label or a date prefix cannot stand in for the value.
    matches = {_literal(source, piece.strip(' \t\r\n"“”«»*\x60.')) for piece in parts}
    matches.discard('')
    return matches.pop() if len(matches) == 1 else ''


def _invalid_constant(_):
    raise ValueError


def check_agent(node, source, answer):
    """Check a literal response before it becomes available to downstream nodes."""
    if not answer.strip():
        raise StepError(node, tr('O agente não devolveu um resultado.', 'The agent returned no result.'))
    role = node['config']['role']
    if not re.search(_ONLY, role, re.I):
        return answer, ''
    task = re.sub(r"\b(?:não|nao|sem|never|do not|don['’]t)\s+(?:invent|guess|infer)\w*", '', role, flags=re.I)
    literal = not _NO_EXTRACTION.search(task)
    if literal and _DAY_ROLE.search(role) and not re.search(_FIELD, role, re.I):
        days = {m.group().casefold(): m.group() for m in _DAYS.finditer(source)}
        # A single weekday in the actual input is unambiguous. Never guess from a date
        # or choose between two competing days.
        if len(days) != 1:
            raise StepError(node, tr('Não há um único dia da semana na entrada. Revê o texto antes de continuar.',
                                     'The input has no unambiguous weekday. Review it before continuing.'))
        day = next(iter(days.values()))
        if day.casefold() != answer.strip().casefold():
            return day, tr('Foi usado o único dia da semana presente na entrada em vez da resposta do modelo.',
                           'Used the only weekday in the input in place of the model response.')
        return day, tr('Dia da semana confirmado na entrada.', 'Weekday matched the input.')
    if literal and _EXTRACTION.search(role) and _SINGLE_FIELD.search(role):
        expected = _wrapped_literal(source, answer.strip())
        if expected:
            raise ReplyFormatError(node, tr('A resposta deve conter apenas o valor pedido.',
                                            'The reply must contain just the requested value.'), expected)
        plain = answer.strip(' \t\r\n"“”«»*\x60.').strip()
        match = _literal(source, plain)
        if not match:
            raise StepError(node, tr('Não encontrei a resposta literal na entrada. Confirma o valor antes de continuar.',
                                     'The exact answer is missing from the input. Verify the value before continuing.'))
        return match, tr('Texto confirmado na entrada.', 'Text matched the input.')
    if _JSON_ONLY.search(role):
        try:
            json.loads(answer, parse_constant=_invalid_constant)
        except (ValueError, RecursionError):
            raise ReplyFormatError(node, tr('A resposta do agente não é JSON válido.',
                                            'The agent did not return valid JSON.')) from None
        return answer, tr('Sintaxe JSON verificada.', 'JSON syntax checked.')
    return answer, ''


def compare(previous, text):
    return data.compare(None if previous is None else checked_value(previous), checked_value(text))


def steps(graph, target='', *, pause_before=False):
    """Avança um bloco de cada vez. O chamador fornece só os resultados externos via send()."""
    valid = validate(graph, strict=True, target=target)
    yield from _run(valid, _children(valid), pause_before)


def _external_kind(kind, cfg, source):
    if (kind in REVIEWERS or kind in ('wait','notify')
             or (kind == 'memory' and cfg['op'] == 'remember')
             or (kind == 'database' and cfg['op'] in ('put','delete'))):
        return source.kind
    if kind == 'image':
        return 'image'
    if kind in ('file','document'):
        return 'file'
    if kind == 'database' and cfg['op'] == 'list':
        return 'json'
    return 'text'


def image_inputs(graph):
    """Trace possible intact image references without opening files or running a block."""
    children = _children(graph)
    recipients = set()

    def visit(plan, bound=False):
        nodes = {n['id']:n for n in plan['nodes']}
        order, incoming, _ = _ordered(plan)
        paths, variables, outputs = {}, set(), []
        for ident in order:
            n = nodes[ident]
            kind, cfg = n['type'], n['config']
            src = any(paths[e['from']] for e in incoming[ident])
            if kind == 'agent' and src:
                recipients.add(ident)
            if kind == 'subcircuit' and ident in children:
                value = visit(children[ident], src)
            elif kind == 'text':
                value = bound
            elif kind == 'variable':
                if cfg['op'] == 'set' and src:
                    variables.add(cfg['key'])
                value = src if cfg['op'] == 'set' else cfg['op'] == 'get' and cfg['key'] in variables
            elif kind in EXTERNAL:
                value = kind == 'image' or (src and _external_kind(kind, cfg, data.Value('', 'image')) == 'image')
            else:
                value = src and kind in ('condition','merge','output')
            paths[ident] = value
            if kind == 'output':
                outputs.append(value)
        return any(outputs)

    visit(graph)
    return recipients


def _run(valid, children, pause_before, parent='', bound=None):
    """A fresh variable environment per call. Propagate image references only on intact values."""
    nodes = {n['id']:n for n in valid['nodes']}
    order, incoming, _ = _ordered(valid)
    values, variables, outputs = {}, {}, []
    for ident in order:
        node = nodes[ident]
        kind, cfg = node['type'], node['config']
        keys = [(link['from'], link['port']) for link in incoming[ident]]
        inputs = [values[key] for key in keys if key in values]
        step = dict(node=node, input='', skipped=False)
        if parent:
            step['parent'] = parent
        if keys and not inputs:
            yield dict(step, skipped=True)
            continue
        try:
            _check(sum(len(v.text) for v in inputs) + 2 * (len(inputs)-1) <= MAX_VALUE, tr(*_TOO_LONG))
            source = inputs[0] if len(inputs)==1 else data.Value('\n\n'.join(v.text for v in inputs))
            text = source.text
            step.update(input=text, inputType=source.kind, imageSource=source.image)
            port = 'out'
            if kind in EXTERNAL:
                actual = _external_kind(kind, cfg, source)
                step['outputType'] = actual
                value = checked_value((yield step))
                image = ident if kind == 'image' else source.image if actual == 'image' and value == text else ''
                result = data.Value(value, actual, image)
            else:
                result = source
                if kind == 'subcircuit':
                    result = yield from _run(children[ident], children, pause_before, parent or ident, source)
                    if result is None:
                        yield dict(step, skipped=True)
                        continue
                if pause_before:
                    yield dict(step, ready=True)
                if kind == 'text':
                    result = bound if bound is not None else data.Value(cfg['text'])
                elif kind == 'number':
                    result = data.Value(format(_number(cfg['value']), 'f'), 'number')
                elif kind == 'json':
                    result = data.Value(data.compact(cfg['value']), 'json')
                elif kind == 'decision':
                    result = data.Value(cfg['value'], 'decision')
                elif kind == 'extract':
                    result = data.Value(*data.extract(text, cfg['path']))
                elif kind == 'variable':
                    result = data.variable(cfg, source, variables)
                elif kind == 'repeat':
                    result = data.repeat(cfg, text)
                elif kind == 'fn':
                    result = data.Value(FUNCTIONS[cfg['op']](text),
                                        'number' if cfg['op'] in ('count','lines') else 'text')
                elif kind == 'code':
                    result = data.Value(_expression(cfg['expr'], text))
                elif kind == 'condition':
                    port = 'yes' if _condition(cfg, text) else 'no'
                    step['port'] = port
                if kind == 'output' and parent:
                    outputs.append(result)
                yield dict(step, result=checked_value(result.text),
                           outputType='decision' if kind == 'condition' else result.kind)
            values[ident, port] = result
        except ValueError as exc:
            error = StepError(node, str(exc))
            error.origin = getattr(exc,'origin',node['id'])
            raise error from None
    if len(outputs) == 1:
        return outputs[0]
    if outputs:
        return data.Value(checked_value('\n\n'.join(v.text for v in outputs)))


def review_prompt(description, graph):
    """The local model gets the wiring and the explicit question, never source contents."""
    goal = _string(description, 1000).strip()
    valid = validate(graph)
    nodes = valid['nodes']
    _check(nodes, tr('Adiciona um bloco à Mesa.', 'Add a block to the canvas.'))
    order = {n['id']:i+1 for i,n in enumerate(nodes)}
    rows = [f"{i}. {node['type']}" for i,node in enumerate(nodes,1)]
    wires = [f"{order[e['from']]} ({e['port']}) -> {order[e['to']]}" for e in valid['edges']]
    # Use block numbers only. Never include user-controlled labels, IDs or config.
    kinds = {n['id']:n['type'] for n in nodes}
    choices, labels = [], []

    def add(kind, i, j, port, description):
        choices.append(dict(kind=kind, source=i, target=j, port=port))
        labels.append(f'{len(choices)}. {description}')

    if len(nodes) < MAX_NODES and len(valid['edges']) < MAX_EDGES:
        connected = {(e['from'],e['port']) for e in valid['edges']}
        for ident, kind in kinds.items():
            if kind == 'output':
                continue
            for port in (['yes','no'] if kind == 'condition' else ['out']):
                if (ident,port) not in connected:
                    i = order[ident]
                    add('output', i, 0, port, f'{i} ({port}) -> '+tr('novo resultado','new output'))
        for e in valid['edges']:
            source = kinds[e['from']]
            if source in ('approval','supervisor') or kinds[e['to']] not in ('notify','document','output'):
                continue
            i,j = order[e['from']],order[e['to']]
            add('approval', i, j, e['port'], f'{i} -> '+tr('aprovação humana (manual)','human approval (manual)')+f' -> {j}')
            if source in ('agent','text','site','file','library'):
                add('fn', i, j, e['port'], f'{i} -> '+tr('remover espaços nas margens','trim whitespace')+f' -> {j}')
    add('inspect', 0, 0, '', tr('Ver o diagnóstico sem alterar o circuito','Inspect diagnostics without editing'))
    question = '\n'.join([tr('Blocos','Blocks'), *rows, tr('Ligações','Wires'), *wires,
                           tr('Pedido do utilizador','User request'), goal,
                           tr('Opções permitidas','Allowed choices'), *labels])
    return question, choices


def review_answer(value, choices):
    """Only return a service-owned selector and a short plain-text explanation."""
    if not isinstance(value, str) or len(value) > 4000:
        return None
    try:
        answer = json.loads(re.sub(r'^```(?:json)?\s*|\s*```$', '', value.strip(), flags=re.I))
    except (ValueError, RecursionError):
        return None
    if not isinstance(answer, dict) or set(answer) != {'choice','reason'}:
        return None
    i,reason = answer['choice'],answer['reason']
    if type(i) is not int or not 1 <= i <= len(choices) or not isinstance(reason, str):
        return None
    reason = ' '.join(reason.split())
    if not reason or len(reason)>240 or any(0xd800 <= ord(c) <= 0xdfff for c in reason):
        return None
    return dict(review=reason, suggestion=choices[i-1])



def plan_prompt(description, graph):
    """Fornecer ao modelo a forma do exemplo, sem copiar instruções, nomes ou dados dos blocos."""
    description = _string(description, 4000).strip()
    _check(description, tr('Descreve o que queres montar.', 'Describe what you want to build.'))
    valid = validate(graph)
    types = [node['type'] for node in valid['nodes']]
    return tr("""Propõe um circuito novo para a Mesa do Orchard. Responde apenas com JSON compacto, numa linha.
Exemplo válido para contar palavras:
{"name":"Contagem","nodes":[{"id":"a","type":"text","name":"Notas","config":{"text":"Comprar pão"}},{"id":"b","type":"fn","name":"Contar","config":{"op":"count"}},{"id":"c","type":"output","name":"Resultado","config":{}}],"edges":[{"from":"a","to":"b","port":"out"},{"from":"b","to":"c","port":"out"}]}
Usa identificadores curtos em ASCII, nomes em português e poucos blocos.
Cada bloco tem id, type, name e config. Usa apenas estes tipos e opções em config:
Entradas sem antecessores. Escolhe só uma configuração por bloco.
type text: config {"text":"texto de exemplo"}
type file: config {"path":"caminho relativo"}
type site: config {"url":"HTTPS público"}
type project: config {} (descrição do projeto).
number {"value":"12.5"}, decision {"value":"true"} (ou "false"), json {"value":"[1,2]"}, image {"path":"imagem.png"} (PNG ou JPEG).
Só usa URLs ou caminhos dados pelo utilizador.
Transformações com uma entrada:
agent {"role":"instrução para tratar o texto recebido"} sem ferramentas, comandos ou rede.
approval {"question":"pergunta ao utilizador"} espera aprovação humana e impede o agendamento.
supervisor {"role":"critérios de revisão do texto"} só deixa passar a entrada original se o modelo a aceitar.
fn {"op":"trim"} com uma opção: trim, upper, lower, sort, unique, count (palavras), first ou lines (número de linhas).
code {"expr":"text.strip().upper()"} só para métodos de texto strip, lower, upper ou replace com duas strings.
condition {"op":"affirmed","contains":"urgente"} com port "yes" ou "no" nas ligações que saem desta condição.
Usa affirmed para palavra sem negação direta, contains ou not_contains para texto literal, equals para texto igual.
Para números usa gt (>), gte (>=), lt (<) ou lte (<=) com o limite como texto no campo contains.
extract {"path":"lista.0.nome"} extrai um campo JSON. repeat {"limit":"10","op":"template","template":"{{index}}. {{item}}"} aplica trim, upper, lower ou template a linhas ou array simples, de 1 a 100 itens.
variable {"op":"set","key":"x"} para set ou get nesta execução, ou {"op":"template","template":"{{x}} {{input}}"}.
memory {"op":"remember","key":"valor"} para remember, recall ou exchange entre execuções. compare {"op":"previous","key":"ultimo"} ou {"op":"literal","value":"referência"}.
database {"op":"put","table":"dados","key":"total"} para put, get, list ou delete no projeto. library {"limit":"3"} procura na biblioteca do projeto.
wait {"mode":"timer","seconds":"1"} espera de 1 a 300 s. mode alert aguarda aviso, event exige o campo event com um nome e execução manual.
notify {"title":"Concluído"} cria aviso local. document {"format":"md","name":"Resumo"} cria md, pdf ou xlsx.
Pede leitura, gravação, eliminação ou avisos apenas se o utilizador solicitar. Subcircuitos são escolhidos manualmente.
Depois de compare usa condition {"op":"changed"} se mudou, unchanged se for igual, first para a primeira leitura.
merge {} junta dois ou mais antecessores. output {} recebe uma entrada e termina o percurso.
Cada ligação tem from, to e port. Usa port "out" exceto à saída de uma condição.
Sem ciclos. Liga tudo desde as entradas até pelo menos um output. Não incluas posições, modelos, permissões nem horários.
Tipos na mesa atual, apenas para referência: """,
           """Design a new circuit for the Orchard Agent Canvas. Respond with compact JSON on one line.
A valid word count circuit looks like this.
{"name":"Word count","nodes":[{"id":"a","type":"text","name":"Notes","config":{"text":"Buy bread"}},{"id":"b","type":"fn","name":"Count","config":{"op":"count"}},{"id":"c","type":"output","name":"Result","config":{}}],"edges":[{"from":"a","to":"b","port":"out"},{"from":"b","to":"c","port":"out"}]}
Use short ASCII identifiers, English names and few blocks.
Each block has id, type, name and config. Use only the following types and config fields.
Inputs have no predecessors. Use just one configuration per block.
type text with config {"text":"content"}
type file with config {"path":"relative path in project"}
type site with config {"url":"public HTTPS URL"}
type project with config {} (project description).
number {"value":"12.5"}, decision {"value":"true"} (or "false"), json {"value":"[1,2]"}, image {"path":"image.png"} (PNG or JPEG).
Use only URLs or paths provided by the user.
Transformations have a single input.
agent {"role":"instructions to process incoming text"} without tools, commands or network access.
approval {"question":"question for the user"} requires human approval and prevents scheduling.
supervisor {"role":"criteria for checking the text"} passes the original input only if the local model accepts it.
fn {"op":"trim"} with one of trim, upper, lower, sort, unique, count (words), first or lines (line count).
code {"expr":"text.strip().upper()"} only uses the string methods strip, lower, upper or replace with two strings.
condition {"op":"affirmed","contains":"urgent"} uses port "yes" or "no" on outgoing connections.
Use affirmed for a word without direct negation, contains or not_contains for literal text, equals for equal text.
For numbers use gt (>), gte (>=), lt (<) or lte (<=) with the threshold as a string in contains.
extract {"path":"items.0.name"} gets a JSON field. repeat {"limit":"10","op":"template","template":"{{index}}. {{item}}"} applies trim, upper, lower or template to lines or a simple array, 1 to 100 items.
variable {"op":"set","key":"x"} uses set or get during one run, or {"op":"template","template":"{{x}} {{input}}"}.
memory {"op":"remember","key":"value"} for remember, recall or exchange across runs. compare {"op":"previous","key":"last"} or {"op":"literal","value":"reference"}.
database {"op":"put","table":"data","key":"total"} for put, get, list or delete in the project. library {"limit":"3"} searches project documents.
wait {"mode":"timer","seconds":"1"} waits 1 to 300 seconds. Mode alert waits for an alert. Mode event also requires the event field with a name and a manual run.
notify {"title":"Complete"} creates a local notification. document {"format":"md","name":"Summary"} generates md, pdf or xlsx.
Include reads, writes, deletions or alerts only if the user requests them. Users select subcircuits manually.
After compare use condition {"op":"changed"} for changes, unchanged for a match or first for the first reading.
merge {} combines two or more inputs. output {} receives a single input and ends the path.
Each connection has from, to and port. Use port "out" except for the outputs of a condition.
No cycles. Connect inputs all the way to at least one output. Exclude positions, models, permissions and schedules.
Current canvas types for reference only: """) + json.dumps(types) + tr('\nPedido: ', '\nRequest: ') + description


def _layout(graph):
    """Dispor as colunas pela maior distância às entradas e centrar cada coluna."""
    order, incoming, _ = _ordered(graph)
    nodes = {n['id']:n for n in graph['nodes']}
    levels = {}
    columns = {}
    for ident in order:
        level = 1 + max((levels[e['from']] for e in incoming[ident]), default=-1)
        levels[ident] = level
        columns.setdefault(level, []).append(ident)
    for x, column in columns.items():
        for y, ident in enumerate(column):
            nodes[ident].update(x=64+x*280, y=240+144*y-72*(len(column)-1))


def parse_plan(response):
    """Uma proposta é só um esboço. Não aceitar autorizações, horários ou modelos do assistente."""
    text = _string(response, 64000).strip()
    if text.startswith('```') and text.endswith('```'):
        text = re.sub(r'^```(?:json)?\s*', '', text[:-3], count=1, flags=re.I)
    error = tr('O modelo não devolveu um circuito válido. Experimenta descrever menos passos.',
            'The model did not return a valid circuit. Try describing fewer steps.')
    try:
        proposal = json.loads(text, parse_constant=_invalid_constant)
    except (ValueError, RecursionError):
        raise PlanFormatError(error) from None
    _check(isinstance(proposal, dict), error)
    name = _string(proposal.pop('name', ''), 80, True).strip() or tr('Proposta da IA', 'AI draft')
    graph = proposal['graph'] if proposal.keys() == {'graph'} else proposal
    _check(isinstance(graph, dict) and isinstance(graph.get('nodes'), list)
           and isinstance(graph.get('edges'), list), error)
    for node in graph['nodes']:
        _check(isinstance(node, dict) and node.get('type') != 'subcircuit', error)
        if not isinstance(node.get('config'), dict):
            continue
        config = node['config']
        if node.get('type') in ('agent', 'supervisor'):
            _check(not config.get('member'), error)
            config['model'] = ''
        # Alguns modelos pequenos acrescentam o exemplo vazio da entrada seguinte.
        # Aceitar só a chave inerte observada no Qwen. Nunca converter em acesso ao projeto.
        if node.get('type') == 'text' and config.get('project') == {}:
            del config['project']
    for edge in graph['edges']:
        if isinstance(edge, dict):
            edge.setdefault('port', 'out')
    valid = validate(graph, strict=True)
    _layout(valid)
    return dict(name=name, graph=valid)


def simulate(graph, samples=None, target=''):
    """Offline preview. No project data, file contents, websites or models are consulted."""
    graph = validate(graph, target=target)
    samples = {} if samples is None else samples
    allowed = {n['id'] for n in graph['nodes'] if n['type'] in SOURCES | {'agent','library'}}
    _check(isinstance(samples, dict) and samples.keys() <= allowed,
           tr('Confirma as amostras da simulação.', 'Check your simulation samples.'))
    samples = {k:_string(v, 12000) for k,v in samples.items()}
    for n in graph['nodes']:
        if n['id'] in samples and n['type'] in ('text','number','json','decision'):
            n['config']['text' if n['type']=='text' else 'value'] = samples[n['id']]
    from mesa_state import State
    state = State.simulated()
    process = steps(graph, target)
    trace, results, value = [], [], None
    while True:
        try:
            step = process.send(value)
        except StopIteration:
            break
        node, text, value = step['node'], step['input'], None
        kind, ident = node['type'], node['id']
        if step['skipped']:
            if 'parent' not in step:
                trace.append(dict(node=ident, status='skipped'))
            continue
        note = ''
        if kind in ('project','site','file','image','library'):
            value = samples.get(ident, '') or tr('Texto de exemplo', 'Sample text')
            note = tr('Origem simulada.', 'Simulated source.')
        elif kind == 'agent':
            value = samples.get(ident, '') or text
            note = tr('Resposta de exemplo.', 'Sample response.') if samples.get(ident) else tr(
                'Sem modelo. Usou-se a entrada como resposta.', 'No model. Used the input as a sample response.')
        elif kind in REVIEWERS:
            value = text
            note = tr('A simulação segue o caminho de aprovação. Nenhuma autorização foi concedida.',
                      'The preview follows the approval path. No access was granted.')
        elif kind in ('database','memory','compare'):
            try:
                value = state.apply(node, text)
            except ValueError as exc:
                outer = next((n for n in graph['nodes'] if n['id'] == step.get('parent')),node)
                raise StepError(outer, str(exc)) from None
            note = tr('Dados temporários desta simulação.', 'Temporary data for this simulation.')
        elif kind in ('notify','document','wait'):
            value = text
            note = tr('Sem esperar, criar ficheiros ou enviar avisos.', 'No wait, file creation or notifications.')
        elif kind == 'subcircuit':
            note = tr('Simulação da cópia incorporada.', 'Simulation of the embedded design.')
        if 'parent' in step:
            continue
        result = step.get('result', value)
        trace.append(dict(node=ident, input=text, text=result, check=note, status='done',
                          dataType=step['outputType'], **({'port':step['port']} if 'port' in step else {})))
        if kind == 'output' or ident == target:
            results.append(result)
    return dict(trace=trace, text='\n\n'.join(results))
