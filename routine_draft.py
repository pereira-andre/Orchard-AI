"""Rascunhos em português. Só interpretar texto. A autorização pertence ao agendador."""
from datetime import datetime, timedelta
import re
from urllib.parse import urlsplit

import files
import monitor

_DAY = re.compile(r'\b(segunda|terça|terca|quarta|quinta|sexta|sábado|sabado|domingo)s?(?:[- ]feiras?)?\b', re.I)
_DAYS = ['segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado', 'domingo']
_QUOTED = re.compile(r'«([^»]+)»|“([^”]+)”|"([^"]+)"|‘([^’]+)’')
_ADDRESS = re.compile(r'https?://[^\s"<>«»“”]+', re.I)
_TIME = re.compile(r'\b(?:[aàá]s|à|pelas)\s+(\d{1,2})(?:\s*[:h]\s*(\d{1,2})|\s*h(?:oras?)?)?\b(?![:\d])', re.I)
_DAILY = re.compile(r'\b(?:todos os dias|di[aá]ri[oa]s?|diariamente|por dia|cada dia)\b', re.I)
_WEEKLY = re.compile(r'\b(?:semanal(?:mente)?|todas as semanas|por semana|cada semana)\b', re.I)
_INTERVAL = re.compile(r'\b(?:(?:a )?cada|de|daqui a|dentro de)\s+(?:(\d{1,5}|uma?)\s+)?(?:em\s+(\d+)\s+)?(minutos?|min|horas?|h|dias?)\b', re.I)
_DATE = re.compile(r'\b(hoje|amanh[ãa]|\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})\b', re.I)
_PRICE = re.compile(r'(?<![.\w,+−-])(\d{1,3}(?: \d{3}){1,2}(?:[.,]\d{1,2})?'
                    r'|\d{1,3}(?:\.\d{3}){1,2}(?:,\d{1,2})?|\d{1,9}(?:[.,]\d{1,2})?)'
                    r'\s*(?:€|euros?\b|EUR\b)', re.I)
_SCHEDULE_ERROR = 'Indica um horário, por exemplo «amanhã às 09:00» ou «a cada 30 minutos».'


def _single(pattern, text):
    matches = list(pattern.finditer(text))
    if len(matches) > 1:
        raise ValueError('Usa uma única condição e um horário por tarefa.')
    return matches[0] if matches else None


def _schedule(text, kind, now):
    weekday = _single(_DAY, text)
    daily, weekly = _DAILY.search(text), _WEEKLY.search(text)
    interval, when = _single(_INTERVAL, text), _single(_DATE, text)
    hour = _single(_TIME, text)
    if daily and interval and hour and daily.end()==interval.end():
        interval = None
    if (when and (daily or weekly or weekday)) or (daily and (weekly or weekday)):
        raise ValueError('Indica apenas uma periodicidade.')
    if interval:
        if hour or weekday or when or weekly or (daily and daily.end() != interval.end()):
            raise ValueError('Escolhe entre um intervalo e uma hora fixa.')
        count, repeated, unit = interval.groups()
        n = 1 if not count or count.lower().startswith('um') else int(count)
        if repeated and int(repeated) != n:
            raise ValueError(_SCHEDULE_ERROR)
        minutes = n * {'h':60, 'm':1, 'd':1440}[unit[0].lower()]
        if interval[0].lower().startswith(('daqui', 'dentro')):
            if not 1 <= minutes <= 525600:
                raise ValueError('Indica um prazo entre um minuto e um ano.')
            date = (now + timedelta(minutes=minutes)).replace(second=0, microsecond=0)
            return dict(schedule='once',at=int(date.timestamp()*1000))
        if not 15 <= minutes <= 10080:
            raise ValueError('Escolhe um intervalo entre 15 e 10 080 minutos.')
        return dict(schedule='interval', minutes=minutes)
    if not hour:
        if kind in ('site','file') and not (daily or weekly or weekday or when) and not re.search(r'\b(?:cada|[aà]s? \d+|daqui|mensal\w*|hora\w*|minutos?)\b',text,re.I):
            return dict(schedule='interval', minutes=60)
        raise ValueError(_SCHEDULE_ERROR)
    try:
        date = now.replace(hour=int(hour[1]),minute=int(hour[2] or 0),second=0,microsecond=0)
        if when:
            value = when[0].lower()
            if value.startswith('amanh'):
                date += timedelta(days=1)
            elif value!='hoje':
                stamp = datetime.strptime(value,'%d/%m/%Y' if '/' in value else '%Y-%m-%d')
                date = date.replace(year=stamp.year,month=stamp.month,day=stamp.day)
    except ValueError:
        raise ValueError('Confirma a data e a hora da tarefa.') from None
    schedule = 'once'
    if weekday:
        day = weekday[1].lower().replace('terca','terça').replace('sabado','sábado')
        date += timedelta(days=(_DAYS.index(day)-now.weekday())%7)
        if date<=now:
            date += timedelta(days=7)
        if weekly or re.search(r'\b(?:todas?|todos?|cada|[àa]s)\s*$',text[:weekday.start()],re.I) or weekday[0].lower().endswith('s'):
            schedule = 'weekly'
    elif weekly:
        raise ValueError('Indica também o dia da semana, por exemplo «à sexta-feira».')
    elif daily:
        schedule='daily'
    if not when and date<=now:
        date += timedelta(days=1)
    if date<=now or datetime.fromtimestamp(date.timestamp()) != date:
        raise ValueError('Escolhe uma data e hora locais válidas, no futuro.')
    return dict(schedule=schedule,at=int(date.timestamp()*1000))


