from pathlib import Path
import os,subprocess,re,json,shutil,sys
U=Path(__file__).resolve().parent
B=U/'.build'
B.mkdir(exist_ok=True)
os.chdir(U)
names=['数学分析-讲义','数学分析-复习讲义']
source=[l.split('\t') for l in (U/'节号.tsv').read_text().splitlines()[1:]]
def extract(i):
    p=B/(names[i]+'.aux')
    if not p.exists():return {}
    tag='ma' if i==0 else 'rs'
    return dict(re.findall(r'^\\newlabel\{'+tag+r':([\d.]+)\}\{\{[^}]*\}\{(\d+)\}',p.read_text(),re.M))
def cross(i):
    target=names[i]+'.pdf'
    f=U/['指向详版.tex','指向复习.tex'][i]
    m=extract(i)
    if not m:
        # 网页索引按 PDF 物理页跳转，不能拿它来初始化印刷页码。
        if f.exists():
            m=dict(re.findall(r'\\csname RefDetail([\d.]+)\\endcsname\{(\d+)\}',f.read_text()))
        if not m:
            m={g:'1' for _,_,g,_ in source}  # 首轮后由 .aux 中的真实页码覆盖。
    assert [g for k,o,g,t in source]==list(m),(i,len(m))
    out=r'\def\RefFileBytes{'+target.encode().hex()+'}\n'+r'\def\RefFileName{feff'+target.encode('utf-16-be').hex()+'}\n'
    out+=''.join(r'\expandafter\def\csname RefDetail'+g+r'\endcsname{'+m[g]+'}\n' for g in m)
    if f.exists() and f.read_text()==out:return False
    f.write_text(out)
    return True
def compile_pair():
    for i in (0,1):cross(i)
    for round in range(5):
        dirty=False
        for i in (0,1):
            log=B/(names[i]+'-运行日志.txt')
            with log.open('w') as f:
                r=subprocess.run(['latexmk','-norc','-xelatex','-synctex=1','-halt-on-error','-interaction=nonstopmode','-file-line-error','-outdir=.build',names[i]+'.tex'],stdout=f,stderr=subprocess.STDOUT)
            if r.returncode or re.search('xdvipdfmx:warning: Object .* already defined',log.read_text()):
                print(log.read_text()[-1800:]);raise SystemExit(1)
            updated=cross(i);print(names[i],len(extract(i)),'页码变化' if updated else '页码稳定',flush=True)
            if i==1:dirty=updated
        if not dirty:break
    else:raise ValueError('页码未稳定')
    for name in names:
        log=(B/(name+'.log')).read_text()
        defects=re.findall(r'^.*(?:Missing character:|LaTeX Error:|Overfull \\[hv]box|multiply defined|undefined references|undefined on input line|duplicate destination).*$',log,re.M)
        if defects:raise ValueError(name+' '+str(defects[:12]))
if __name__=='__main__':compile_pair()
