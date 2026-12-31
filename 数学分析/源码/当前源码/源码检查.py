from 双册 import *
def tex(p):
    return "\n".join(re.match(r"(?:\\.|[^\\%])*",l)[0] for l in p.read_text().splitlines())
def require(v,s):
    if not v:raise ValueError(s)
def check():
    paths=sorted(Path("正文").glob("第*章*.tex"))
    reviews=sorted(Path("复习").glob("[0-9][0-9].tex"))
    assert len(paths)==len(reviews)==23
    detail=[];topics=[]
    for k,(p,r) in enumerate(zip(paths,reviews),1):
        s,t=tex(p),tex(r)
        ch=re.search(r'\\chapter\{([^{}]+)\}',s)[1]
        a,b=ch.split(r"\quad ")
        assert len(a)==len(b),(p,ch)
        assert s.count(r"\BookSection{") and s.count(r"\BookSection{")==t.count(r"\Topic{")
        sec=re.findall(r'\\BookSection\{([\d.]+)\}',s)
        units=re.findall(r'\\begin\{RefUnit\}\{([\d.]+)\}',t)
        topic=re.findall(r'\\Topic\{([\d.]+)\}',t)
        assert sec==units==topic==[f'{k}.{i+1}' for i in range(len(sec))],p
        assert len(sec)==t.count(r"\end{RefUnit}")
        detail+=sec;topics+=topic
    assert detail==topics==[v[2] for v in source]
    for p in [Path("数学分析-讲义.tex"),Path("数学分析-复习讲义.tex"),Path('共用.tex'),Path('双册.py'),Path("分卷目录.tex"),Path("复习/分回目录.tex")]:
        assert not re.search(r'addtocontents\{toc\}\{\\protect\\newpage',p.read_text()),p
    for path in reviews+[Path("复习/速查.tex")]:
        assert set(re.findall(r'\\See\{(.*?)\}',tex(path)))<=set(topics)
    print('已核两册 23 回、136 个节号、回目、复习单元和速查指向。')
def check_text():
    problems, quotes = [], set()
    for path in sorted(Path(".").rglob("*.tex")):
        if any(p.startswith((".", "_")) for p in path.parts):
            continue
        code = tex(path)
        display = False
        quotes.update(re.findall("[「“]", code))
        for n, line in enumerate(code.splitlines(), 1):
            if re.search(r"\\\[|\\begin\{(?:align|gather|equation|eqnarray|multline|displaymath)\*?\}", line):
                display = True
            plain = re.sub(r"\$[^$]*\$", "$", line)
            plain=re.sub(r'(?<=\[)black!\d+(?=[,\]])|(?<=fill=)black!\d+(?=[,\]])','gray',plain)
            rules = [
                ("歧义感叹号", re.search(r"(?:[0-9a-zA-Z]|[0-9a-zA-Z$][)）}]?)\s*[!！]", plain) and not display),
                ("行间公式末尾疑为感叹号，阶乘可写成 {n!}", display and re.search(
                    r"(?<!\\)[!！]\s*(?:$|\\\\|\\\]|\\end\{)", line)),
                ("圆圈数字", re.search(r"[\u2460-\u24ff\u3251-\u32bf]", line)),
                ("课堂元叙事", re.search(r"老师[说讲写又]|左板|右板|这段录像|前一段录像|录像[中里]|手记补|板书上|黑板上|播放器时间|课间讲|片尾讲", line)),
                ("局部覆写行段距", re.search(r"\\(?:linespread|parskip)\b", line)),
            ]
            problems.extend(f"{path}:{n} {label}　{line.strip()[:68]}" for label, hit in rules if hit)
            if re.search(r"\\\]|\\end\{(?:align|gather|equation|eqnarray|multline|displaymath)\*?\}", line):
                display = False
    require(not problems, "\n".join(problems[:30]))
    if len(quotes) > 1:
        print("提示　全书同时出现两种中文引号，请逐项确认是否为嵌套。")



if __name__=="__main__":check();check_text()
