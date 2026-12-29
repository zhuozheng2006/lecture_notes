#!/usr/bin/env python3
import re,sys
from pathlib import Path
from 核验成品 import inspect, extract
name='国外社会学学说（上）-讲义'
def verify(root,pdf):
 toc=pdf.with_suffix('.toc')
 chapters=sorted((root/'正文').glob('第*章-*.tex'))
 expected=[]
 for n,c in enumerate(chapters,1):
  s=c.read_text()
  title=re.search(r'\\chapter\{([^{}]+)\}',s)
  assert title and title[1].strip() and '\\quad' not in title[1] and r'\begin{chapterreview}' in s,c
  keys=re.findall(r'\\label\{sec:(\d+\.\d+)\}',s)
  assert keys==[f'{n}.{k+1}' for k in range(len(keys))] and keys,c
  expected.extend(keys)
 assert len(chapters)==15 and len(expected)==127
 if toc.exists():
  rows=re.findall(r'\\contentsline\s*\{section\}.*\}\{(\d+)\}\{section\.(\d+\.\d+)\}',toc.read_text())
  index={key:int(page)+1 for page,key in rows}
 else:
  marks,pages=extract(pdf)
  index={key[8:]:p for title,key,p,y in marks if re.fullmatch(r'section\.\d+\.\d+',key)}
 assert list(index)==expected
 inspect(pdf,index)
if __name__=='__main__':
 root=Path(__file__).resolve().parent
 verify(root,Path(sys.argv[1]).resolve() if len(sys.argv)>1 else root.parents[1]/(name+'.pdf'))
