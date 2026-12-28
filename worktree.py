"""Cópia de trabalho do Programador. Os comandos nunca recebem o projeto real."""
from orchard_language import tr
from dataclasses import dataclass
import os
from pathlib import Path
import re
import stat
import tempfile

import code_history
import files

EXCLUDE={'build','build-test','dist','resultados','target','out','deriveddata','coverage',
         'bower_components','__pycache__','cache','packages','pods','env','node_modules'}
BINARY={'png','jpg','jpeg','gif','webp','ico','icns','woff2','ttf','woff'}
MAX_ITEMS=5000
MAX_BYTES=64*1024**2
MAX_FILES=12
MAX_EDITS=24
MAX_REPAIRS=2
MAX_CALLS=48


def _conflict_message():
    return tr('O projeto mudou durante a tarefa. Volta a pedir a alteração para trabalhar sobre a versão atual.',
              'The project changed during this task. Request the change again to work on the latest version.')


def is_orchard(root):
    return all((root/p).is_file() and not (root/p).is_symlink() for p in
               ['Mac.swift','service.py','engine.py','Orchard.icns','Info.plist','build.sh','ui/index.html'])


def orchard_source():
    for root in (Path(__file__).resolve().parent,Path.home()/'Documents/ChatGPT/PC/Orchard-AI'):
        if is_orchard(root) and root.resolve()==root:
            return str(root)
    return ''


@dataclass(frozen=True)
class Original:
    data:bytes
    mode:int


def _scan(root,cancel=None):
    """Faz uma travessia sem seguir ligações. A lista em memória é também a base da comparação."""
    originals={}
    folders={''}
    skipped=total=entries=0

    def scan(parts):
        nonlocal skipped,total,entries
        with files._directory(root,parts) as (fd,_), os.scandir(fd) as directory:
            for entry in directory:
                if cancel and cancel.is_set():
                    raise InterruptedError(tr('Tarefa interrompida.', "Task stopped."))
                entries+=1
                if entries>MAX_ITEMS*4:
                    raise ValueError(tr('Demasiadas entradas. Seleciona uma subpasta do projeto.', "Too many entries. Select a project subfolder."))
                name=entry.name
                if (not files._permitted(name) or name.strip()!=name or name.casefold() in EXCLUDE
                        or len(parts)>=30):
                    continue
                path='/'.join([*parts,name])
                info=entry.stat(follow_symlinks=False)
                if files._hidden(info) or info.st_dev!=os.fstat(fd).st_dev:
                    continue
                if stat.S_ISDIR(info.st_mode):
                    folders.add(path)
                    scan([*parts,name])
                    continue
                kind=files._kind(name)
                if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or kind not in files.TEXT|BINARY:
                    continue
                if info.st_size> (8 if kind in BINARY else 2)*1024**2:
                    skipped+=1
                    continue
                raw,stamp=files._file(fd,name,files.MAX_INPUT)
                if raw is None:
                    raise ValueError(_conflict_message())
                if kind in files.TEXT:
                    try:
                        text=raw.decode('utf-8-sig')
                    except UnicodeError:
                        skipped+=1
                        continue
                    if files.CONTROL.search(text) or files.CREDENTIAL.search(text):
                        skipped+=1
                        continue
                total+=len(raw)
                if len(originals)>=MAX_ITEMS or total>MAX_BYTES:
                    raise ValueError(tr('O projeto ultrapassa 5000 ficheiros ou 64 MiB. Seleciona uma subpasta.', "The project exceeds 5,000 files or 64 MiB. Select a subfolder."))
                originals[path]=Original(raw,stamp[2]&0o777)
    scan([])
    return originals,folders,skipped


