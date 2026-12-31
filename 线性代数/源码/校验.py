"""核查已构建的两册。--render 渲染每册前 6 页，--all-pages 渲染全书。"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys

from 重排索引 import chapters, course_name, indices, page_map, read, require, tex
from 核验成品 import main as check_pdf


def check_chapters(book):
    tags = set()
    ids = {k for ch in book for k, _, _ in ch.sections()}
    for ch in book:
        path, body = ch.path, tex(ch.path)
        couplet = re.split(r"\\quad(?![A-Za-z])", ch.title)
        lengths = [len(re.sub(r"[\s，。、：；！？「」“”]", "", s)) for s in couplet]
        require(len(couplet) == 2 and lengths[0] == lengths[1] > 0, f"{path} 回目上下联字数 {lengths}")
        require(not re.search(r"\\(?:ifreviewonly|BookReview|CourseReviewHeading)\b", body),
                f"{path} 请按新体例编写独立复习单元及 chapterreview")
        def block(env, optional=False):
            starts, ends = (re.findall(r"\\"+cmd+"{"+env+"}", body) for cmd in ("begin", "end"))
            if optional and not starts and not ends:
                return len(body), len(body)
            require(len(starts) == len(ends) == 1, f"{path} 应有且仅有一个 {env}")
            a, b = body.index(starts[0]), body.index(ends[0])
            require(body[a+len(starts[0]):b].strip() and a < b, f"{path} {env} 为空或次序有误")
            return a, b
        recap, end = block("chapterreview")
        books, _ = block("furtherreading", True)
        require(end < books, f"{path} 延伸阅读须在回顾之后")
        if books == len(body):
            print(f"提示　{path} 无延伸阅读，请核实书目来源并据实登记。")
        extra = r"\section*{本回拓展与选读}"
        cutoff = body.index(extra) if extra in body else recap
        require(body.count(extra) <= 1 and cutoff <= recap and body.rfind(r"\section{") < cutoff,
                f"{path} 检查正文、选读、回顾、延伸阅读的先后次序")
        # 标识、显示号、题名在两端一致。承接节号以原处所在节为准。
        pairs, back = {}, {}
        for keyword, data in (("ReadFurther", pairs), ("StudyFurther", back)):
            fmt = r"\{([^{}]+)\}\{(\d+)\}" + (r"\{(\d+\.\d+)\}" if data is back else "")
            pattern = r"\\"+keyword+fmt+r"\{(.+)\}[ \t]*$"
            matches = list(re.finditer(pattern, body, re.M))
            require(len(matches) == body.count("\\"+keyword), f"{path} {keyword} 参数或换行有误")
            for m in matches:
                tag, num = m[1], m[2]
                require(tag not in data and re.fullmatch(r"[A-Za-z0-9:._-]+", tag),
                        f"{path} 选读标识重复或含特殊字符 {tag}")
                if data is pairs:
                    sec = len(re.findall(r"\\section\s*\{", body[:m.start()]))
                    require(tag not in tags and m.start() < cutoff and sec,
                            f"{path} 选读入口 {tag} 重复或不在正文编号节内")
                    tags.add(tag)
                    data[tag] = (num, f"{int(ch.number)}.{sec}", m[3])
                else:
                    require(cutoff < m.start() < recap, f"{path} 选读题头 {tag} 应在回末选读区")
                    data[tag] = (num, m[3], m[4])
        require(pairs == back and bool(pairs) == (extra in body) and
                [int(t[0]) for t in back.values()] == list(range(1, len(back)+1)),
                f"{path} 选读入口、编号、题名、承接节号或回链不配对，请逐条核对")
        review = tex(ch.review)
        for match in re.finditer(r"\\begin\{RefUnit\}\{([\d.]+)\}(.*?)\\end\{RefUnit\}", review, re.S):
            if not re.search(r"\\Reason\b|\\begin\{proof\}", match[2]):
                print(f"提示　复习 §{match[1]} 无独立证明命令，请按内容判断随文推理是否充分。")
        # 只提示候选连框，保留数学依赖和版面判断。
        previous, run = 0, 0
        for match in re.finditer(r"\\begin\{(classroomqa|coursemotivation|supplement|courserecap|"
                                 r"furtherreading)\}.*?\\end\{\1\}", body[:cutoff], re.S):
            gap = body[previous:match.start()]
            if len(re.findall(r"[\u3400-\u9fff]", gap)) >= 60 or re.search(
                    r"\\(?:section|subsection|paragraph|begin\{(?:definition|theorem|proposition|"
                    r"corollary|lemma|proof|example|exercise|courseboard|courseconcept)\})", gap):
                run = 0
            run += 1
            if run == 3:
                print(f"提示　{path} 第 {body.count(chr(10),0,match.start())+1} 行附近疑有连续辅助框，请查版。")
            previous = match.end()
    for path in Path("复习").glob("*.tex"):
        for sec in re.findall(r"\\See\{([^{}]+)\}", tex(path)):
            require(sec in ids, f"{path} 指向不存在的 §{sec}")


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
            # xcolor 的颜色混合比例属于 TikZ 语法，保留正文与公式的原检查。
            plain = re.sub(r"(?<![A-Za-z])(?:Course(?:Aside|Definition|Recall|Result|Voice)|black|white|accentblue)!(?:100|\d{1,2})(?=[,\]\s}])", "色值", plain)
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


def logs(name):
    for edition in ("讲义", "复习讲义"):
        file = Path(name+"-"+edition+".log")
        log = read(file)
        require("This is XeTeX" in log and "Output written on" in log, f"{file} 无本次完整 XeLaTeX 记录")
        failures = [l for l in log.splitlines() if re.search(
            r"^!|(?:LaTeX|Package \S+) Error:|undefined (?:references|citations)|(?:Reference|Citation).*undefined"
            r"|multiply[- ]defined|Missing character|Overfull \\[hv]box|Token not allowed in a PDF string"
            r"|Rerun to get|Label\(s\) may have changed|Please rerun", l, re.I)]
        require(not failures, f"{file}\n"+"\n".join(failures[:20]))
        for idx, line in enumerate(log.splitlines(), 1):
            if "Underfull" in line:
                print(f"提示　{file}:{idx} {line}。请检查对应页并记录处理结果。")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("directory", nargs="?", default=".")
    ap.add_argument("entry", nargs="?", help="详版入口文件名")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--all-pages", action="store_true")
    ap.add_argument("--source", action="store_true", help="只核查源码，不能当作成品验收")
    args = ap.parse_args()
    if args.directory.endswith(".tex") and not args.entry:
        args.directory, args.entry = ".", args.directory
    os.chdir(args.directory)
    name, book = course_name(), chapters()
    # MSBM 的字形编码使用拉丁大写字母槽位。保留 ToUnicode 映射以便搜索及复制。
    path = Path("coursebb.cmap")
    require(path.is_file(), "缺少 coursebb.cmap，请从模版复制空心字母映射表")
    letters = "𝔸𝔹ℂ𝔻𝔼𝔽𝔾ℍ𝕀𝕁𝕂𝕃𝕄ℕ𝕆ℙℚℝ𝕊𝕋𝕌𝕍𝕎𝕏𝕐ℤ"
    expected = [(f"{n:02X}", c.encode("utf-16-be").hex().upper()) for n, c in enumerate(letters, 65)]
    entries = re.findall(r"<([0-9A-F]{2})>\s*<([0-9A-F]{4,8})>", read(path).upper())
    require(sorted(entries) == expected, "coursebb.cmap 的大写空心字母映射不完整或有误")
    require(not args.entry or Path(args.entry).name == name+"-讲义.tex", "指定的详版入口不符")
    check_chapters(book)
    check_text()
    subprocess.run(["bash", "记号检查.sh", "."], check=True)
    print(f"已查 {len(book)} 回源码和两版节号。", flush=True)
    if args.source:
        return
    for ver in ("讲义", "复习讲义"):
        for ext in ("log", "toc", "aux", "pdf"):
            p = Path(f"{name}-{ver}.{ext}")
            require(p.is_file() and p.stat().st_size, f"缺少 {p} 或文件为空")
    logs(name)
    _, detail = page_map(name+"-讲义", book)
    for path, expected in indices(name, book, detail).items():
        require(read(path) == expected, f"{path} 与详版或复习稿不符，须重排并重编")
    check_pdf(name)
    if args.render or args.all_pages:
        dest = Path("校验渲染")
        dest.mkdir(exist_ok=True)
        for version in ("讲义", "复习讲义"):
            stem = name + "-" + version
            subprocess.run(["mutool", "draw", "-q", "-r", "110", "-o",
                            str(dest/(stem+"-第%d页.png")), stem+".pdf",
                            "1-N" if args.all_pages else "1-6"], check=True)
        print("已渲染两册" + ("全书" if args.all_pages else "前 6 页（不足 6 页则全册）") + "，请目视复查。")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as err:
        raise SystemExit(f"校验未通过。{err}")
