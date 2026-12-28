"""Exportações locais. OOXML sem macros ou relações externas. Tabelas de valores."""
import csv
from io import BytesIO, StringIO
import re
import textwrap
from xml.sax.saxutils import escape
import zipfile

from orchard_language import tr

NS='http://schemas.openxmlformats.org/'
REL=NS+'officeDocument/2006/relationships'
CT='application/vnd.openxmlformats-officedocument.'
FORMATS=('docx','xlsx','pptx','pdf','md','txt','html','svg','mmd','csv')


def cells(text):
    sample=text[:3000]
    delimiter=next((x for x in ('\t',';','|',',') if x in sample.splitlines()[0]),';')
    rows=[]
    for row in csv.reader(StringIO(text),delimiter=delimiter):
        if not row:continue
        if delimiter=='|':
            if row and not row[0].strip():row.pop(0)
            if row and not row[-1].strip():row.pop()
            if all(re.fullmatch(r':?-+:?',x.strip()) for x in row):continue
        if len(rows)>=4000 or len(row)>128 or any(len(c)>30000 for c in row):
            raise ValueError(tr('Usa até 4000 linhas, 128 colunas e 30 000 caracteres por célula.',
                                'Use up to 4,000 rows, 128 columns and 30,000 characters per cell.'))
        rows.append([x.strip() for x in row])
    if not rows:raise ValueError(tr('Indica os valores da tabela.', 'Enter table values.'))
    return rows


def rels(*items):
    return '<Relationships xmlns="'+NS+'package/2006/relationships">'+''.join(
        f'<Relationship Id="rId{i}" Type="{REL}/{kind}" Target="{path}"/>' for i,(kind,path) in enumerate(items,1))+'</Relationships>'