class Worktree:
    def __init__(self,root):
        self.root=Path(root)
        if self.root.resolve()!=self.root or self.root in [Path.home(),Path.home()/'Library',*Path.home().parents]:
            raise ValueError(tr('Escolhe uma pasta de projeto específica.', "Choose a specific project folder."))
        self.orchard=is_orchard(self.root)
        self.edits={}
        self.read=set()
        self.edit_count=0
        self.repairs=0
        self.validated=None
        self.app_digest=None
        self.tmp=None
        self.summary=''
        self.last_fail=None

    def load(self,cancel):
        self.originals,self.folders,self.skipped=_scan(self.root,cancel)
        self.source={p:f.data.decode('utf-8-sig').replace('\r\n','\n').replace('\r','\n')
                     for p,f in self.originals.items() if files._kind(p) in files.TEXT}
        if self.orchard and not all(f in self.originals for f in ('service.py','Mac.swift','build.sh','Info.plist','Orchard.icns','ui/index.html')):
            raise ValueError(tr('A cópia do Orchard está incompleta. Verifica os ficheiros essenciais e volta a tentar.', "The Orchard copy is incomplete. Check essential files and try again."))
        return len(self.source)

    def index(self,query):
        """Ordenar pelos caminhos e símbolos relevantes sem enviar a árvore inteira ao modelo."""
        words=set(re.findall(r'[\w-]{3,}',files._fold(query)))-files.STOP
        def score(path):
            name=files._fold(path)
            direct=500 if name in files._fold(query) else 0
            text=self.source[path][:40000].lower()
            return (-direct-sum(10*(w in name)+(w in text) for w in words),len(path.split('/')),path)
        paths=sorted(self.source,key=score)
        header=tr(f'{len(paths)} ficheiros de texto disponíveis. Caminhos relativos por relevância', f"{len(paths)} text files available. Relative paths by relevance")
        if self.orchard:
            header+=tr(' (interface em ui/, janela em Mac.swift, coordenação em service.py, Qwen em engine.py)', " (interface in ui/, window in Mac.swift, coordination in service.py, Qwen in engine.py)")
        out=[]
        for path in paths:
            if sum(map(len,out))+len(path)>2600:
                out.append(tr('… usa search_code para consultar todo o projeto', "… use search_code to search the entire project"))
                break
            out.append(path)
        return header+'\n'+'\n'.join(out)

    def search(self,query):
        if not isinstance(query,str) or not query.strip() or len(query)>240:
            raise ValueError(tr('Indica texto literal de pesquisa com 1 a 240 caracteres.', "Enter 1 to 240 characters of literal search text."))
        hits=[]
        q=query.casefold()
        for path in sorted(self.source.keys()|self.edits.keys()):
            if q in path.casefold():
                hits.append(path)
            text=self.text(path)
            if q not in text.casefold():
                continue
            for n,line in enumerate(text.splitlines(),1):
                pos=line.casefold().find(q)
                if pos<0:
                    continue
                hits.append(f'{path}:{n}  '+line[max(0,pos-80):pos+180])
                if len(hits)>=36:
                    break
            if len(hits)>=36:
                hits.append(tr('… restringe a procura para veres mais.', "… narrow the search to see more."))
                break
        return '\n'.join(hits)[:5000] or tr('Sem correspondências. Experimenta um termo mais curto.', "No matches. Try a shorter search term.")

    def text(self,path):
        if path in self.edits:
            return self.edits[path]
        if path not in self.source:
            raise ValueError(tr('Ficheiro indisponível. Confirma o caminho no índice ou usa search_code.', "File unavailable. Check the path in the index or use search_code."))
        return self.source[path]

    def _read(self,path,start):
        text=self.text(path)
        if type(start)!=int or start<1:
            raise ValueError(tr('A primeira linha é a 1.', "The first line is line 1."))
        lines=text.splitlines(keepends=True)
        if start>max(1,len(lines)):
            raise ValueError(tr(f'Só há {len(lines)} linhas.', f"There are only {len(lines)} lines."))
        self.read.add(path)
        chunk=''.join(lines[start-1:])
        if len(chunk)>6200:
            end=chunk.rfind('\n',0,6200)
            if end<0:
                return chunk[:6100]+tr('\n[Linha parcial. Usa search_code.]', "\n[Partial line. Use search_code.]")
            chunk=chunk[:end+1]
            return chunk+tr(f'\n[Mais texto disponível com start_line={start+chunk.count(chr(10))}.]', f"\n[More text at start_line={start + chunk.count(chr(10))}.]")
        return chunk or tr('[Ficheiro vazio]', "[Empty file]")

    def tool(self,name,args):
        if name=='search_code':
            return self.search(args.get('query'))
        path='/'.join(files._parts(args.get('path')))
        if name=='read_file':
            return self._read(path,args.get('start_line',1))
        if self.edit_count>=MAX_EDITS:
            raise ValueError(tr('Limite de edições atingido. Usa finish_changes.', "Edit limit reached. Use finish_changes."))
        if path not in self.edits and len(self.edits)>=MAX_FILES:
            raise ValueError(tr('Limite de 12 ficheiros. Usa finish_changes.', "Limit of 12 files reached. Use finish_changes."))
        if name=='replace_text':
            if path not in self.read:
                raise ValueError(tr('Usa primeiro read_file neste caminho e verifica o trecho exato.', "Call read_file on this path first and verify the exact snippet."))
            old,new=args.get('old'),args.get('new')
            if not isinstance(old,str) or not old.strip() or not isinstance(new,str):
                raise ValueError(tr('Envia old e new como texto literal.', "Send old and new as literal text."))
            text=self.text(path)
            if text.count(old)!=1:
                if old not in text:
                    raise ValueError(tr('Esse trecho não existe. Lê o ficheiro atual e copia um trecho literal mais curto.', "This snippet does not exist. Read the current file and copy a shorter literal snippet."))
                raise ValueError(tr('O trecho ocorre várias vezes. Inclui mais contexto até ser único.', "This snippet occurs more than once. Include more context to make it unique."))
            content=text.replace(old,new,1)
        elif name=='create_file':
            if (path in self.originals or path in self.edits or path in self.folders
                    or os.path.lexists(self.root/path)):
                raise ValueError(tr('O caminho já existe. Para editar, usa read_file e replace_text.', "The path already exists. To edit, use read_file and replace_text."))
            if path.rpartition('/')[0] not in self.folders:
                raise ValueError(tr('Escolhe uma pasta já existente no projeto.', "Choose an existing folder in this project."))
            content=args.get('content')
            if isinstance(content,str) and not content.endswith('\n'):
                content+='\n'
        else:
            raise ValueError(tr('Ferramenta indisponível no Programador.', "Tool unavailable in Developer mode."))
        if files._kind(path) not in files.TEXT:
            raise ValueError(tr('Escolhe um ficheiro de código ou texto.', "Choose a code or text file."))
        original=self.originals.get(path)
        if original and (not original.mode&0o200 or len(original.data)>files.MAX_WRITE):
            raise ValueError(tr('Ficheiro só de leitura ou maior do que 256 KiB.', "File is read-only or larger than 256 KiB."))
        if content==self.source.get(path) and path in self.edits:
            del self.edits[path]
        else:
            raw=original.data if original else None
            _,_,data=files._change(raw,content)
            if path in self.edits and self.edits[path]==content:
                raise ValueError(tr('A alteração já existe. Continua com o próximo ficheiro ou usa finish_changes.', "This change is already present. Continue to the next file or use finish_changes."))
            if len(data)+sum(len(t.encode()) for p,t in self.edits.items() if p!=path)>512*1024:
                raise ValueError(tr('A tarefa excede 512 KiB de texto alterado.', "This task exceeds 512 KiB of changed text."))
            self.edits[path]=content
        self.edit_count+=1
        self.read.add(path)
        self.validated=None
        return tr('Alteração feita apenas na cópia. Ficheiros modificados: ', "Changed only in the copy. Modified files · ")+', '.join(self.edits)+tr('. Se terminaste, chama finish_changes agora.', ". If you are done, call finish_changes now.")

    def close(self):
        if self.tmp:
            self.tmp.cleanup()
            self.tmp=None

    def materialize(self):
        self.close()
        self.tmp=tempfile.TemporaryDirectory(prefix='orchard-dev-')
        self.stage=Path(self.tmp.name).resolve()
        for path in sorted(self.folders):
            (self.stage/path).mkdir(exist_ok=True)
        for path in self.originals.keys()|self.edits.keys():
            f=self.originals.get(path)
            data=f.data if f else None
            if path in self.edits:
                _,_,data=files._change(data,self.edits[path])
            target=self.stage/path
            with target.open('xb') as out:
                out.write(data)
                os.fchmod(out.fileno(),0o700 if f and f.mode&0o111 else 0o600)
        return self.stage

    @property
    def app(self):
        return self.stage/'build/Orchard AI.app'

    def verify_originals(self):
        if _scan(self.root)[:2]!=(self.originals,self.folders):
            raise ValueError(_conflict_message())

    def proposals(self):
        self.verify_originals()
        return [files.prepare_write(str(self.root),dict(path=p,content=text)) for p,text in self.edits.items()]

    def review(self):
        if self.validated!=self.edits:
            raise ValueError(tr('O código mudou. Volta a executar os testes.', "Code changed. Run the tests again."))
        self.pending=self.proposals()
        return [dict(path=p['path'],diff=p['diff'],created=not p['exists']) for p in self.pending]

    def apply(self,base):
        if self.validated!=self.edits or self.pending!=self.proposals():
            raise ValueError(_conflict_message())
        code_history.apply(base,str(self.root),self.pending)
