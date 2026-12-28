"""Circuitos da Mesa. O motor só trabalha em memória, sem ferramentas nem acesso a dados externos."""
import ast
from collections import deque
import json
import re

import files
import monitor


MAX_NODES = 32
MAX_EDGES = 64
MAX_VALUE = 48_000
SOURCES = {'text', 'project', 'file', 'site'}
EXTERNAL = {'project', 'file', 'site', 'agent'}
LABELS = {'text':'Texto', 'project':'Projeto', 'file':'Ficheiro', 'site':'Site',
          'agent':'Agente', 'fn':'Função', 'code':'Código', 'condition':'Condição',
          'merge':'Juntar', 'output':'Resultado'}
FIELDS = {'text':{'text':12000}, 'file':{'path':1024}, 'site':{'url':2048},
          'agent':{'role':2000, 'model':256}, 'fn':{'op':16}, 'code':{'expr':2000},
          'condition':{'contains':250}}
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
_INVALID_CODE = "Usa text e métodos de texto simples, como text.strip().replace('a','b').upper()."
_TOO_LONG = 'O resultado excede 48 000 caracteres. Reduz a entrada ou divide o trabalho.'


def _check(test, message):
    if not test:
        raise ValueError(message)


def _string(s, limit, single=False):
    _check(isinstance(s, str) and len(s) <= limit and not files.CONTROL.search(s)
           and not files.UNSAFE_CONTENT.search(s) and not re.search(r'[\ud800-\udfff]', s)
           and not (single and files.HIDDEN.search(s)),
           f'Usa texto válido até {limit} caracteres.')
    return s


def checked_value(text):
    _check(isinstance(text, str), 'O bloco não devolveu texto.')
    _check(len(text) <= MAX_VALUE, _TOO_LONG)
    return _string(text, MAX_VALUE)


def _expression(expr, text):
    """Ler a sintaxe sem compilar nem executar a expressão. Só chamar métodos fixos de str."""
    try:
        tree = ast.parse(expr.strip(), mode='eval').body
    except (SyntaxError, ValueError, RecursionError, OverflowError):
        raise ValueError(_INVALID_CODE) from None
    calls = []
    while isinstance(tree, ast.Call):
        _check(len(calls) < 12 and isinstance(tree.func, ast.Attribute) and not tree.keywords,
               _INVALID_CODE)
        name = tree.func.attr
        if name == 'replace':
            _check(len(tree.args) == 2 and all(isinstance(a, ast.Constant)
                   and isinstance(a.value, str) for a in tree.args), _INVALID_CODE)
        else:
            _check(name in _METHODS and not tree.args, _INVALID_CODE)
        calls.append((name, [_string(a.value, 2000) for a in tree.args]))
        tree = tree.func.value
    _check(isinstance(tree, ast.Name) and tree.id == 'text', _INVALID_CODE)
    for name, args in reversed(calls):
        if name == 'replace':
            old, new = args
            _check(len(text) + text.count(old) * (len(new) - len(old)) <= MAX_VALUE, _TOO_LONG)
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
           'Identificador de bloco inválido.')
    return value


def _node(raw):
    _check(isinstance(raw, dict) and raw.keys() <= {'id','type','name','x','y','config'},
           'Definição de bloco inválida.')
    ident = _identifier(raw.get('id'))
    kind = raw.get('type')
    _check(isinstance(kind, str) and kind in LABELS, 'Tipo de bloco desconhecido.')
    name = _string(raw.get('name', ''), 80, True).strip() or LABELS[kind]
    x, y = raw.get('x', 0), raw.get('y', 0)
    _check(all(type(v) in (float, int) and -100000 <= v <= 100000 for v in (x, y)),
           'Posição de bloco inválida.')
    cfg = raw.get('config', {})
    fields = FIELDS.get(kind, {})
    _check(isinstance(cfg, dict) and cfg.keys() <= fields.keys(), f'Confirma as opções de «{name}».')
    config = {k:_string(cfg.get(k, 'trim' if k=='op' else ''), size, k in ('model','path','op','url'))
              for k, size in fields.items()}
    if kind == 'fn':
        _check(config['op'] in FUNCTIONS, f'Escolhe uma função em «{name}».')
    return dict(id=ident, type=kind, name=name, x=x, y=y, config=config)