def office(fmt,text):
    output=BytesIO()
    types=[]
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
        def add(path,body,kind=''):
            z.writestr(path,'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'+body)
            if kind:types.append(f'<Override PartName="/{path}" ContentType="{CT}{kind}+xml"/>')
        if fmt=='docx':
            main='word/document.xml'
            lines=[]
            for n,line in enumerate(text.split('\n')):
                title=line.startswith('#') or n==0
                size=34 if n==0 else 27 if title else 22
                line=escape(line.lstrip('# ') if title else line)
                color='236246' if title else '202C27'
                bold='<w:b/>' if title else ''
                lines.append(f'<w:p><w:pPr><w:spacing w:after="140" w:line="300" w:lineRule="auto"/></w:pPr><w:r><w:rPr>{bold}<w:color w:val="{color}"/><w:sz w:val="{size}"/></w:rPr><w:t xml:space="preserve">{line}</w:t></w:r></w:p>')
            add(main,'<w:document xmlns:w="'+NS+'wordprocessingml/2006/main"><w:body>'+''.join(lines)+
                '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:bottom="1134" w:left="1248" w:right="1248" w:header="567" w:footer="567" w:gutter="0"/></w:sectPr></w:body></w:document>','wordprocessingml.document.main')
        elif fmt=='xlsx':
            main='xl/workbook.xml'
            ns=NS+'spreadsheetml/2006/main'
            def col(i):
                return (col((i-1)//26) if i>26 else '')+chr(65+(i-1)%26)
            rows=cells(text)
            lines=[]
            for idx,row in enumerate(rows,1):
                line=''
                for n,value in enumerate(row,1):
                    ref=col(n)+str(idx)
                    if idx>1 and re.fullmatch(r'-?(0|[1-9]\d{0,12})([,.]\d{1,5})?',value):
                        line+=f'<c r="{ref}"><v>{value.replace(",",".")}</v></c>'
                    else:
                        line+=f'<c r="{ref}" t="inlineStr"><is><t>{escape(value)}</t></is></c>'
                lines.append(f'<row r="{idx}">{line}</row>')
            count=max(map(len,rows))
            add(main,f'<workbook xmlns="{ns}" xmlns:r="{REL}"><sheets><sheet name="Orchard" sheetId="1" r:id="rId1"/></sheets></workbook>','spreadsheetml.sheet.main')
            add('xl/_rels/workbook.xml.rels',rels(('worksheet','worksheets/sheet1.xml')))
            add('xl/worksheets/sheet1.xml',f'<worksheet xmlns="{ns}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols><col min="1" max="{count}" width="26" customWidth="1"/></cols><sheetData>'+''.join(lines)+f'</sheetData><autoFilter ref="A1:{col(count)}{len(rows)}"/></worksheet>','spreadsheetml.worksheet')
        else:
            main='ppt/presentation.xml'
            ns=f'xmlns:p="{NS}presentationml/2006/main" xmlns:a="{NS}drawingml/2006/main" xmlns:r="{REL}"'
            tree='<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>'
            slides=[]
            for block in re.split(r'(?m)^\s*---\s*$|(?=^#{1,2} )',text):
                if not block.strip():continue
                lines=block.strip().splitlines()
                title=lines.pop(0).lstrip('# ')
                body=textwrap.wrap(title[65:],68) if len(title)>65 else []
                for line in lines:body.extend(textwrap.wrap(line,68) or [''])
                for i in range(0,max(1,len(body)),9):
                    slides.append((title[:65],body[i:i+9]))
            if not 1<=len(slides)<=100:raise ValueError(tr('A apresentação pode ter entre 1 e 100 diapositivos.', 'A presentation must have 1 to 100 slides.'))
            language=tr('pt-PT', 'en-US')
            def shape(n,top,height,content,size,color):
                paras=''.join(f'<a:p><a:r><a:rPr lang="{language}" sz="{size}" b="{int(n==2)}"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill><a:latin typeface="Aptos"/></a:rPr><a:t>{escape(x)}</a:t></a:r></a:p>' for x in content)
                return f'<p:sp><p:nvSpPr><p:cNvPr id="{n}" name="{tr("Texto", "Text")} {n}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="720000" y="{top}"/><a:ext cx="10752000" cy="{height}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr><p:txBody><a:bodyPr><a:normAutofit/></a:bodyPr><a:lstStyle/>{paras}</p:txBody></p:sp>'
            ids=''
            for i,(title,body) in enumerate(slides,1):
                ids+=f'<p:sldId id="{255+i}" r:id="rId{i+1}"/>'
                shapes=shape(2,450000,1340000,[title],3350,'236246')+shape(3,1890000,4200000,body or [''],2100,'202C27')+shape(4,6240000,390000,[f'{i:02}   /   {len(slides):02}'],1250,'577463')
                add(f'ppt/slides/slide{i}.xml',f'<p:sld {ns}><p:cSld><p:spTree>{tree}{shapes}</p:spTree></p:cSld></p:sld>','presentationml.slide')
                add(f'ppt/slides/_rels/slide{i}.xml.rels',rels(('slideLayout','../slideLayouts/slideLayout1.xml')))
            add(main,f'<p:presentation {ns}><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:sldIdLst>{ids}</p:sldIdLst><p:sldSz cx="12192000" cy="6858000"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>','presentationml.presentation.main')
            add('ppt/_rels/presentation.xml.rels',rels(('slideMaster','slideMasters/slideMaster1.xml'),*(('slide',f'slides/slide{i}.xml') for i in range(1,len(slides)+1))))
            add('ppt/slideLayouts/slideLayout1.xml',f'<p:sldLayout {ns} type="blank"><p:cSld name="Orchard"><p:spTree>{tree}</p:spTree></p:cSld></p:sldLayout>','presentationml.slideLayout')
            add('ppt/slideLayouts/_rels/slideLayout1.xml.rels',rels(('slideMaster','../slideMasters/slideMaster1.xml')))
            add('ppt/slideMasters/slideMaster1.xml',f'<p:sldMaster {ns}><p:cSld><p:spTree>{tree}</p:spTree></p:cSld><p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/><p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>','presentationml.slideMaster')
            add('ppt/slideMasters/_rels/slideMaster1.xml.rels',rels(('slideLayout','../slideLayouts/slideLayout1.xml'),('theme','../theme/theme1.xml')))
            colors=''.join(f'<a:{tag}><a:srgbClr val="{val}"/></a:{tag}>' for tag,val in zip('dk1 lt1 dk2 lt2 accent1 accent2 accent3 accent4 accent5 accent6 hlink folHlink'.split(),'202C27 FFFFFF 236246 F4F7F1 236246 F29A42 517C89 698157 984E49 655985 236246 577463'.split()))
            fonts=''.join(f'<a:{k}Font><a:latin typeface="Aptos"/><a:ea typeface=""/><a:cs typeface=""/></a:{k}Font>' for k in ('major','minor'))
            fill='<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
            line='<a:ln w="12700">'+fill+'</a:ln>'
            effect='<a:effectStyle><a:effectLst/></a:effectStyle>'
            add('ppt/theme/theme1.xml',f'<a:theme {ns} name="Orchard"><a:themeElements><a:clrScheme name="Orchard">{colors}</a:clrScheme><a:fontScheme name="Orchard">{fonts}</a:fontScheme><a:fmtScheme name="Orchard"><a:fillStyleLst>{fill*3}</a:fillStyleLst><a:lnStyleLst>{line*3}</a:lnStyleLst><a:effectStyleLst>{effect*3}</a:effectStyleLst><a:bgFillStyleLst>{fill*3}</a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>','theme')
        add('_rels/.rels',rels(('officeDocument',main)))
        add('[Content_Types].xml','<Types xmlns="'+NS+'package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'+''.join(types)+'</Types>')
    return output.getvalue()


def pdf(text):
    lines=[]
    for line in text.splitlines():lines.extend(textwrap.wrap(line,78) or [''])
    if len(lines)>4800:raise ValueError(tr('Usa um relatório mais curto, até 100 páginas.',
                                     'Use a shorter report of up to 100 pages.'))
    def string(line):
        try:return line.encode('cp1252').hex()
        except UnicodeError:raise ValueError(tr('Para texto fora do alfabeto ocidental ou emoji, escolhe Word ou Markdown.',
                                     'Choose Word or Markdown for text outside the Western alphabet or for emoji.')) from None
    objs=['<< /Type /Catalog /Pages 2 0 R >>','', '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>']
    pages=[]
    for start in range(0,len(lines),48):
        i=len(objs)+1
        pages.append(f'{i} 0 R')
        commands=['0.14 0.39 0.27 rg 48 795 495 2 re f','BT /F1 10 Tf 48 773 Td 15 TL']
        for line in lines[start:start+48]:
            commands.append(('0.14 0.39 0.27' if line.startswith('#') else '0.13 0.17 0.15')+f' rg <{string(line)}> Tj T*')
        commands.append(f'ET BT /F1 9 Tf 48 32 Td (Orchard AI    /    {len(pages)}) Tj ET')
        stream='\n'.join(commands)+'\n'
        objs.extend([f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents {i+1} 0 R >>',f'<< /Length {len(stream)} >>\nstream\n{stream}endstream'])
    objs[1]='<< /Type /Pages /Count '+str(len(pages))+' /Kids ['+' '.join(pages)+'] >>'
    data=bytearray(b'%PDF-1.4\n')
    refs='0000000000 65535 f \n'
    for i,obj in enumerate(objs,1):
        refs+=f'{len(data):010d} 00000 n \n'
        data.extend(f'{i} 0 obj\n{obj}\nendobj\n'.encode())
    data.extend(f'xref\n0 {len(objs)+1}\n{refs}trailer\n<< /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{len(data)}\n%%EOF\n'.encode())
    return bytes(data)


def export(fmt,text):
    if (fmt not in FORMATS or not isinstance(text,str) or not text.strip() or len(text)>120000
            or re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]',text)):
        raise ValueError(tr('Indica um formato e um conteúdo válido com até 120 000 caracteres.',
                            'Choose a format and provide valid content of up to 120,000 characters.'))
    if fmt in ('docx','xlsx','pptx'):return office(fmt,text)
    if fmt=='pdf':return pdf(text)
    if fmt=='csv':
        stream=StringIO()
        csv.writer(stream,delimiter=';').writerows([["'"+x if x.startswith(('=','+','-','@')) else x for x in row] for row in cells(text)])
        return stream.getvalue().encode('utf-8-sig')
    return text.encode('utf-8')
