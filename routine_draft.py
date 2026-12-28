"""Rascunhos em português e inglês. Só interpretar texto. A autorização pertence ao agendador."""
from datetime import datetime, timedelta
import re
from urllib.parse import urlsplit

from orchard_language import tr, english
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
_EN_DAYS = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
_EN_DAY = re.compile(r'\b(' + '|'.join(_EN_DAYS) + r')s?\b', re.I)
_EN_TIME = re.compile(r'\bat\s+(\d{1,2})(?::(\d{2}))?(?:\s*([ap]m))?\b(?![:\d])', re.I)
_EN_DAILY = re.compile(r'\b(?:every day|each day|daily)\b', re.I)
_EN_WEEKLY = re.compile(r'\b(?:every week|each week|weekly)\b', re.I)
_EN_INTERVAL = re.compile(r'\b(?:every|each|in)\s+(?:(\d{1,6}|one|an?)\s+)?(minutes?|mins?|hours?|hrs?|days?)\b', re.I)
_EN_DATE = re.compile(r'\b(today|tomorrow|\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})\b', re.I)
_EN_PRICE = re.compile(r'(?<![.\w,+−-])(?:(€|EUR\b)\s*)?(\d{1,9}(?:[.,]\d{1,2})?)'
                       r'(?(1)(?!\w|[.,]\d| \d)|\s*(?:€|euros?\b|EUR\b))', re.I)
_SCHEDULE_ERROR = ('Indica um horário, por exemplo «amanhã às 09:00» ou «a cada 30 minutos».',
                  'Enter a schedule like “tomorrow at 09:00” or “every 30 minutes”.')


def _single(pattern, text):
    matches = list(pattern.finditer(text))
    if len(matches) > 1:
        raise ValueError(tr('Usa uma única condição e um horário por tarefa.', 'Use a single condition and schedule per task.'))
    return matches[0] if matches else None


def _patterns():
    if english():
        return _EN_INTERVAL, _EN_DATE, _EN_DAY, _EN_TIME, _EN_DAILY, _EN_WEEKLY
    return _INTERVAL, _DATE, _DAY, _TIME, _DAILY, _WEEKLY


