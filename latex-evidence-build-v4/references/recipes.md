# 可组合的写作与排版做法

以下都是语法示例，不是正式科研案例或可直接提交的答案。只采用真实任务需要的部分，使用底稿里的实际文字、数据和模板。

## 从底稿写出实质正文

先建立简短的需求对应表：要求的章节/修改点、支撑材料位置、实际目标文件。材料足够就写完整段落，不把映射表当成正文交付。摘要通常交代问题、具体方法、主要给定结果与适用边界；方法保留实验/算法参数和条件；结果以材料中的数据为依据，先描述观察再讨论解释；讨论不能把相关性改写成因果，结论不能把“提示/可能”升级成“证明/必然”。按照任务指定体例组织，不强制每篇都有同一套章节。

对校对和改写：先完成全部明确要求，再做局部流畅性修整。涉及数值、单位、公式、图表和参考文献时逐项回查原材料。科研事实由底稿决定；论文类型、段落风格、引用格式由实际任务决定。写作质量必须体现在实际 .tex 里。

## 多行公式与唯一编号

保留模板已加载的 amsmath，不重复加载冲突选项。若一个推导只需一个编号，可采用：

```tex
\begin{equation}
\label{eq:actual-model}
\begin{aligned}
  a &= b+c, \\
  d &= e+f.
\end{aligned}
\end{equation}
```

这里 a 至 f 仅为语法演示。真实符号必须来自材料。逐行分别编号时用 align，在不需要编号的行使用 \notag。不要给 aligned 自己加 equation counter。参考 \eqref{eq:actual-model}，不要手写可能失效的“(3)”。label 放在真正编号的环境内；更名时更新所有引用。

单位在文本与公式里都保持原量纲和数量级。可用模板已有 siunitx；未知版本时优先采用兼容写法而不是猜测新接口，例如数学模式中的 `\mathrm{m}\,\mathrm{s}^{-1}`。不把单位负指数改成乘号或丢失幂次。

## 宽表、长表与精度

单栏可读的文字表优先用模板允许的 tabularx，在文字列使用 X，数值列保持对齐。示例只说明列结构：

```tex
\begin{table}[tb]
\centering
\caption{Actual caption from the supplied material.}
\label{tab:actual-results}
\begin{tabularx}{\linewidth}{@{}Xrr@{}}
\toprule
Description & Value & Uncertainty \\
\midrule
Example only & 1.20 & 0.05 \\
\bottomrule
\end{tabularx}
\end{table}
```

采用前检查 booktabs/tabularx 是否由模板允许并加载。例中的 1.20 和 0.05 不得用来填补真实缺失数据。改排版时保留真实表头、单位、精度、符号、行序、样本量和脚注。

双栏稿中单栏表宽为 \linewidth/\columnwidth；确需跨栏的表使用模板支持的 table* 和 \textwidth。文字列先换行/重新分配列宽，避免 \resizebox 把所有字缩得不可读。longtable 必须在浮动体外，用 endfirsthead/endhead 保留续页表头；常规双栏输出下不能直接嵌入 longtable，应采用模板允许的单栏页或续表方案。不要把表格截图当可编辑表格。

## BibTeX、biblatex 和真实记录

模板原有 `\bibliographystyle{...}`/`\bibliography{...}` 时沿用 BibTeX 体系；原有 biblatex/`\addbibresource` 时沿用实际 backend。不要同时加载 natbib、biblatex 和模板冲突的引文设置。引用 key 必须对应实际提供的条目，缺失时查底稿/已授权资源；不能捏造相似条目让编译通过。

BibTeX 从初次 TeX 生成 .aux 后运行，接着再运行 TeX 两遍。biber 根据同名 .bcf 工作；更换 backend 前确认模板许可和真实工具版本。保留 .blg。引用编号、作者年份、排序和标点跟随模板，不自行换风格。源稿仅有供出版使用的 .bbl 时，保留该真实输入并说明无法重新生成文献库的边界。

## 中文和字体

先查模板说明和运行环境字体。要求 XeLaTeX/ctex 的任务不能用 pdfLaTeX 硬跑。fontspec/xeCJK 需要兼容 Unicode 引擎；ctex 的可用字体集与发行版有关。若模板已经设置字体，不重复覆盖。字体替换须覆盖实际字符并记录真实名称；“运行成功”不等于没有缺字。对照原字形核查中文、希腊字母、数学负号、上下标及特殊单位。

## 工程与最后交付

`paper/main.tex` 里用 `../figures/...` 时通常从 paper/ 运行；使用 texcheck 默认即可。原构建从工程根运行时传 `--working-dir .`。源码目录与编译输出目录不可同一；允许源码内独立 build/ 子目录，工具会排除它。

最终将真实编译 PDF 复制到要求位置，正文 .tex、.bib、本地 .cls/.sty 与图片也必须在交付目录。运行一次从交付源码开始的干净构建；机器里的旧 .aux/.bbl/PDF 不能证明交付可复现。记录实际引擎/后端版本、命令、轮次与未解决项。不要为了通过辅助脚本而删去任务要求的动态宏。