def _note(text):
    for pattern in (_INTERVAL,_DATE,_DAY,_TIME,_DAILY,_WEEKLY):
        text = pattern.sub(' ',text)
    text = re.sub(r'\b(?:lembra(?:-me)?|recorda(?:-me)?|avisa(?:-me)?|cria(?:r)? (?:um )?lembrete|lembrete)\b(?: de| para| que)?',' ',text,flags=re.I)
    note = ' '.join(text.split()).strip(' .,;:-')
    note = re.sub(r'^(?:todos os|todas as|(?:no|na) dia|[àa]s?|no|na|para)\s+', '',note,flags=re.I)
    note = re.sub(r'\s+(?:todos os|todas as|[àa]s?|no|na|dia)$','',note,flags=re.I)
    if not note or len(note)>320:
        raise ValueError('Indica um lembrete com até 320 caracteres.')
    return note[0].upper()+note[1:]


def parse(text, pid, *, now=None):
    if not isinstance(text,str) or not text.strip() or len(text)>600 or files.HIDDEN.search(text) or files.CREDENTIAL.search(text):
        raise ValueError('Descreve uma tarefa até 600 caracteres, sem dados de acesso.')
    text = ' '.join(text.split())
    address = _single(_ADDRESS,text)
    quoted = _single(_QUOTED,text)
    literal = next((v for v in quoted.groups() if v),'') if quoted else ''
    rest = _QUOTED.sub(' ',_ADDRESS.sub(' ',text))
    item = dict(pid=pid, url='', term='', path='', note='', keepDiff=False, priceBelow=0, followMinutes=0)
    if address:
        url=monitor.validate_url(address[0].rstrip('.,;'))
        if literal.startswith(('https://','http://')):
            literal=''
        if len(literal)>100:
            raise ValueError('Utiliza um termo até 100 caracteres.')
        price = _single(_PRICE,rest)
        if price:
            if not re.search(r'\b(?:baix\w*|abaixo|menos de|inferior|descer|desça)\b',rest,re.I):
                raise ValueError('Para acompanhar preços, indica «abaixo de 300 €».')
            if re.search(r'[\d+−-] $', rest[:price.start()]) or re.search(r'[€$£]|\b(?:euros?|EUR|USD)\b',_PRICE.sub(' ',rest),re.I):
                raise ValueError('Indica apenas um preço positivo em euros.')
            amount=price[1].replace(' ','')
            if re.search(r'\.\d{3}', amount):
                amount=amount.replace('.','')
            units,_,fraction=amount.replace(',','.').partition('.')
            item['priceBelow']=int(units)*100+int(fraction.ljust(2,'0'))
            if not item['priceBelow']:
                raise ValueError('Indica um preço positivo em euros.')
        elif re.search(r'[€$£]|\b(?:preço|euros?|dólares?)\b',rest,re.I):
            raise ValueError('Indica um único limite em euros, por exemplo «abaixo de 299,99 €».')
        elif not literal and re.search(r'\b(?:aparecer|conter|expressão|termo)\b',rest,re.I):
            raise ValueError('Coloca o termo a procurar entre aspas, por exemplo «Inscrições abertas».')
        item.update(kind='site',name=(('Preço · ' if price else 'Vigiar ')+urlsplit(url).hostname)[:64],url=url,term=literal)
    elif re.search(r'\b(?:ficheiro|arquivo)\b',rest,re.I) and not re.match(r'^(lembra|recorda)',rest,re.I):
        path=literal
        if not path:
            match=re.search(r'\b(?:ficheiro|arquivo)\s+([^\s]+)',text,re.I)
            path=match[1] if match else ''
        parts=files._parts(path)
        if files._kind(parts[-1]) not in files.TEXT | files.readers.READ_TEXT:
            raise ValueError('Indica o caminho de um ficheiro de texto dentro do projeto.')
        item.update(kind='file',name=('Vigiar '+parts[-1])[:64],path='/'.join(parts))
    elif re.search(r'\b(?:resumo|relatório)\b',rest,re.I) and not re.match(r'^(lembra|recorda)',rest,re.I):
        item.update(kind='digest',name='Resumo das automatizações')
    elif re.search(r'\b(?:lembra|lembrete|recorda|avisa)\b',rest,re.I):
        note=_note(text)
        item.update(kind='reminder',name=note[:64],note=note)
    else:
        raise ValueError('Descreve um lembrete, um site HTTPS, um ficheiro de texto ou um resumo das automatizações.')
    item.update(_schedule(_PRICE.sub(' ',rest),item['kind'],now or datetime.now()))
    if item['kind']=='digest' and item['schedule'] not in ('daily','weekly'):
        raise ValueError('Pede um resumo diário ou semanal e indica uma hora.')
    return item
