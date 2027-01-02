"""Verificação de releases estáveis no repositório fixo. Só a aprovação instala."""
import hashlib
import http.client
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
from urllib.parse import urlsplit
import zipfile

import versions
import vault

from orchard_language import tr


CURRENT='4.1.0'
_REPO='pereira-andre/Orchard-AI'
_BASE='/repos/'+_REPO+'/releases/'
_MAX=512*1024**2
_ERROR=('Não consegui verificar a versão. Confirma o acesso ao repositório e a ligação ao GitHub.',
          'Could not check the version. Check repository access and your connection to GitHub.')
_UNSAFE=('O pacote é incompatível ou mudou. A aplicação atual mantém-se.',
           'The package is incompatible or changed. The current app was preserved.')
_VERSION=re.compile(r'v([0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6})')
_ASSET_HOSTS=('release-assets.githubusercontent.com','objects.githubusercontent.com','github-releases.githubusercontent.com')


def _check(test,reason=None):
    if not test:
        raise ValueError(reason if reason is not None else tr(*_UNSAFE))


def client():
    if os.name=='nt':
        choices=(Path(os.environ.get('ProgramFiles',r'C:\Program Files'))/'GitHub CLI/gh.exe',)
    else:
        choices=map(Path,('/opt/homebrew/bin/gh','/usr/bin/gh','/usr/local/bin/gh'))
    for binary in choices:
        try:
            if not binary.is_absolute() or not binary.is_file() or not os.access(binary,os.X_OK):
                continue
            if os.name!='nt' and (binary.stat().st_uid not in (0,os.getuid()) or binary.stat().st_mode & 0o022):
                continue
            return str(binary)
        except OSError:
            pass
    return ''


def _copy(response,out,limit):
    deadline=time.monotonic()+300
    received=0
    while part:=response.read(262144):
        received+=len(part)
        _check(received<=limit and time.monotonic()<deadline,tr(*_ERROR))
        out.write(part)


def _api(path,credential,out,limit):
    _check(path=='latest' or re.fullmatch('assets/[0-9]+',path),tr(*_ERROR))
    route=_BASE+path
    accept='application/vnd.github+json' if path=='latest' else 'application/octet-stream'
    if not credential:
        cli=client()
        _check(cli,tr('Configura a GitHub CLI ou indica um token de leitura para esta consulta.',
                      'Set up the GitHub CLI or provide a read token for this check.'))
        env=dict(os.environ,GH_PROMPT_DISABLED='1',GH_NO_UPDATE_NOTIFIER='1',GH_PAGER='cat')
        subprocess.run([cli,'api','--hostname','github.com','--method','GET','-H','Accept: '+accept,route],
                       cwd=Path.home(),env=env,stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                       stdout=out,check=True,timeout=40 if path=='latest' else 300)
        _check(out.tell()<=limit,tr(*_ERROR))
        return
    _check(isinstance(credential,str) and re.fullmatch('[A-Za-z0-9_]{20,250}',credential),
           tr('Indica um token de leitura válido.', 'Enter a valid read token.'))
    # Nunca enviar a chave ao domínio temporário de transferência de ficheiros.
    headers={'Authorization':'Bearer '+credential,'Accept':accept,'User-Agent':'Orchard-AI/'+CURRENT}
    host='api.github.com'
    for attempt in range(2):
        conn=http.client.HTTPSConnection(host,timeout=25)
        try:
            conn.request('GET',route,headers=headers)
            with conn.getresponse() as response:
                if response.status==200:
                    _copy(response,out,limit)
                    return
                _check(not attempt and response.status==302 and path!='latest',tr(*_ERROR))
                url=urlsplit(response.headers['Location'])
                _check(url.scheme=='https' and url.netloc in _ASSET_HOSTS and url.path.startswith('/'),tr(*_ERROR))
                host=url.netloc
                route=url.path+('?' + url.query if url.query else '')
                headers={'User-Agent':'Orchard-AI/'+CURRENT}
        finally:
            conn.close()


def _descriptor(data):
    tag=_VERSION.fullmatch(data.get('tag_name',''))
    _check(tag and data.get('draft') is False and data.get('prerelease') is False,tr(*_ERROR))
    version=tag[1]
    if tuple(map(int,version.split('.')))<=tuple(map(int,CURRENT.split('.'))):
        return None
    suffix={'darwin':'Mac-arm64.zip','linux':'Linux-x64.tar.gz','win32':'Windows-x64.zip'}[sys.platform]
    name='Orchard-AI-'+version+'-'+suffix
    rows=[row for row in data['assets'] if row.get('name')==name and row.get('state')=='uploaded']
    _check(len(rows)==1,tr('A nova versão ainda não tem um pacote para este sistema.',
                           'The new version has no package for this platform yet.'))
    asset=rows[0]
    _check(type(asset['size']) is int and 0<asset['size']<=_MAX and type(asset['id']) is int and asset['id']>0)
    _check(re.fullmatch('sha256:[a-f0-9]{64}',asset.get('digest') or ''),
           tr('O GitHub não indica a soma SHA-256 do pacote. A instalação foi bloqueada.',
              'GitHub did not provide the package SHA-256 checksum. Installation blocked.'))
    return dict(name=name,version=version,id=asset['id'],size=asset['size'],sha=asset['digest'][7:])


def latest(credential):
    try:
        with tempfile.TemporaryFile() as out:
            _api('latest',credential,out,4*1024**2)
            out.seek(0)
            data=json.load(out)
    except Exception:
        raise ValueError(tr(*_ERROR)) from None
    return _descriptor(data)


