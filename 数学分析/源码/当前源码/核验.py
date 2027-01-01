#!/usr/bin/env python3
"""用课程模版核验两册的 PDF 目录、书签、选读和页码。"""
import json
from pathlib import Path
import re
import subprocess
import sys,hashlib,shutil
import tempfile


# 由 MuPDF 解析对象流、命名目标和页面坐标，不在 PDF 字节串中搜索链接。
# 每页输出一行。物理页统一从 1 起算，坐标从左上角起算，单位为点。
EXTRACT = r"""
var doc = new PDFDocument(scriptArgs[0]), marks = [], files = [];
function dest(uri) {
    var d = doc.resolveLinkDestination(uri);
    return [decodeURIComponent(uri.replace(/^#nameddest=/, "")), d.page+1, d.y];
}
function outline(items) {
    (items || []).forEach(function(b) {
        marks.push([b.title].concat(dest(b.uri || "")));
        outline(b.down);
    });
}
outline(doc.loadOutline());
for (var i=1; i<doc.countObjects(); i++) {
    var o = doc.newIndirect(i,0).resolve();
    if (o && o.isDictionary() && (o.EF || o.AF || o.EmbeddedFiles ||
        String(o.Type)=="/EmbeddedFile" || String(o.Subtype)=="/FileAttachment"))
        files.push(i);
}
print(JSON.stringify([marks, files]));
function bytes(s) { return s && s.isString() ? s.asByteString() : []; }
for (var n=0; n<doc.countPages(); n++) {
    var page=doc.loadPage(n), lines=[], links=[], remote=[], a=page.getObject().Annots;
    JSON.parse(page.toStructuredText().asJSON(1)).blocks.forEach(function(b) {
        (b.lines || []).forEach(function(l) {
            var r=l.bbox;
            lines.push([r.x+r.w/2, r.y+r.h/2, l.text]);
        });
    });
    for (var j=0; a && j<a.length; j++) {
        var item=a[j], act=item.A;
        if (!act || String(act.S)!="/GoToR") continue;
        var rect=[0,1,2,3].map(function(k) { return item.Rect[k].asNumber(); });
        var f=act.F, d=act.D;
        remote.push([Rect.transform(rect, page.getTransform()), bytes(f && f.F),
            bytes(f && f.UF), d && d.isArray() && d[0] && d[0].isInteger() ?
            d[0].asNumber()+1 : null]);
    }
    page.getLinks().forEach(function(link) {
        var uri=link.getURI();
        if (uri && uri.charAt(0)=="#")
            links.push([link.getBounds()].concat(dest(uri)));
    });
    print(JSON.stringify([lines, links, remote]));
}
"""


def require(ok, message):
    if not ok:
        raise ValueError(message)


def extract(pdf):
    with tempfile.TemporaryDirectory() as tmp:
        js = Path(tmp) / "read.js"
        js.write_text(EXTRACT, encoding="utf-8")
        data = subprocess.check_output(["mutool", "run", str(js), str(pdf)])
    header, *pages = map(json.loads, data.splitlines())
    marks, files = header
    require(not files, f"{pdf} 有嵌入附件或关联文件，PDF 对象 {files}")
    require(pages and marks, f"{pdf} 没有页面或书签")
    return marks, pages


def compact(text):
    return re.sub(r"\s+", "", text)


def row(lines, rect, inside=False):
    """同一行的文字。核对跨册链接时另限点击框内，目录页码则在框外。"""
    left, top, right, bottom = rect
    return compact("".join(t for x, y, t in sorted(lines)
                           if abs(y - (top + bottom) / 2) <= 5
                           and (not inside or left <= x <= right)))


