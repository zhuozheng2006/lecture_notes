"""在当前源码目录编好详版后，按详版的分卷、回目、节号与 PDF 页序同步复习册。"""
import re
import subprocess
from pathlib import Path
base=Path(__file__).resolve().parent
r=base/'复习'
entry=base/'代数学I-修订版.tex'
toc=entry.with_suffix('.toc').read_text()
# 读取实际 PDF 页脚，卷首页增减时也按文件的物理页跳转。
pdf=subprocess.check_output(['mutool','draw','-q','-F','txt','-o','-',str(entry.with_suffix('.pdf'))],encoding='utf-8')
printed={}
sheets=pdf.rstrip('\n').split('\f')
if sheets and not sheets[-1].strip():
    sheets.pop()
# 总封面、前言两页和课程扉页在目录前，卷名页单列。
for pos,sheet in enumerate(sheets[4:],5):
    lines=sheet.strip().splitlines()
    if lines and re.fullmatch(r'卷[一二三四五六七八九十]+',lines[0].replace(' ','')) and not lines[-1].strip().isdecimal():
        continue
    number=lines[-1].replace(' ','') if lines else ''
    if not number.isdecimal() or number in printed:
        raise ValueError(f'详版物理第 {pos} 页的页脚缺失或重号')
    printed[number]=pos
pages={k:printed[n] for n,k in re.findall(r'\}\{(\d+)\}\{section\.(\d+\.\d+)\}',toc)}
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
# 卷题与首回由 course-notes-style 共同留页，目录按实际行高自然分页。
(r/'分回目录.tex').write_text('\n'.join(chapters)+'\n')
(r/'分节索引.tex').write_text('\n'.join(index)+'\n')
(r/'页码.tex').write_text(''.join(r'\expandafter\def\csname RefDetail'+k+r'\endcsname{'+str(n)+'}\n' for k,n in pages.items()))
print('已核对',sum(x.startswith(r'\chapter') for x in chapters),'回',len(sections),'节')
