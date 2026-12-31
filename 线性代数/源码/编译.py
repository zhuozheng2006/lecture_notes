"""在干净副本构建两册，全部检查成功后才更新读本和索引。"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import quote

from 重排索引 import GENERATED, chapters, course_name, page_map, read, require

SRC = Path.cwd()
DATA = SRC.parent
ROOT = DATA.parent
MANIFEST = DATA / "现版校验.tsv"
TABLE = DATA / "两版节号与页码.md"
START, END = "<!-- 分回目录开始 -->", "<!-- 分回目录结束 -->"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_files():
    for p in SRC.rglob("*"):
        rel = p.relative_to(SRC)
        if (not p.is_file() or any(x.startswith(".") or x in ("校验渲染", "__pycache__")
                                  for x in rel.parts)):
            continue
        if p.suffix in {".aux", ".log", ".toc", ".out", ".fls", ".xdv", ".fdb_latexmk",
                        ".synctex", ".pyc", ".lof", ".lot", ".bbl", ".blg"} or p.name.endswith(".synctex.gz"):
            continue
        if p.parent == SRC and p.suffix == ".pdf":
            continue
        require(not p.is_symlink(), f"源码中请使用实际文件，发现符号链接 {rel}")
        yield p


def files(name):
    docs = [p for p in DATA.iterdir() if p.is_file() and p.suffix in (".md", ".tsv")
            and p != MANIFEST and not p.name.endswith("校验.tsv") and not p.name.startswith(".")]
    docs.extend([DATA / p for p in ("历史版本/README.md", "课堂资料/README.md", "课堂资料/现版回看索引.md",
                                   "课堂资料/录像清单.tsv", "课堂资料/本机材料校验.tsv")])
    docs.extend(sorted(DATA.glob('*.html')))
    docs.extend(p for folder in ('审校','工具','二审','三审','四审','五审') for p in (DATA/folder).rglob('*') if p.is_file() and not any(part.startswith(('.', '__')) for part in p.relative_to(DATA).parts))
    docs.extend([ROOT / f"{name}-{kind}.pdf" for kind in ("讲义", "复习讲义")])
    return set(docs).union(source_files())


def manifest(name, changes=None):
    """用拟交付文件计算清单，也可从磁盘独立回读核对。路径基准为课程根。"""
    changes = changes or {}
    paths = files(name).union(changes)
    for f in (DATA / "课程笔记整理准则.md", DATA / "说明与验收.md", TABLE,
              *(SRC/p for p in GENERATED)):
        require(f in paths, f"缺少 {f}")
    result = ["相对课程目录的路径\t字节数\tSHA-256"]
    for p in sorted(paths):
        src = changes.get(p, p)
        require(src.is_file(), f"缺少 {src}")
        result.append(f"{p.relative_to(ROOT)}\t{src.stat().st_size}\t{sha(src)}")
    return "\n".join(result)+"\n"


def diff(before, after):
    def rows(s):
        pairs = {}
        for line in s.splitlines()[1:]:
            path, size, digest = line.rsplit("\t", 2)
            require(path not in pairs, f"清单重复项 {path}")
            pairs[path] = (size, digest)
        return pairs
    old, new = rows(before), rows(after)
    return sorted(k for k in set(old) | set(new) if old.get(k) != new.get(k))


def compile_book(entry):
    command = ["latexmk", "-norc", "-xelatex", "-interaction=nonstopmode",
               "-halt-on-error", "-file-line-error", "-g", entry+".tex"]
    runs, previous = 0, None
    for attempt in range(5):
        process = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 encoding="utf-8", errors="replace")
        if process.returncode:
            print("\n".join(process.stdout.splitlines()[-48:]), file=sys.stderr)
            raise ValueError(f"编译 {entry} 失败，请看上面的报错")
        count = process.stdout.count("This is XeTeX")
        require(count > 0, f"没有检测到 {entry} 的 XeLaTeX 运行记录")
        runs += count
        state = [sha(Path(entry+s)) for s in (".toc", ".aux")]
        log = read(entry+".log")
        if (runs >= 3 and previous == state and not
                re.search(r"Rerun to get|Label\(s\) may have changed|Please rerun", log, re.I)):
            print(f"{entry} 共运行 {runs} 轮 XeLaTeX，目录与引用已稳定。", flush=True)
            return
        previous = state
    raise ValueError(f"{entry} 的目录或引用仍有变化，停止交付")


def md(s):
    return re.sub(r"\\quad\s*", "　", s).replace("|", r"\|").strip()


def url(s):
    return "".join(c if ord(c) > 127 else quote(c) for c in str(s))


def write_tables(out, name, book, detail, review):
    (n1, d), (n2, r) = detail, review
    pdf1, pdf2 = "../"+url(name+"-讲义.pdf"), "../"+url(name+"-复习讲义.pdf")
    block = [START, "", f"[详版（{n1} 页）]({pdf1}) · [复习版（{n2} 页）]({pdf2}) · "
             "[两版节号与页码](两版节号与页码.md)", "", "PDF 页码从封面第 1 页算起。", "",
             "| 回 | 主题与源码 | 回目 | 详版 PDF 页 | 复习版 PDF 页 |", "|---:|---|---|---:|---:|"]
    units = [f"# {name} · 两版节号与页码", "", "物理页从封面算第 1 页。标题取自详版，检索词来自复习单元。",
             "", "| 节号 | 正式节名 | 短题与检索词 | 详版 | 复习版 |", "|---|---|---|---:|---:|"]

    def links(key):
        return f"[{d[key]}]({pdf1}#page={d[key]}) | [{r[key]}]({pdf2}#page={r[key]})"
    topics = ['线性方程组与初等行变换', '矩阵运算与分块消元', '向量空间、基与维数', '线性映射、秩与矩阵表示', '商空间与对偶空间', '一元多项式、因式分解与插值', '行列式与有向体积', '特征值、不变子空间与对角化', '最小多项式与主分解', '幂零算子与 Jordan 标准形', '多项式矩阵与有理标准形', '双线性型、二次型与合同', '内积、正交投影与最小二乘', '伴随、正规算子与谱定理', '奇异值分解、伪逆与低秩逼近', '张量积与外幂（选读）']
    for ch in book:
        i = int(ch.number)
        topic = topics[i-1] if i<=len(topics) else ch.path.stem.split("-", 1)[-1]
        block.append(f"| {i} | [{md(topic)}](当前源码/{url(ch.path)}) · [复习](当前源码/{url(ch.review)}) "
                     f"| {md(ch.title)} | {links('chapter.'+str(i))} |")
        for sec, title, keywords in ch.sections():
            units.append(f"| {sec} | {md(title)} | {md(keywords)} | {links('section.'+sec)} |")
    extras = ["", "### 复习册末专题", ""]
    for key, title in [("index","一　怎样选矩阵分解"), ("case","　　同一组数据的四种分解"), ("forms","二　同一个算子能化到哪一步"), ("block","三　右上角的块能不能消掉"), ("noise","四　很小的奇异值可以当成零吗")]:
        no = r["laextra:"+key]
        extras.append(f"- [{title}（复习第 {no} 页）]({pdf2}#page={no})")
    units.extend(extras)
    block.extend(extras+["", END])
    original = read(DATA/"README.md")
    require(original.count(START) == original.count(END) == 1 and original.index(START) < original.index(END),
            "资料 README 缺少唯一且有序的分回目录标记，已保留原文件")
    updated = original.split(START)[0] + "\n".join(block) + original.split(END)[1]
    (out/"README.md").write_text(updated, encoding="utf-8")
    (out/TABLE.name).write_text("\n".join(units)+"\n", encoding="utf-8")
    return {DATA/"README.md": out/"README.md", TABLE: out/TABLE.name}


def install(path, source):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as fp:
        with source.open("rb") as src:
            shutil.copyfileobj(src, fp)
        temp = Path(fp.name)
    shutil.copymode(source, temp)
    temp.replace(path)


def deliver(name, changes, out):
    checklist = manifest(name, changes)
    (out/MANIFEST.name).write_text(checklist, encoding="utf-8")
    changes[MANIFEST] = out/MANIFEST.name
    saved = {}
    try:
        for path, source in changes.items():
            require(not path.is_symlink(), f"目标文件是符号链接，停止写入 {path}")
            if path.exists():
                if sha(path) == sha(source):
                    continue
                saved[path] = shutil.copy2(path, out / f"previous-{len(saved)}")
            else:
                saved[path] = None
            install(path, source)
        require(read(MANIFEST) == manifest(name), "交付后逐文件复核失败")
    except BaseException:
        for path, backup in saved.items():
            if backup:
                install(path, backup)
            elif path.exists():
                path.unlink()
        raise
    print(f"已回读现版校验表，共 {len(checklist.splitlines())-1} 项。")


def build(name, out, render):
    work = out/"src"
    work.mkdir()
    for p in source_files():
        relative = p.relative_to(SRC)
        if relative in GENERATED:
            continue
        dst = work / relative
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dst)
    changes = {}
    os.chdir(work)
    try:
        book = chapters()
        detail, review = (name+"-"+t for t in ("讲义", "复习讲义"))
        compile_book(detail)
        subprocess.run([sys.executable, "-B", "重排索引.py"], check=True)
        compile_book(review)
        subprocess.run(["bash", "校验.sh", "--render"], check=True)
        changes.update(write_tables(out, name, book, page_map(detail, book), page_map(review, book)))
        for entry in (detail, review):
            changes[ROOT/(entry+".pdf")] = work/(entry+".pdf")
        changes.update({SRC/p: work/p for p in GENERATED})
        if render:
            dest = Path(tempfile.mkdtemp(prefix="课程校验-"))
            shutil.copytree("校验渲染", dest/"校验渲染")
            for entry in (detail, review):
                shutil.copy2(entry+".log", dest)
            print("渲染图与本次日志保存在", dest)
    finally:
        os.chdir(SRC)
    for p in source_files():
        rel = p.relative_to(SRC)
        if rel not in GENERATED:
            require(sha(work/rel) == sha(p), f"编译期间 {rel} 发生变化，请重编")
    deliver(name, changes, out)


def archive(name, reason):
    """按课程原相对路径留存当前清单覆盖的实物和清单本身，不递归复制旧快照。"""
    from datetime import date
    require(re.fullmatch(r"[\w\u3400-\u9fff（）()· -]+", reason) and reason.strip(),
            "快照事由请用文字、数字、括号或短横线")
    folder = DATA/"历史版本"
    label = f"{date.today().isoformat()}-{reason.strip()}前"
    target = folder/label
    require(not target.exists(), f"已有同名快照，请另取事由。{target}")
    current, old = manifest(name), read(MANIFEST)
    require(old == current, "当前文件与旧清单有差异。请核对后归档，若有既存差异按历史版本说明手工保留原表与实物。\n"
            + "\n".join(diff(old, current)))
    history = folder/"README.md"
    page_table = read(TABLE)
    counts = []
    for kind in ("讲义", "复习讲义"):
        pdf = ROOT/f"{name}-{kind}.pdf"
        info = subprocess.check_output(["mutool", "info", str(pdf)], encoding="utf-8")
        counts.append(re.search(r"^Pages:\s*(\d+)", info, re.M)[1])
    sections = re.findall(r"^\| (\d+)\.\d+ \|", page_table, re.M)
    sep = "|---|---|---|---|---|---|"
    require(read(history).count(sep) == 1 and sections, "请先核对历史目录表头和两版节页表")
    with tempfile.TemporaryDirectory(dir=folder, prefix=".归档-") as temp:
        tmp = Path(temp)
        stage = tmp/label
        rows = ["相对路径\t字节数\tSHA-256"]
        sources = files(name) | {MANIFEST}
        for p in sorted(sources):
            rel = p.relative_to(ROOT)
            dest = stage/rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dest)
            rows.append(f"{rel}\t{dest.stat().st_size}\t{sha(dest)}")
        check = stage/"归档实测校验.tsv"
        check.write_text("\n".join(rows)+"\n", encoding="utf-8")
        expected = {p.relative_to(ROOT) for p in sources}
        for row in read(check).splitlines()[1:]:
            rel, n, digest = row.rsplit("\t", 2)
            require(Path(rel) in expected and (stage/rel).stat().st_size == int(n) and
                    sha(stage/rel) == digest == sha(ROOT/rel), f"归档回读失败 {rel}")
            expected.remove(Path(rel))
        require(not expected and old == manifest(name), "归档期间现稿有变化，请复查")
        link = url(label)
        copies = "、".join(f"[{kind} {n} 页]({link}/{url(name+'-'+kind+'.pdf')})"
                          for n, kind in zip(counts, ("讲义", "复习讲义")))
        row = (f"| {label} | [快照]({link}/) | {copies} | {len(set(sections))} 回、{len(sections)} 节 "
               f"| [实测 {len(sources)} 项]({link}/归档实测校验.tsv)回读相符 "
               "| 现版清单无差异。原片、课堂材料及历次快照按分表原位留存。 |")
        updated = tmp/"index.md"
        updated.write_text(read(history).replace(sep, sep+"\n"+row), encoding="utf-8")
        require(not target.exists(), f"快照已存在 {target}")
        stage.rename(target)
        deliver(name, {history: updated}, tmp)
        print(f"快照已保存至 {target}。另存本轮会修改的跨课文件和清单外材料。")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    action = ap.add_mutually_exclusive_group()
    action.add_argument("--archive", metavar="事由", help="在修改前核验并保存现版和清单")
    action.add_argument("--verify", action="store_true", help="只读复核现版校验表")
    action.add_argument("--records", action="store_true", help="只登记资料记录的改动，两册和源码必须未变")
    action.add_argument("--render", action="store_true", help="另留每册前六页渲染图和编译日志")
    args = ap.parse_args()
    name = course_name()
    require(DATA.name == "编写资料与历史版本" and SRC.name == "当前源码" and ROOT.name == name,
            "请在新课程的 编写资料与历史版本/当前源码 使用本脚本。独立源码请按 README 手工构建。")
    if args.archive is not None:
        archive(name, args.archive)
        return
    if args.verify or args.records:
        old, new = read(MANIFEST), manifest(name)
        changed = diff(old, new)
        if args.verify:
            require(old == new, "现版校验不符，检查路径、顺序和内容\n" + "\n".join(changed))
            print(f"现版 {len(new.splitlines())-1} 项与磁盘一致。")
            return
        prefix = DATA.name+"/"
        blocked = [p for p in changed if not p.startswith(prefix)
                   or p.startswith(prefix+SRC.name+"/") or p == prefix+TABLE.name]
        require(not blocked, "两册、源码或节页表有变化，不能只更新记录\n" + "\n".join(blocked))
        print("记录变更", *changed, sep="\n")
        with tempfile.TemporaryDirectory() as tmp:
            deliver(name, {}, Path(tmp))
        return
    if MANIFEST.is_file():
        old = read(MANIFEST)
        for file in ROOT.glob(name+"-*讲义.pdf"):
            require(f"{file.name}\t{file.stat().st_size}\t{sha(file)}" in old.splitlines(),
                    f"{file.name} 与已登记版本不同，请先查清并保存现有改动")
    else:
        require(not list(ROOT.glob(name+"-*讲义.pdf")), "已有成品缺少对应校验表，停止覆盖")
    with tempfile.TemporaryDirectory(prefix="notes-") as tmp:
        build(name, Path(tmp), args.render)
    print("两册和分回、分节索引已更新。数学、引用和页面请按说明与验收.md 复查。")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"未完成编译或核验。{exc}")