def check_toc(pdf, marks, links, pages, footers):
    # 书前的独立书签不属于印刷目录，目录止于分课绪论。
    intro = [p for title, key, p, y in marks if compact(title) == "绪论"]
    require(len(intro) == 1, f"{pdf} 没有唯一的绪论书签")
    start = intro[0]
    entries = {}
    for p, rect, key, target, y in links:
        if 4 < p < start:
            entries.setdefault(key, []).append((p, rect, target))
    titles = {k: t for t, k, _, _ in marks}
    toc = auxiliary(pdf,".toc")
    if toc.exists():
        rows = re.findall(r"^\\contentsline\s*\{(?:part|chapter|section)\}.*\}\{(\d+)\}\{([^{}]+)\}",
                          toc.read_text(encoding="utf-8"), re.M)
        require(rows and list(entries) == [k for num, k in rows], f"{pdf} 印刷目录链接与 {toc} 不一致")
        for num, key in rows:
            require(footers.get(entries[key][0][2]) == num, f"{toc} 的 {key} 页码 {num} 与页脚不同")
    else:
        print(f"提示　缺 {toc}，只核对 PDF 中的目录、页脚和书签")
    for key in titles:
        if re.fullmatch(r"chapter\.\d+|section\.\d+\.\d+", key):
            require(key in entries, f"{pdf} 印刷目录缺少 {key} 的链接")
    for key, spans in entries.items():
        # 长节题换行时，编号在第一行，印刷页码在最后一行。
        p, rect, target = spans[-1]
        label = f"{pdf} 第 {p} 页目录 {key}"
        require(key in titles, f"{label} 缺书签")
        text = row(pages[p-1][0], rect)
        printed = re.search(r"(\d+)$", text)
        require(printed and printed[1] == footers.get(target),
                f"{label} 与目标第 {target} 页页脚 {footers.get(target)} 不符，目录行 {text}")
        if key.startswith("section."):
            first, box, _ = spans[0]
            text = row(pages[first-1][0], box)
            require(re.match(re.escape(key[8:]) + r"(?!\d)", text), f"{label} 的节号与链接行不符，目录行 {text}")
    # 卷首和附表可以各有题名。两版对齐分卷、编号回目和节题。
    shared = [titles[k] for k in entries if k.startswith(("chapter.", "section.")) or titles[k].startswith("卷")]
    return len(entries), shared


def check_extras(pdf, pages, links, footers, sections):
    aux = auxiliary(pdf,".aux")
    if not aux.exists():
        print(f"提示　缺 {aux}，未按选读标识核对往返")
        return
    labels = {}
    for line in aux.read_text(encoding="utf-8").splitlines():
        if not line.startswith((r"\newlabel{from:", r"\newlabel{more:")):
            continue
        m = re.match(r"\\newlabel\{((?:from|more):[^{}]+)\}\{\{.*?\}\{(\d+)\}\{.*\}\{([^{}]+)\}\{", line)
        require(m and m[1] not in labels, f"{aux} 选读标签异常或重复，{line}")
        labels[m[1]] = (m[2], m[3])
    for tag, (printed, key) in labels.items():
        kind, ident = tag.split(":", 1)
        other = ("more:" if kind == "from" else "from:") + ident
        require(other in labels, f"{aux} 缺 {other}")
        # 找到跳到本标签的内链，再查原处有跳回对侧的链接。多条选读可同页。
        found = [(p, r, q, y) for p, r, k, q, y in links if k == key]
        require(found, f"{pdf} 缺指向 {tag} 的内链")
        p, rect, target, y = found[0]
        num, back = labels[other]
        paired = [r for a, r, k, q, _ in links if a == target and k == back and q == p]
        require(footers.get(target) == printed and footers.get(p) == num and y is not None
                and paired and abs(paired[0][1]-y) < 40, f"{pdf} 选读 {tag} 往返错位")
        if kind == "from":
            section = next((s for s, pos in reversed(list(sections.items()))
                            if pos <= (target, y)), None)
            text = row(pages[p-1][0], rect)
            # 部分课程的旧版详册使用「选读（n）题名 →」与「选读（n）题名 ← 承接 §x.y」。
            arrow = text.endswith(f"←承接§{section}")
            require(arrow or f"承接§{section}，返回原处" in text, f"{pdf} 第 {p} 页 {tag} 应承接 §{section}，见 {text}")
            source = row(pages[target-1][0], paired[0])
            title = text.split("承接§")[0]
            if arrow and len(paired) == 1:
                heading = text.removesuffix(f"←承接§{section}")
                require(heading.startswith("选读（") and source == heading+"→",
                        f"{pdf} 选读 {ident} 题头或序号不同，{source} / {heading}")
            elif len(paired) == 1 and title.startswith("（"):
                require(source == "选读"+title, f"{pdf} 选读 {ident} 题头或序号不同，{source} / {title}")
            else:
                print(f"提示　{pdf} 选读 {ident} 疑似跨行，请对读第 {target} 和 {p} 页题头")
    require(len(labels)==18,"缺少选读标签")
    print(f"选读往返 {len(labels)//2} 对")


