# coding: utf-8
"""编译入口 --final 专用。已排稳的双向页码，连续三次实编，末两轮必须相同。"""
from 双册 import *
import hashlib
def check():
    summary={}
    for i,nm in enumerate(names):
        cycles=[]
        for j in (1,2,3):
            log=B/(nm+f'-第{j}轮.txt')
            with log.open('w') as f:
                subprocess.run(['xelatex','-no-shell-escape','-no-pdf','-synctex=1','-interaction=nonstopmode','-halt-on-error','-file-line-error','-output-directory=.build',nm+'.tex'],stdout=f,stderr=subprocess.STDOUT,check=True)
            stamp={s:hashlib.sha256((B/(nm+s)).read_bytes()).hexdigest() for s in ['.aux','.toc']}
            cycles.append(stamp);print(nm,j,stamp['.aux'][:16],flush=True)
            assert not cross(i),nm+' 页码有变化，需重新运行编译脚本'
        assert cycles[-1]==cycles[-2]
        s=(B/(nm+'.log')).read_text()
        assert not re.search(r'Missing character:|LaTeX Error:|Overfull \\[hv]box|multiply defined|undefined references|undefined on input line|duplicate destination|Rerun to get',s)
        with (B/(nm+'-转印.txt')).open('w') as f:
            subprocess.run(['xdvipdfmx','-E','-o',str(B/(nm+'.pdf')),str(B/(nm+'.xdv'))],stdout=f,stderr=subprocess.STDOUT,check=True)
        t=(B/(nm+'-转印.txt')).read_text()
        assert 'already defined' not in t
        summary[nm]=dict(最后三轮=cycles,末两轮一致=True,Underfull=len(re.findall(r'Underfull \\[hv]box',s)),SHA256=hashlib.sha256((B/(nm+'.pdf')).read_bytes()).hexdigest())
    (U.parent/'三轮复编.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
if __name__=='__main__':check()
