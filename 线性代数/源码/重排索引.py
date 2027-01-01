"""从详版正文、实际 PDF 页脚及独立复习单元生成三份索引。只使用 Python 标准库和 mutool。"""
import argparse
from dataclasses import dataclass
from pathlib import Path
import re
import subprocess

GENERATED = tuple(Path("复习", x + ".tex") for x in ("分回目录", "分节索引", "页码"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def course_name():
    entries = list(Path(".").glob("*-讲义.tex"))
    require(len(entries) == 1, "当前目录应当恰有一个 课程名-讲义.tex 入口")
    name = entries[0].name[:-len("-讲义.tex")]
    require(Path(name+"-复习讲义.tex").is_file(), f"缺少 {name}-复习讲义.tex")
    return name


def read(p):
    return Path(p).read_text(encoding="utf-8")


def tex(p):
    # 跳过注释，保留 \% 等转义字符及原行号。
    return "\n".join(re.match(r"(?:\\.|[^\\%])*", l)[0] for l in read(p).splitlines())


@dataclass
class Chapter:
    number: str
    path: Path
    volume: str
    title: str
    headings: list
    topics: list

    @property
    def review(self):
        return Path("复习", self.number + ".tex")

    def sections(self):
        for n, (heading, topic) in enumerate(zip(self.headings, self.topics), 1):
            yield f"{int(self.number)}.{n}", heading, topic


def chapter(number, path, volume):
    text = tex(path)
    # 回、节标题允许嵌套花括号，行尾的标签不跟进复习册。
    def headings(command):
        clean = re.sub(r"\\label\{[^{}]+\}", "", text)
        rows = re.findall(r"^[ \t]*\\"+command+r"[ \t]*\{(.+)\}[ \t]*$", clean, re.M)
        require(len(rows) == len(re.findall(r"\\"+command+r"(?![A-Za-z*])", clean)),
                f"{path} 的 \\{command} 请每题单独写一行，标签可紧跟标题")
        return rows
    titles = headings("chapter")
    require(len(titles) == 1, f"{path} 应恰有一个回目")
    sections = headings("section")
    require(sections, f"{path} 缺少编号节")
    ch = Chapter(number, path, volume, titles[0], sections, [])
    review = tex(ch.review)
    units = list(re.finditer(r"\\begin\{RefUnit\}\{([0-9]+\.[0-9]+)\}(.*?)\\end\{RefUnit\}",
                            review, re.S))
    require(len(units) == len(sections) == review.count(r"\begin{RefUnit}") ==
            review.count(r"\end{RefUnit}") == review.count(r"\Topic{"),
            f"{path} 共 {len(sections)} 节，{ch.review} 的 RefUnit 与 Topic 须逐节一一对应")
    for i, unit in enumerate(units, 1):
        key = f"{int(number)}.{i}"
        match = re.match(r"\s*\\Topic\{([^{}]+)\}\{([^{}\n]+)\}", unit[2])
        require(match and unit[1] == match[1] == key,
                f"{ch.review} 第 {i} 单元应从 \\begin{{RefUnit}}{{{key}}} 和 "
                f"\\Topic{{{key}}}{{短题}} 开始，短题不用嵌套命令")
        content = unit[2][match.end():].strip()
        require(match[2].strip() and content, f"{ch.review} §{key} 缺短题或复习内容")
        words = re.findall(r"\\Fact\{([^{}\n]+)\}", content)
        ch.topics.append(match[2] + "　" + "、".join(words))
    return ch


def chapters():
    result = []
    volume = ""
    for lineno, line in enumerate(tex("分卷目录.tex").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        if re.fullmatch(r"\\CourseVolume\{[^{}]+\}\{.+\}", line):
            require(not volume, f"分卷目录第 {lineno} 行前有空卷")
            volume = line
            continue
        m = re.fullmatch(r"\\input\{((?:正文|chapters)/(?:第)?([0-9]{2,})[^/{}]*)\}", line)
        require(m, f"分卷目录第 {lineno} 行只支持独立的 \\CourseVolume 或 \\input{{正文/第01章-主题.tex}}")
        require(m[2] == f"{len(result)+1:02d}", f"分卷目录第 {lineno} 行回次不连续或重复")
        require(result or volume, "第一回前缺少分卷标题")
        path = Path(m[1] if m[1].endswith(".tex") else m[1]+".tex")
        result.append(chapter(m[2], path, volume))
        volume = ""
    require(result and not volume, "分卷目录为空或末卷没有正文")
    for directory in ("正文", "chapters", "复习"):
        found = set(Path(directory).glob("*.tex"))
        if directory == "复习":
            missing = {p for p in found if p.stem.isdigit()} - {c.review for c in result}
        else:
            missing = {p for p in found if re.match(r"(?:第)?\d+", p.name)} - {c.path for c in result}
        require(not missing, "未编入分卷目录的分回稿 " + "、".join(map(str, sorted(missing))))
    return result


def page_map(stem, book):
    """读实际页脚建立印刷页到物理页的映射，封面不印页码。"""
    pages = subprocess.check_output(["mutool", "draw", "-q", "-F", "txt", "-o", "-", stem+".pdf"],
                                    encoding="utf-8").rstrip("\n").split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    folio = {}
    # 总封面、前言两页和课程扉页在目录前。卷名页单列，不占印刷页码。
    for pos, page in enumerate(pages[4:], 5):
        lines = page.strip().splitlines()
        if lines and re.fullmatch(r"卷[一二三四五六七八九十]+", lines[0].replace(" ", "")) and not lines[-1].strip().isdecimal():
            continue
        label = lines[-1].replace(" ", "") if lines else ""
        require(label.isdecimal() and label not in folio,
                f"{stem} 物理第 {pos} 页的页脚缺失或重号，请检查成品")
        folio[label] = pos
    toc = re.findall(r"^\\contentsline\s*\{(?:chapter|section)\}.*\{(\d+)\}"
                     r"\{(chapter\.\d+|section\.\d+\.\d+)\}", read(stem+".toc"), re.M)
    expected = []
    for ch in book:
        expected.append("chapter."+str(int(ch.number)))
        expected.extend("section."+k for k, _, _ in ch.sections())
    require([key for _, key in toc] == expected, f"{stem}.toc 的回、节未与分卷目录对齐，请先重编")
    require(all(page in folio for page, _ in toc), f"{stem}.toc 指向不存在的印刷页")
    result = {key: folio[page] for page, key in toc}
    if stem.endswith("-复习讲义"):
        extra = re.findall(r"^\\newlabel\{laextra:(\w+)\}\{\{[^}]*\}\{(\d+)\}", read(stem+".aux"), re.M)
        require([key for key, _ in extra] == ["index","case","forms","block","noise"], "册末专题缺页或次序有误")
        positions = [folio[n] for key,n in extra]
        require(result["section.16.7"] < positions[0] and positions == sorted(set(positions)), "专题落点有误")
        result.update({"laextra:"+key:folio[n] for key,n in extra})
    return len(pages), result


def indices(name, book, detail):
    # PDF 文件说明中 /F 使用 UTF-8，/UF 使用带 BOM 的 UTF-16BE。
    filename = name+"-讲义.pdf"
    listing, numbers = [], []
    index = [r"\def\RefFileName{FEFF"+filename.encode("utf-16be").hex().upper()+"}",
             r"\def\RefFileBytes{"+filename.encode().hex().upper()+"}"]
    for ch in book:
        if ch.volume:
            listing.append(ch.volume)
        listing.extend([r"\chapter{"+ch.title+"}", r"\input{"+ch.review.as_posix()+"}"])
        for k, title, topic in ch.sections():
            page = detail["section."+k]
            index.append(r"\expandafter\def\csname RefTitle"+k+r"\endcsname{\ReviewHeading{"+k+"}{"+title+"}}")
            index.append("% "+k+" "+topic.strip())
            numbers.append(r"\expandafter\def\csname RefDetail"+k+r"\endcsname{"+str(page)+"}")
    return {p: "\n".join(lines)+"\n" for p, lines in zip(GENERATED, (listing, index, numbers))}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="只比较，不写入")
    args = ap.parse_args()
    name, book = course_name(), chapters()
    _, detail = page_map(name+"-讲义", book)
    for p, data in indices(name, book, detail).items():
        if args.check:
            require(p.is_file() and read(p) == data, f"{p} 已过期，请先重排索引并重编复习册")
        elif not p.is_file() or read(p) != data:
            p.write_text(data, encoding="utf-8")
    print(f"两版对应 {len(book)} 回、{sum(len(ch.headings) for ch in book)} 节。")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as err:
        raise SystemExit(f"索引检查失败。{err}")
