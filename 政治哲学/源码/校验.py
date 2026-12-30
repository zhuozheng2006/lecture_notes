"""用独立的分卷目录与分章源码核对最终目录、书签、页脚与链接。"""
from pathlib import Path
import re, sys
from 核验成品 import inspect, extract, require
name = '政治哲学-讲义'


def verify(root, pdf):
    root = Path(root)
    inputs = re.findall(r'\\input\{(正文/第\d+章[^{}]*\.tex)\}', (root/'分卷目录.tex').read_text())
    paths = sorted((root/'正文').glob('第*章*.tex'))
    require(inputs and [root/f for f in inputs] == paths, '分卷目录与章文件不一致')
    expected = []
    for n, path in enumerate(paths, 1):
        text = path.read_text()
        require(path.name.startswith(f'第{n:02}章') and r'\chapter{' in text and
                text.count(r'\begin{chapterreview}') == 1 and text.count(r'\begin{furtherreading}') == 1,
                str(path)+' 回次、回顾或原著阅读不完整')
        keys = re.findall(r'\\label\{sec:(\d+\.\d+)\}', text)
        require(keys and keys == [f'{n}.{k+1}' for k in range(len(keys))], str(path)+' 节号不连贯')
        expected += keys
    toc = pdf.with_suffix('.toc')
    if toc.exists():
        rows = re.findall(r'\\contentsline\s*\{section\}.*\}\{(\d+)\}\{section\.(\d+\.\d+)\}', toc.read_text())
        index = {key:int(page)+1 for page,key in rows}
    else:
        marks, pages = extract(pdf)
        index = {key[8:]:p for title,key,p,y in marks if re.fullmatch(r'section\.\d+\.\d+', key)}
    require(list(index) == expected, '源码和书签的节号不一致')
    inspect(pdf, index)


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    verify(root, Path(sys.argv[1]).resolve() if len(sys.argv)>1 else root.parents[1]/(name+'.pdf'))