def inspect(pdf, index, detail, current, kind):
    marks, pages = extract(pdf)
    sections, footers, links, remote = {}, {}, [], []
    bad = re.compile(r"\?\?|�|\\(?:quad|frac|begin|end\{|mathbb)")
    volumes = {p: compact(t) for t, k, p, _ in marks if re.match(r"^卷[一二三四五六七八九十]", t)}
    require(len(volumes) == 10, f"{pdf} 分卷页应有十张")
    # 书前依次为手写封面、两页前言和原课程扉页。原课程扉页按第 1 页计。
    printed = 1
    for p, (lines, internal, external) in enumerate(pages, 1):
        place = f"{pdf} 第 {p} 页"
        text = "".join(t for _, _, t in lines)
        require((p == 1 or lines) and not bad.search(text), f"{place} 无文字、乱码或有未解析标记")
        if p in (2, 3):
            require(lines[-1][2].strip() == ("i" if p == 2 else "ii"), f"{place} 前言页脚错误")
        elif p in volumes:
            require(volumes[p] in compact(text), f"{place} 卷名不符，应为 {volumes[p]}")
            require(not lines[-1][2].strip().isdecimal(), f"{place} 卷名页应不标页码")
        elif p > 4:
            printed += 1
            footer = lines[-1][2].strip()
            require(footer == str(printed), f"{place} 应为印刷第 {printed} 页，末行为 {footer}")
            footers[p] = footer
        for rect, key, target, y in internal:
            require(1 <= target <= len(pages), f"{place} 内链 {key} 无有效目标")
            links.append((p, rect, key, target, y))
        for rect, f, uf, target in external:
            require(detail and bytes(f).decode("utf-8", "replace") ==
                    bytes(uf).decode("utf-16", "replace") == detail.name,
                    f"{place} 跨册文件名 /F 或 /UF 错误")
            remote.append((p, rect, target))

    # 卷名链接落在无号扉页，目录中仍列紧随其后的第一回的印刷页码。
    for p in volumes:
        require(p+1 in footers and any(q == p+1 and re.fullmatch(r"chapter\.\d+", k)
                                      for t, k, q, _ in marks), f"{pdf} 第 {p} 页后未接卷首回")
        footers[p] = footers[p+1]
    for title, key, p, y in marks:
        require(title and not bad.search(title) and 1 <= p <= len(pages), f"{pdf} 书签异常 {title} / {key}")
        if not re.fullmatch(r"section\.\d+\.\d+", key):
            continue
        sec = key[8:]
        require(y is not None and sec not in sections and title.split()[:1] == [sec],
                f"{pdf} 书签节号或落点错误 {title} / {key}")
        # 节题在书签落点下方。查节号所在行，排除同页另一节和页眉。
        line = next((cy for x, cy, t in pages[p-1][0] if t.strip() == sec and 0 <= cy-y < 42), None)
        require(line is not None, f"{pdf} 第 {p} 页书签未落在 §{sec} 节题")
        sections[sec] = (p, line)
    require(list(sections) == list(index), f"{pdf} 编号节或顺序与两册的节号表 不符")
    count, titles = check_toc(pdf, marks, links, pages, footers)
    require(len(remote) == 0, f"{pdf} 仍有 {len(remote)} 条跨册链接，应全部取消")
    for sec,(p,_) in sections.items():
        require(current[sec] == int(footers[p]), f"{pdf} {sec} 印刷页码与记录不同")
    if kind=="复习":
        check_extras(pdf, pages, links, footers, sections)
    print(f"{pdf}　{len(pages)} 页，{len(marks)} 条书签，{count} 条目录，"
          f"{len(links)} 条内链，{len(remote)} 条跨册链接")
    counts={"页数":len(pages),"书签":len(marks),"目录项":count,"内链":len(links),"跨册链接":len(remote),"SHA-256":hashlib.sha256(pdf.read_bytes()).hexdigest()}
    recap=sum(''.join(t for _,_,t in p[0]).count('本回复习') for p in pages)
    assert recap==(23 if kind=="复习" else 0),recap
    counts["回末回顾"]=recap
    return titles, counts, {sec: p for sec, (p, _) in sections.items()}