def _schedule(text, kind, now):
    intervals, dates, days, times, days_repeat, weeks_repeat = _patterns()
    weekday = _single(days, text)
    daily, weekly = days_repeat.search(text), weeks_repeat.search(text)
    interval, when = _single(intervals, text), _single(dates, text)
    hour = _single(times, text)
    if daily and interval and hour and daily.end()==interval.end():
        interval = None
    if (when and (daily or weekly or weekday)) or (daily and (weekly or weekday)):
        raise ValueError(tr('Indica apenas uma periodicidade.', 'Choose a single frequency.'))
    if interval:
        if hour or weekday or when or weekly or (daily and daily.end() != interval.end()):
            raise ValueError(tr('Escolhe entre um intervalo e uma hora fixa.', 'Choose either an interval or a fixed time.'))
        if english():
            count, unit = interval.groups()
            repeated = None
        else:
            count, repeated, unit = interval.groups()
        n = int(count) if count and count.isdigit() else 1
        if repeated and int(repeated) != n:
            raise ValueError(tr(*_SCHEDULE_ERROR))
        minutes = n * {'h':60, 'm':1, 'd':1440}[unit[0].lower()]
        if interval[0].lower().startswith(('daqui', 'dentro', 'in ')):
            if not 1 <= minutes <= 525600:
                raise ValueError(tr('Indica um prazo entre um minuto e um ano.', 'Choose a delay between one minute and one year.'))
            date = (now + timedelta(minutes=minutes)).replace(second=0, microsecond=0)
            return dict(schedule='once',at=int(date.timestamp()*1000))
        if not 15 <= minutes <= 10080:
            raise ValueError(tr('Escolhe um intervalo entre 15 e 10 080 minutos.', 'Choose an interval between 15 and 10,080 minutes.'))
        return dict(schedule='interval', minutes=minutes)
    if not hour:
        timing = tr(r'\b(?:cada|[aà]s? \d+|daqui|mensal\w*|hora\w*|minutos?)\b',
                    r'\b(?:each|every|at \d+|in \d+|monthly|hours?|hourly|minutes?|mins?)\b')
        if kind in ('site','file') and not (daily or weekly or weekday or when) and not re.search(timing,text,re.I):
            return dict(schedule='interval', minutes=60)
        raise ValueError(tr(*_SCHEDULE_ERROR))
    try:
        h = int(hour[1])
        if english() and hour[3]:
            if not 1 <= h <= 12:
                raise ValueError
            h = h % 12 + (12 if hour[3].lower() == 'pm' else 0)
        date = now.replace(hour=h,minute=int(hour[2] or 0),second=0,microsecond=0)
        if when:
            value = when[0].lower()
            if value.startswith('amanh') or value=='tomorrow':
                date += timedelta(days=1)
            elif value not in ('hoje', 'today'):
                stamp = datetime.strptime(value, tr('%d/%m/%Y', '%m/%d/%Y') if '/' in value else '%Y-%m-%d')
                date = date.replace(year=stamp.year,month=stamp.month,day=stamp.day)
    except ValueError:
        raise ValueError(tr('Confirma a data e a hora da tarefa.', 'Check the task date and time.')) from None
    schedule = 'once'
    if weekday:
        day = weekday[1].lower().replace('terca','terça').replace('sabado','sábado')
        date += timedelta(days=(tr(_DAYS, _EN_DAYS).index(day)-now.weekday())%7)
        if date<=now:
            date += timedelta(days=7)
        repeat = tr(r'\b(?:todas?|todos?|cada|[àa]s)\s*$', r'\b(?:every|each)\s*$')
        if weekly or re.search(repeat,text[:weekday.start()],re.I) or weekday[0].lower().endswith('s'):
            schedule = 'weekly'
    elif weekly:
        raise ValueError(tr('Indica também o dia da semana, por exemplo «à sexta-feira».', 'Specify a day of the week, such as “on Friday”.'))
    elif daily:
        schedule='daily'
    if not when and date<=now:
        date += timedelta(days=1)
    if date<=now or datetime.fromtimestamp(date.timestamp()) != date:
        raise ValueError(tr('Escolhe uma data e hora locais válidas, no futuro.', 'Choose a valid local date and time in the future.'))
    return dict(schedule=schedule,at=int(date.timestamp()*1000))


def _note(text):
    for pattern in _patterns():
        text = pattern.sub(' ',text)
    directive = tr(r'\b(?:lembra(?:-me)?|recorda(?:-me)?|avisa(?:-me)?|cria(?:r)? (?:um )?lembrete|lembrete)\b(?: de| para| que)?',
                   r'\b(?:(?:remind|notify|alert) me|(?:(?:create|set) (?:a )?)?reminder)\b(?: to| about| for)?')
    text = re.sub(directive,' ',text,flags=re.I)
    note = ' '.join(text.split()).strip(' .,;:-')
    if english():
        note = re.sub(r'^(?:(?:on|each|every|to)\s+)+|\s+(?:on|each|every)$', '',note,flags=re.I)
    else:
        note = re.sub(r'^(?:todos os|todas as|(?:no|na) dia|[àa]s?|no|na|para)\s+', '',note,flags=re.I)
        note = re.sub(r'\s+(?:todos os|todas as|[àa]s?|no|na|dia)$','',note,flags=re.I)
    if not note or len(note)>320:
        raise ValueError(tr('Indica um lembrete com até 320 caracteres.', 'Enter a reminder of up to 320 characters.'))
    return note[0].upper()+note[1:]


