#!/usr/bin/env python3
"""单册独立构建。python3 -B 编译.py [输出目录] [--keep]"""
import argparse,shutil,subprocess,tempfile,re
from pathlib import Path
from 校验 import name,verify
src=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument('out',nargs='?',default=str(src.parents[1]))
parser.add_argument('--keep',action='store_true',help='保留核对用构建目录')
args=parser.parse_args()
dest=Path(args.out).resolve()
folder=Path(tempfile.mkdtemp(prefix='sociology-'))
print(folder,flush=True)
for file in src.rglob('*'):
 if file.suffix.lower() in {'.tex','.sty','.cmap','.png','.jpg','.jpeg'}:
  p=folder/file.relative_to(src)
  p.parent.mkdir(exist_ok=True,parents=True);shutil.copyfile(file,p)
state=None
for i in range(1,6):
 run=folder/f'run{i}.txt'
 with run.open('w') as out:
  subprocess.run(['xelatex','-no-shell-escape','-halt-on-error','-file-line-error','-interaction=nonstopmode','-recorder',name+'.tex'],cwd=folder,stdout=out,stderr=subprocess.STDOUT,check=True)
 log=(folder/(name+'.log')).read_text(errors='ignore')
 current=[(folder/(name+e)).read_bytes() for e in ('.aux','.toc')]
 print('第',i,'遍',flush=True)
 if state==current and i>=3 and not re.search('Rerun to get|Label.s. may have changed',log):break
 state=current
else:raise SystemExit('索引或交叉引用尚未稳定')
issues=re.findall(r'^.*(?:Missing character|Overfull \\[hv]box|undefined reference|There were undefined|Font Warning|multiply defined|Token not allowed|LaTeX Error).*$',log,re.I|re.M)
if issues:raise SystemExit('\n'.join(issues[:12]))
pdf=folder/(name+'.pdf')
verify(folder,pdf)
dest.mkdir(exist_ok=True,parents=True)
with tempfile.NamedTemporaryFile(dir=dest,delete=False) as f:
 with pdf.open('rb') as source:shutil.copyfileobj(source,f)
Path(f.name).chmod(0o644)
Path(f.name).replace(dest/pdf.name)
print(dest/pdf.name)
if not args.keep:shutil.rmtree(folder)