def auxiliary(pdf,suffix):
    from 双册 import U, B
    if pdf.parent==B:return pdf.with_suffix(suffix)
    return U/'索引核验'/(pdf.stem+suffix+'.txt')
def main():
    from 双册 import U,B,names,source,extract as aux
    dest=U.parent.parent
    installed='--installed' in sys.argv
    files=[(dest if installed else B)/(n+'.pdf') for n in names]
    if installed:
        nums=[{k:int(a) for k,a in re.findall(r'\\csname RefDetail([\d.]+)\\endcsname\{([0-9]+)\}',(U/f).read_text())} for f in ['指向详版.tex','指向复习.tex']]
    else:nums=[{k:int(a) for k,a in aux(i).items()} for i in range(2)]
    assert len(nums[0])==len(nums[1])==len(source)==136
    check=[inspect(files[i],nums[1-i],files[1-i],nums[i],['复习','详版'][i]) for i in [0,1]]
    assert check[0][0]==check[1][0],'两册卷、回、节题不匹配'
    text=['# 数学分析 · 两版节号与页码','','[详版](../数学分析-讲义.pdf) · [复习讲义](../数学分析-复习讲义.pdf)','', '两册均从封面起计页码。原节号对应逐讲核查表的分学期编号。','','|全书节号|题名|原学期与节号|详版|复习讲义|','|---|---|---|---:|---:|']
    for k,old,key,title in source:
        x, y = [edition[2][key] for edition in check]
        text.append(f"|{key}|{title}|{'I'*int(k)} · {old}|[{x}](../数学分析-讲义.pdf#page={x})|[{y}](../数学分析-复习讲义.pdf#page={y})|")
    stamp={'编号节数':len(source),'详版':check[0][1],'复习讲义':check[1][1]}
    if installed:
        assert stamp==json.loads((U.parent/'两版核验.json').read_text())
        assert (U.parent/'全书节号与页码.md').read_text().splitlines()==text
        return
    (U/'索引核验').mkdir(exist_ok=True)
    for f in files:
        for suffix in ('.toc','.aux'):
            t=f.with_suffix(suffix)
            lines=t.read_text().splitlines(keepends=True)
            if suffix=='.aux':lines=[l for l in lines if 'newlabel' in l and ('more:' in l or 'from:' in l)]
            if lines:(U/'索引核验'/(t.name+'.txt')).write_text(''.join(lines))
        tmp=dest/(f.name+'.new')
        shutil.copyfile(f,tmp)
        assert tmp.read_bytes()==f.read_bytes()
        tmp.replace(dest/f.name)
    (U.parent/'全书节号与页码.md').write_text('\n'.join(text)+'\n')
    (U.parent/'两版核验.json').write_text(json.dumps(stamp,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':main()
