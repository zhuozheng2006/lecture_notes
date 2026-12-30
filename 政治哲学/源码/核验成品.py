#!/usr/bin/env python3
"""在构建副本运行 python3 核验成品.py 课程名。仅需标准库和带 run 的 mutool。"""
import json
from pathlib import Path
import re
import subprocess
import sys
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


def page_index():
    path = Path("复习/页码.tex")
    result = {}
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.split("%", 1)[0].strip()
        if not line:
            continue
        m = re.fullmatch(r"\\expandafter\\def\\csname RefDetail(\d+\.\d+)\\endcsname\{(\d+)\}", line)
        require(m and m[1] not in result, f"{path} 第 {i} 行格式错误或节号重复")
        result[m[1]] = int(m[2])
    require(result, f"{path} 缺少编号节")
    return result


def check_toc(pdf, marks, links, pages, footers):
    # 共同序言可置于目录前，目录止于分课卷首章。目录只列到节，详版书签还可更细。
    start = min(p for title, key, p, y in marks if not title.startswith("共同序言"))
    entries = {}
    for p, rect, key, target, y in links:
        if p < start:
            entries.setdefault(key, []).append((p, rect, target))
    titles = {k: t for t, k, _, _ in marks}
    toc = pdf.with_suffix(".toc")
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
    aux = pdf.with_suffix(".aux")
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
    print(f"选读往返 {len(labels)//2} 对")


def inspect(pdf, index, detail=None):
    marks, pages = extract(pdf)
    sections, footers, links, remote = {}, {}, [], []
    bad = re.compile(r"\?\?|�|\\(?:quad|frac|begin|end\{|mathbb)")
    for p, (lines, internal, external) in enumerate(pages, 1):
        place = f"{pdf} 第 {p} 页"
        require(lines and not bad.search("".join(t for _, _, t in lines)), f"{place} 无文字、乱码或有未解析标记")
        if p > 1:
            footer = lines[-1][2].strip()
            require(footer.isdecimal(), f"{place} 未读出数字页脚，末行为 {footer}")
            if p > 2:
                require(int(footer) == int(footers[p-1])+1, f"{place} 页脚不连续")
            footers[p] = footer
        for rect, key, target, y in internal:
            require(1 <= target <= len(pages), f"{place} 内链 {key} 无有效目标")
            links.append((p, rect, key, target, y))
        for rect, f, uf, target in external:
            require(detail and bytes(f).decode("utf-8", "replace") ==
                    bytes(uf).decode("utf-16", "replace") == detail.name,
                    f"{place} 跨册文件名 /F 或 /UF 错误")
            remote.append((p, rect, target))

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
    require(list(sections) == list(index), f"{pdf} 编号节或顺序与复习/页码.tex 不符")
    count, titles = check_toc(pdf, marks, links, pages, footers)
    if detail:
        require(len(remote) == len(index), f"{pdf} 跨册链接 {len(remote)} 条，应为 {len(index)} 条")
        for (sec, expected), (p, rect, target) in zip(index.items(), sorted(remote, key=lambda r: (r[0], r[1][1]))):
            page, line = sections[sec]
            text = row(pages[p-1][0], rect, inside=True)
            require(p == page and -5 <= (rect[1]+rect[3])/2-line < 25 and
                    expected == target and text == f"详版第{expected}页",
                    f"{pdf} 第 {p} 页 §{sec} 应指向详版第 {expected} 页，实际链接 {target}，框内文字 {text}")
    else:
        for sec, (p, _) in sections.items():
            require(index[sec] == p, f"§{sec} 详版第 {p} 页，复习/页码.tex 记为 {index[sec]}")
        check_extras(pdf, pages, links, footers, sections)
    print(f"{pdf}　{len(pages)} 页，{len(marks)} 条书签，{count} 条目录，"
          f"{len(links)} 条内链，{len(remote)} 条跨册链接")
    return titles


def main(name):
    detail, review = (Path(f"{name}-{kind}.pdf") for kind in ("讲义", "复习讲义"))
    for pdf in (detail, review):
        require(pdf.is_file() and pdf.stat().st_size, f"缺少 {pdf} 或文件为空")
    index = page_index()
    require(inspect(detail, index) == inspect(review, index, detail), "两册目录题名或顺序不一致")
    print(f"两册 {len(index)} 节核验通过。公式与书签文字的含义、选读题意和版面仍须目视复核。")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("用法　python3 核验成品.py 课程名")
    try:
        main(sys.argv[1])
    except (OSError, subprocess.CalledProcessError, ValueError) as exc:
        sys.exit(f"核验失败　{exc}")