def _ready(node):
    """Validar os campos obrigatórios só ao executar. Um rascunho pode estar incompleto."""
    cfg = node['config']
    kind = node['type']
    if kind == 'site':
        cfg['url'] = monitor.validate_url(cfg['url'])
    elif kind == 'file':
        cfg['path'] = '/'.join(files._parts(cfg['path']))
    elif kind == 'text':
        _check(cfg['text'].strip(), 'Escreve o texto de entrada.')
    elif kind == 'agent':
        _check(cfg['role'].strip(), 'Define a tarefa do agente.')
    elif kind == 'condition':
        _check(cfg['contains'].strip(), 'Indica o texto a procurar.')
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
    _check(len(order) == len(incoming), 'O circuito tem um ciclo. Retira a ligação de regresso.')
    return order, incoming, outgoing


def validate(graph, strict=False, target=''):
    """Normaliza uma cópia. Para um ensaio parcial devolve apenas o alvo e os antecessores."""
    _check(isinstance(graph, dict) and graph.keys() == {'nodes', 'edges'}, 'Circuito inválido.')
    _check(isinstance(graph['nodes'], list) and len(graph['nodes']) <= MAX_NODES and
           isinstance(graph['edges'], list) and len(graph['edges']) <= MAX_EDGES,
           'Usa até 32 blocos e 64 ligações por circuito.')
    nodes = {}
    for raw in graph['nodes']:
        node = _node(raw)
        _check(node['id'] not in nodes, 'Há dois blocos com o mesmo identificador.')
        nodes[node['id']] = node
    edges = []
    for edge in graph['edges']:
        _check(isinstance(edge, dict) and edge.keys() == {'from','to','port'}, 'Ligação inválida.')
        start, end = _identifier(edge['from']), _identifier(edge['to'])
        _check(start in nodes and end in nodes, 'Uma ligação aponta para um bloco inexistente.')
        source, dest = nodes[start]['type'], nodes[end]['type']
        _check(source != 'output' and dest not in SOURCES, 'Confirma o sentido da ligação.')
        _check(edge['port'] in (('yes','no') if source == 'condition' else ('out',)),
               'Porta de saída inválida.')
        _check(edge not in edges, 'A ligação já existe.')
        edges.append(dict(edge))
    result = dict(nodes=list(nodes.values()), edges=edges)
    order, incoming, outgoing = _ordered(result)
    for ident, links in incoming.items():
        _check(len(links) <= 1 or nodes[ident]['type'] == 'merge',
               'Usa o bloco Juntar para receber várias entradas.')
    if target != '':
        _check(_identifier(target) in nodes, 'Seleciona um bloco existente.')
        keep = {target}
        for ident in reversed(order):
            if ident in keep:
                keep.update(link['from'] for link in incoming[ident])
        result['nodes'] = [n for n in result['nodes'] if n['id'] in keep]
        result['edges'] = [e for e in edges if e['to'] in keep]
    if strict:
        _check(target or any(n['type'] == 'output' for n in result['nodes']),
               'Adiciona um bloco de resultado ao circuito.')
        for node in result['nodes']:
            ident, kind = node['id'], node['type']
            try:
                _check(kind in SOURCES or incoming[ident], 'Liga uma entrada.')
                _check(kind != 'merge' or len(incoming[ident]) >= 2, 'Liga pelo menos duas entradas.')
                _check(kind == 'output' or ident == target or outgoing[ident], 'Liga a saída.')
                _ready(node)
            except ValueError as exc:
                raise ValueError(f'«{node["name"]}» · {exc}') from None
    return result


class StepError(ValueError):
    """Falha de cálculo antes do primeiro evento de um bloco."""
    def __init__(self, node, message):
        super().__init__(f'«{node["name"]}» · {message}')
        self.node_id = node['id']