def _verify(src,plan):
    _check(os.fstat(src.fileno()).st_size==plan['size'])
    src.seek(0)
    _check(hashlib.file_digest(src,'sha256').hexdigest()==plan['sha'])
    src.seek(0)


def download(base,plan,credential):
    _check(shutil.disk_usage(base).free>plan['size']*4+100*1024**2,
           tr('Liberta espaço no disco antes de transferir a atualização.', 'Free up disk space before downloading the update.'))
    with tempfile.NamedTemporaryFile(dir=base,prefix='.atualizar-',delete=False) as out:
        path=Path(out.name)
        try:
            _api('assets/'+str(plan['id']),credential,out,plan['size'])
            out.flush()
            os.fsync(out.fileno())
            _verify(out,plan)
            out.close()
            plan['stamp']=vault._stamp(path.lstat())
            plan['path']=path
            plan['expires']=time.monotonic()+900
        except Exception:
            out.close()
            path.unlink(missing_ok=True)
            raise ValueError(tr(*_ERROR)) from None
    return tr('Pacote recebido e soma SHA-256 confirmada. Revê a versão para instalar.',
              'Package downloaded and SHA-256 checksum verified. Review the version before installing.')


def discard(plan):
    if plan and plan.get('path'):
        try:
            path=plan['path']
            if vault._stamp(path.lstat())==plan['stamp']:
                path.unlink()
        except (OSError,ValueError):
            pass


def _name(name,root):
    parts=PurePosixPath(name).parts
    _check(parts and parts[0]==root and '..' not in parts and '\\' not in name and ':' not in name
           and all(p and p.rstrip('. ')==p and not re.fullmatch(
               r'(?:con|nul|aux|prn|com[0-9]|lpt[0-9])(?:\..*)?',p,re.I) for p in parts))
    return parts


def _pc_extract(src,stage):
    total=count=0
    windows=sys.platform=='win32'
    if windows:
        with zipfile.ZipFile(src) as z:
            for info in z.infolist():
                parts=_name(info.filename,'OrchardAI')
                count+=1
                total+=info.file_size
                _check(count<=15000 and total<=2*1024**3 and not stat.S_ISLNK(info.external_attr>>16))
                if info.is_dir():
                    continue
                target=stage.joinpath(*parts)
                target.parent.mkdir(parents=True,exist_ok=True)
                with z.open(info) as inp,target.open('xb') as out:
                    shutil.copyfileobj(inp,out)
    else:
        with tarfile.open(fileobj=src,mode='r:gz') as archive:
            for info in archive:
                _name(info.name,'OrchardAI')
                total+=info.size
                count+=1
                _check(count<=15000 and total<=2*1024**3)
                if info.issym():
                    _check(info.name.startswith('OrchardAI/resources/backend/_internal/') and
                           not info.linkname.startswith('/') and '..' not in PurePosixPath(info.linkname).parts)
                else:
                    _check(info.isdir() or info.isfile())
                archive.extract(info,path=stage,filter='data')
    bundle=stage/'OrchardAI'
    ext='.exe' if windows else ''
    for record in ('OrchardAI'+ext,'resources/backend/OrchardService'+ext,'resources/app/package.json'):
        file=bundle/record
        _check(file.is_file() and not file.is_symlink() and file.resolve()==file)
    return bundle


def _mac_install(src,base,plan):
    with tempfile.TemporaryDirectory(dir=base) as folder:
        # ditto preserva o modo e a assinatura. A cópia verificada nunca é executada aqui.
        tmp=Path(folder)
        archive=tmp/'release.zip'
        with archive.open('xb') as out:
            shutil.copyfileobj(src,out)
        with archive.open('rb') as check:
            _verify(check,plan)
            with zipfile.ZipFile(check) as z:
                _check(len(z.infolist())<2048 and sum(i.file_size for i in z.infolist())<128*1024**2)
                for item in z.infolist():
                    _name(item.filename,'__MACOSX' if item.filename.startswith('__MACOSX/') else 'Orchard AI.app')
                    _check(not stat.S_ISLNK(item.external_attr>>16))
        subprocess.run(['/usr/bin/ditto','-x','-k',archive,tmp],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL,check=True,timeout=40)
        app=tmp/'Orchard AI.app'
        versions.validate(app)
        _check(versions._info(app).startswith('Orchard AI '+plan['version']+' ·'))
        return versions.install(app,versions.digest(app),base)


def install(base,plan,reveal):
    path=plan['path']
    try:
        _check(path.parent==base and vault._stamp(path.lstat())==plan['stamp'])
        with path.open('rb') as src:
            _check(vault._stamp(os.fstat(src.fileno()))==plan['stamp'])
            _verify(src,plan)
            if sys.platform=='darwin' and not getattr(sys,'frozen',False):
                return _mac_install(src,base,plan)
            # O PC usa uma pasta portátil independente para conservar a edição anterior.
            with tempfile.TemporaryDirectory(dir=base) as tmp:
                bundle=_pc_extract(src,Path(tmp))
                info=json.loads((bundle/'resources/app/package.json').read_text(encoding='utf-8'))
                _check(info.get('name')=='orchard-ai' and info.get('version')==plan['version'])
                destination=base/('Orchard-AI-'+plan['version'])
                _check(not os.path.lexists(destination),tr('Esta versão já tem uma pasta local. Confere a instalação.',
                                     'A local folder already exists for this version. Check your installation.'))
                bundle.rename(destination)
        reveal(destination)
        return tr('Nova versão em ', 'New version in ')+str(destination)+tr('. Fecha a atual e abre OrchardAI na nova pasta. Podes regressar à pasta anterior.',
                                     '. Close this version and open OrchardAI in the new folder. You can return to the previous folder.')
    finally:
        discard(plan)
