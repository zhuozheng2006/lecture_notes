# 政治哲学 · 排印源码

[完整讲义](../政治哲学-讲义.pdf) · [入口](政治哲学-讲义.tex) · [卷首](卷首.tex) · [分卷目录](分卷目录.tex) · [正文](正文/)

保留本目录的文件结构。编译需要 Python 3.9 或更高版本、XeLaTeX、MuPDF 的 `mutool`，以及宋体-简、楷体-简、Fandol、STIX Two 和 Libertinus Serif 等字体。字体配置见[公共样式](course-notes-style.sty)和[导言](preamble.tex)。

在本目录运行以下命令，生成的 PDF 将写入本目录下的 `成品` 文件夹。

~~~sh
./编译.sh ./成品
./校验.sh ./成品/政治哲学-讲义.pdf
~~~

如需保留临时目录和编译日志，可运行 `./编译.sh ./成品 --keep`。
