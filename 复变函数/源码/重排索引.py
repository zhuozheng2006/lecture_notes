"""在当前源码目录编好详版后，按详版的分卷、回目、节号与 PDF 页序同步复习册。"""
import re
from pathlib import Path
base=Path(__file__).resolve().parent
r=base/'复习'
entry=base/'复变函数-修订版-排印.tex'
toc=entry.with_suffix('.toc').read_text()
pages={k:int(n)+1 for n,k in re.findall(r'\}\{(\d+)\}\{section\.(\d+\.\d+)\}',toc)}
listing=base/'分卷目录.tex' if (base/'分卷目录.tex').exists() else entry
chapters=[]
sections=[]
index=['% 从详版的章节源码生成。复习讲义调用同名标题，短题与关键词在注释中保留。']
for line in listing.read_text().splitlines():
    if line.startswith(r'\CourseVolume'):chapters.append(line)
    m=re.match(r'\\input\{((?:chapters|正文)/(?:第)?(\d+)[^}]+)\}',line.strip())
    if not m:continue
    path,num=m.groups()
    txt=(base/(path if path.endswith('.tex') else path+'.tex')).read_text()
    chapters.extend(re.findall(r'^\\CourseVolume[^\n]+',txt,re.M))
    chapters.append(re.search(r'^\\chapter\{[^}]+\}',txt,re.M)[0])
    chapters.append(r'\input{复习/'+num+'.tex}')
    body=(r/(num+'.tex')).read_text()
    units=re.findall(r'\\begin\{RefUnit\}\{([\d.]+)\}',body)
    matches=re.findall(r'\\Topic\{([\d.]+)\}\{([^}]+)\}(.*?)\\end\{RefUnit\}',body,re.S)
    assert [k for k,_,_ in matches]==units and units,num
    headings=re.findall(r'^\\section\{(.+)\}$',re.sub(r'\\label\{[^}]+\}', '',txt),re.M)
    assert len(headings)==len(units),(path,len(headings),len(units))
    for (key,title,section),heading in zip(matches,headings):
        index.append(r'\expandafter\def\csname RefTitle'+key+r'\endcsname{\ReviewHeading{'+key+'}{'+heading+'}}')
        sections.append(key)
        names=re.findall(r'\\Fact\{([^{}]+)\}',section)
        index.append('% '+key+' '+title+'　'+'、'.join(names))
assert sections==list(pages) and len(sections)==len(set(sections))
# 长目录在完整的分卷或章回前换页，避免末页只余几个节名。
if entry.name.startswith('复变函数-'):
    for prefix in (r'\CourseVolume{卷四}', r'\input{复习/06.tex}'):
        pos=next(i for i,line in enumerate(chapters) if line.startswith(prefix))
        chapters.insert(pos-int(prefix.startswith(r'\input')),r'\addtocontents{toc}{\protect\newpage}')
if entry.name.startswith('代数学I-'):
    pos=chapters.index(r'\input{复习/11.tex}')-1
    chapters.insert(pos,r'\addtocontents{toc}{\protect\newpage}')
if entry.name.startswith('实变函数-'):
    pos=chapters.index(r'\input{复习/17.tex}')-1
    chapters.insert(pos,r'\addtocontents{toc}{\protect\newpage}')
if entry.name.startswith('偏微分方程-'):
    pos=next(i for i,line in enumerate(chapters) if line.startswith(r'\CourseVolume{卷六}'))
    chapters.insert(pos,r'\addtocontents{toc}{\protect\newpage}')
(r/'分回目录.tex').write_text('\n'.join(chapters)+'\n')
(r/'分节索引.tex').write_text('\n'.join(index)+'\n')
(r/'页码.tex').write_text(''.join(r'\expandafter\def\csname RefDetail'+k+r'\endcsname{'+str(n)+'}\n' for k,n in pages.items()))
print('已核对',sum(x.startswith(r'\chapter') for x in chapters),'回',len(sections),'节')