def parse(text, pid, *, now=None):
    if not isinstance(text,str) or not text.strip() or len(text)>600 or files.HIDDEN.search(text) or files.CREDENTIAL.search(text):
        raise ValueError(tr('Descreve uma tarefa até 600 caracteres, sem dados de acesso.', 'Describe a task in up to 600 characters without credentials.'))
    text = ' '.join(text.split())
    address = _single(_ADDRESS,text)
    quoted = _single(_QUOTED,text)
    literal = next((v for v in quoted.groups() if v),'') if quoted else ''
    rest = _QUOTED.sub(' ',_ADDRESS.sub(' ',text))
    item = dict(pid=pid, url='', term='', path='', note='', keepDiff=False, priceBelow=0, followMinutes=0)
    price_pattern = tr(_PRICE, _EN_PRICE)
    reminder = tr(r'^(lembra|recorda)', r'^(?:remind|notify|alert|set a reminder|create a reminder)')
    file_word = tr(r'(?:ficheiro|arquivo)', r'file')
    if address:
        url=monitor.validate_url(address[0].rstrip('.,;'))
        if literal.startswith(('https://','http://')):
            literal=''
        if len(literal)>100:
            raise ValueError(tr('Utiliza um termo até 100 caracteres.', 'Use a phrase of up to 100 characters.'))
        price = _single(price_pattern,rest)
        if price:
            below = tr(r'\b(?:baix\w*|abaixo|menos de|inferior|descer|desça)\b', r'\b(?:below|less than|under)\b')
            if not re.search(below,rest,re.I):
                raise ValueError(tr('Para acompanhar preços, indica «abaixo de 300 €».', 'To track prices, specify a limit like “below €300”.'))
            if re.search(r'[\d+−-] $', rest[:price.start()]) or re.search(r'[€$£]|\b(?:euros?|EUR|USD)\b',price_pattern.sub(' ',rest),re.I):
                raise ValueError(tr('Indica apenas um preço positivo em euros.', 'Specify a single positive price in euros.'))
            amount=price[2 if english() else 1].replace(' ','')
            if re.search(r'\.\d{3}', amount):
                amount=amount.replace('.','')
            units,_,fraction=amount.replace(',','.').partition('.')
            item['priceBelow']=int(units)*100+int(fraction.ljust(2,'0'))
            if not item['priceBelow']:
                raise ValueError(tr('Indica um preço positivo em euros.', 'Enter a positive price in euros.'))
        elif re.search(tr(r'[€$£]|\b(?:preço|euros?|dólares?)\b', r'[€$£]|\b(?:price|euros?|dollars?|EUR|USD)\b'),rest,re.I):
            raise ValueError(tr('Indica um único limite em euros, por exemplo «abaixo de 299,99 €».', 'Specify one price limit in euros, such as “below €299.99”.'))
        elif not literal and re.search(tr(r'\b(?:aparecer|conter|expressão|termo)\b', r'\b(?:appears?|contains?|phrase|term)\b'),rest,re.I):
            raise ValueError(tr('Coloca o termo a procurar entre aspas, por exemplo «Inscrições abertas».',
                             'Put the phrase to monitor in quotes, such as “Registration open”.'))
        item.update(kind='site',name=((tr('Preço · ', 'Price · ') if price else tr('Vigiar ', 'Monitor '))+urlsplit(url).hostname)[:64],url=url,term=literal)
    elif re.search(rf'\b{file_word}\b',rest,re.I) and not re.match(reminder,rest,re.I):
        path=literal
        if not path:
            match=re.search(rf'\b{file_word}\s+([^\s]+)',text,re.I)
            path=match[1] if match else ''
        parts=files._parts(path)
        if files._kind(parts[-1]) not in files.TEXT | files.readers.READ_TEXT:
            raise ValueError(tr('Indica o caminho de um ficheiro de texto dentro do projeto.', 'Enter the path to a text file inside the project.'))
        item.update(kind='file',name=(tr('Vigiar ', 'Monitor ')+parts[-1])[:64],path='/'.join(parts))
    elif re.search(tr(r'\b(?:resumo|relatório)\b',r'\b(?:summary|digest|report)\b'),rest,re.I) and not re.match(reminder,rest,re.I):
        item.update(kind='digest',name=tr('Resumo das automatizações', 'Automation summary'))
    elif re.search(tr(r'\b(?:lembra|lembrete|recorda|avisa)\b',r'\b(?:remind|reminder|notify|alert)\b'),rest,re.I):
        note=_note(text)
        item.update(kind='reminder',name=note[:64],note=note)
    else:
        raise ValueError(tr('Descreve um lembrete, um site HTTPS, um ficheiro de texto ou um resumo das automatizações.',
                         'Describe a reminder, an HTTPS website, a text file or an automation summary.'))
    item.update(_schedule(price_pattern.sub(' ',rest),item['kind'],now or datetime.now()))
    if item['kind']=='digest' and item['schedule'] not in ('daily','weekly'):
        raise ValueError(tr('Pede um resumo diário ou semanal e indica uma hora.', 'Request a daily or weekly summary and specify a time.'))
    return item