def steps(graph, target=''):
    """Avança um bloco de cada vez. O chamador fornece só os resultados externos via send()."""
    valid = validate(graph, strict=True, target=target)
    nodes = {n['id']:n for n in valid['nodes']}
    order, incoming, _ = _ordered(valid)
    values = {}
    for ident in order:
        node = nodes[ident]
        kind, cfg = node['type'], node['config']
        keys = [(link['from'], link['port']) for link in incoming[ident]]
        inputs = [values[key] for key in keys if key in values]
        if keys and not inputs:
            yield dict(node=node, input='', skipped=True)
            continue
        try:
            _check(sum(map(len, inputs)) + 2 * (len(inputs)-1) <= MAX_VALUE, _TOO_LONG)
            text = '\n\n'.join(inputs)
            step = dict(node=node, input=text, skipped=False)
            port = 'out'
            if kind in EXTERNAL:
                result = checked_value((yield step))
            else:
                result = text
                if kind == 'text':
                    result = cfg['text']
                elif kind == 'fn':
                    result = FUNCTIONS[cfg['op']](text)
                elif kind == 'code':
                    result = _expression(cfg['expr'], text)
                elif kind == 'condition':
                    port = 'yes' if cfg['contains'].casefold() in text.casefold() else 'no'
                result = checked_value(result)
                yield dict(step, result=result)
            values[ident, port] = result
        except ValueError as exc:
            raise StepError(node, str(exc)) from None


def plan_prompt(description, graph):
    """Fornecer ao modelo a forma do exemplo, sem copiar instruções, nomes ou dados dos blocos."""
    description = _string(description, 4000).strip()
    _check(description, 'Descreve o que queres montar.')
    valid = validate(graph)
    types = [node['type'] for node in valid['nodes']]
    return """Propõe um circuito novo para a Mesa do Orchard. Responde apenas com JSON compacto, numa linha.
Exemplo válido para contar palavras:
{"name":"Contagem","nodes":[{"id":"a","type":"text","name":"Notas","config":{"text":"Comprar pão"}},{"id":"b","type":"fn","name":"Contar","config":{"op":"count"}},{"id":"c","type":"output","name":"Resultado","config":{}}],"edges":[{"from":"a","to":"b","port":"out"},{"from":"b","to":"c","port":"out"}]}
Usa identificadores curtos em ASCII, nomes em português e poucos blocos.
Cada bloco tem id, type, name e config. Usa apenas estes tipos e opções em config:
Entradas sem antecessores. Escolhe só uma configuração por bloco.
type text: config {"text":"texto de exemplo"}
type file: config {"path":"caminho relativo"}
type site: config {"url":"HTTPS público"}
type project: config {} (descrição do projeto).
Só usa URLs ou caminhos dados pelo utilizador.
Transformações com uma entrada:
agent {"role":"instrução para tratar o texto recebido"} sem ferramentas, comandos ou rede.
fn {"op":"trim"} com uma opção: trim, upper, lower, sort, unique, count (palavras), first ou lines (número de linhas).
code {"expr":"text.strip().upper()"} só para métodos de texto strip, lower, upper ou replace com duas strings.
condition {"contains":"termo"} com port "yes" ou "no" nas ligações que saem desta condição.
merge {} junta dois ou mais antecessores. output {} recebe uma entrada e termina o percurso.
Cada ligação tem from, to e port. Usa port "out" exceto à saída de uma condição.
Sem ciclos. Liga tudo desde as entradas até pelo menos um output. Não incluas posições, modelos, permissões nem horários.
Tipos na mesa atual, apenas para referência: """ + json.dumps(types) + '\nPedido: ' + description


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
    error = 'O modelo não devolveu um circuito válido. Experimenta descrever menos passos.'
    try:
        proposal = json.loads(text)
    except (ValueError, RecursionError):
        raise ValueError(error) from None
    _check(isinstance(proposal, dict), error)
    name = _string(proposal.pop('name', ''), 80, True).strip() or 'Proposta da IA'
    graph = proposal['graph'] if proposal.keys() == {'graph'} else proposal
    _check(isinstance(graph, dict) and isinstance(graph.get('nodes'), list)
           and isinstance(graph.get('edges'), list), error)
    for node in graph['nodes']:
        if not isinstance(node, dict) or not isinstance(node.get('config'), dict):
            continue
        config = node['config']
        if node.get('type') == 'agent':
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
