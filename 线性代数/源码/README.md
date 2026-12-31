# 线性代数 · 两册源码

[课程目录](../README.md) · [完整讲义入口](线性代数-讲义.tex) · [复习讲义入口](线性代数-复习讲义.tex) · [分回正文](正文/) · [复习单元](复习/) · [册末专题](复习/册末专题.tex)

独立构建需要 Bash、Python 3.9 或更高版本、XeLaTeX、latexmk 和 MuPDF 的 `mutool`（支持 `run`）。请在本目录的副本中按下列顺序运行。`编译.sh` 和 `编译.py` 另供含版本档案的本机课程目录使用。

## 两册用字与异机重编

- [公共样式](course-notes-style.sty)设定西文 STIX Two Text、中文正文宋体-简、标题宋体-简粗体、讲解楷体-简。卷题与提示字依模版 v1.3 使用黑体-简（Light 与 Medium）。导言载入 `unicode-math` 后调用 `\CourseMathFont`，统一用 STIX Two Math。公式里的无衬线转置上标写成 `A^{\mathsf{T}}`，把整段上标放在花括号内。
- TeX Live 需有 `stix2-otf`、`amsfonts`、`fandol`。确保 macOS 的“字体册”已安装宋体-简、黑体-简和楷体-简。样式先查系统字体文件，再按名称查找。使用 Apple 的 `Songti.ttc` 时常规与粗体的索引分别为 6 和 1，`STHeiti Light.ttc`、`STHeiti Medium.ttc` 的简体索引均为 1，`Kaiti.ttc` 的常规索引为 0。若本机字体文件采用不同版本，先确认字重和索引。
- 如果 XeLaTeX 按名称找不到字体，在 `\usepackage{course-notes-style}` 前用 `\def\CourseSongDir{…/}`、`\def\CourseHeiDir{…/}` 及 `\def\CourseKaiDir{…/}` 指向对应文件的实际目录，保留末尾斜线。可用 `find /System/Library/Fonts /System/Library/AssetsV2 -name Songti.ttc -o -name 'STHeiti*.ttc' -o -name Kaiti.ttc` 查找。其他系统需另备相同字体。请勿将系统字体文件放入共享源码。阅读成品 PDF 无须安装这些字体。

## 独立源码或需要逐页查版时

将源码完整复制到空目录，在副本中操作。两个入口的共同前缀为“线性代数”。对每册重复执行编译命令，确认至少三轮实际 XeLaTeX，末两轮目录、引用和页码稳定后才进入下一步。

~~~sh
latexmk -norc -xelatex -interaction=nonstopmode -halt-on-error -file-line-error -g "线性代数-讲义.tex"
python3 重排索引.py
latexmk -norc -xelatex -interaction=nonstopmode -halt-on-error -file-line-error -g "线性代数-复习讲义.tex"
python3 重排索引.py --check
bash 校验.sh --render
~~~

若详版重排，从第一步重做。复习单元编号、短题或检索词变化也要重排索引并重编复习册。两册须同目录、原文件名。读者按封面为第 1 页查阅，目录印刷页码按页脚核实。

`校验.sh` 读取本目录实际生成的两套 PDF、日志、目录和辅助文件。`--all-pages` 可将两册全部页面渲染到 `校验渲染/`。检查长式、图注、标题续行、页脚、证明跨页、选读与回顾交界，逐条复看 `Underfull`。直接运行已有构建目录的校验无法代替干净重编。
