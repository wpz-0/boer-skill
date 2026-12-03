---
name: latex-evidence-build
description: 完成科研 LaTeX 稿件的撰写、改稿、模板迁移与编译修复。交付符合实际任务的可编辑源码、真实 PDF、来源和修改记录；适用于公式、表格、浮动体、引用、中文排版及可重复构建。
---

# LaTeX 写作与交付 4.0

**先完成题目要求的稿件，再补强验证。** 最终结果必须来自这次真实输入；不要把诊断清单、示例、操作计划或辅助工具输出当作稿件。已有可用编译流程可以直接使用，下面的脚本用于减少机械错误，不是完成任务的前置审批门槛。

## 1. 读实际任务，确定交付内容

读取 `/input/case.json`、`task.md`/`/input/task.md` 及实际提供的 `environment/resources.yaml`。保留原始 `case_id`，逐项列出：要求写什么/改什么、科研底稿、语言与受众、指定模板/引擎/字体、必须生成的文件名/路径，以及 `output_contract` 的所有字段和类型。**指定文件路径优先，不要一律藏在 project/ 子目录。** 不从文件名猜材料内容。

通常 Skill 位于 `/skills/weekly-skill`。可一次性盘点真实文件、解包工程、抽取 PDF 文字并探测软件：

```bash
python /skills/weekly-skill/scripts/project.py --input /input --work /app/work --out /app/output --case /input/case.json --resources ACTUAL_resources.yaml
```

没有资源清单就省略 `--resources`；读取 `/app/work/project-inventory.json` 和实际材料。PDF 抽取含物理页号；公式、表格、无文字页必须查看原页面，不能靠 OCR 猜数值。压缩包解压到 work/unpacked，原文件保持不变。准备步骤不产生任务答案。

工作在 `/app/work`，交付到 `/app/output`。第一轮实质写作后就保存实际源码和包含已完成内容的 result.json；以后持续更新，避免超时只留下空骨架。所有额外审计信息可以单独保存，严格契约不允许额外字段时，不往 result.json 强塞通用字段。

## 2. 执行这次写作任务

- **新稿/章节生成：** 从底稿提取研究对象、问题、方法、条件、数据、结论和局限，按要求的章节与文体写出完整正文。每段承担明确作用；方法足以复做，结果逐项对应给定数据，讨论区分观察、解释和推测。不得只写模板、TODO 或泛泛的学术套话。先覆盖全部必需内容，再润色。
- **改稿/校对：** 对照任务清单逐项修改，保留原有论证和证据强度、否定及限定条件。记录实际 before/after、文件行号、原因和依据；不要扩写无关章节。不要只给修改建议而不改实际 .tex。
- **模板迁移：** 使用实际给定 .cls/.sty/样例，保留类选项、单双栏、页边距、字号、匿名设置和参考文献系统。将真实标题、作者/单位、摘要、关键词、章节、图表与必要声明放入模板规定接口。缺失必填信息明确标注，不编造身份、伦理、基金或 DOI。缺类文件时保留正确源码并报告依赖缺口，诊断用 article 不能冒充指定模板合规。
- **编译修复：** 先运行一次真实编译，读根因附近的源码和错误上下文，修复独立根因并重编。公式、表格、引用必须仍表达原科学含义；不能通过删除内容、虚构引用、关闭诊断或缩小到不可读来获得“成功”。

具体修复规则和可组合的正确 LaTeX 写法见 `references/repair.md`、`references/recipes.md`。只读当前问题相关部分。

为关键数字、单位、公式符号、引用、图表和论断保留 **来源文件+页/行/表格位置 → 目标源码位置**。直接引用原文时存支持摘录；派生量另列计算依据。逐个核对条件、正负号、指数、下标、精度、表头单位与脚注。证据冲突如实保留，不用未经支持的“纠错”替换原数据。

## 3. 真正编译并完成修复闭环

优先使用任务/资源清单指定的引擎和命令。不要因为 `which` 找不到就宣布没有软件：检查清单中的固定路径。支持直接命令，也支持下面的编译工具：

```bash
python /skills/weekly-skill/scripts/texcheck.py build ACTUAL_PROJECT --main ACTUAL_MAIN.tex --engine xelatex --out /app/output/build --timeout 150
```

上述引擎和路径只是调用示例，必须改成实际要求。`--engine-path /actual/bin/xelatex`、`--bib-path /actual/bin/biber` 可传清单中的绝对可执行路径。默认工作目录为主文件所在目录；若原项目要求从工程根启动，使用 `--working-dir .`。英语常规工程通常 pdfLaTeX；fontspec/unicode-math/xeCJK 需要兼容的 Unicode 引擎；模板说明优先。

每次调用自动建立新的 run-NNNN，不删除历史记录，允许修复后重复相同命令。最新报告固定在指定 out/build-report.json。输出目录可以位于工程内，但不能等于或包含源码目录；管理目录不会被重新复制进工程。真实 argv、cwd、退出码、日志、源码哈希和 PDF 路径都在报告中。

BibTeX 流程为 TeX → BibTeX → TeX 至少两遍；biblatex 使用实际 .bcf 指示的 biber；不要混用两个后端。工具按生成控制文件运行后端，并检查引用和辅助状态是否收敛。Tectonic 仅在任务允许时使用，自动管理其支持的 BibTeX；需要 biber 的工程优先使用清单里的 XeLaTeX/LuaLaTeX。缺包/缺字体要根据真实报错处理，进行一次有依据且允许的依赖修复，避免盲目重装环境。

读最新 build-report.json；编译失败先修最早独立错误，消除根因后级联错误往往一起消失。错误定位辅助：`texcheck.py log ACTUAL.log --out /app/work/diagnostics.json`。编译通过后继续核对未解析引用、重复标签、字体缺字及溢出；有 PDF 并不等于满足这些条件。预算允许就继续修复有进展的问题，不设机械的两轮停止规则。预留最后 120 秒交付。

## 4. 源码、成品和实际结果一起交付

将真实 PDF 放到任务规定的位置，并保留完整可编辑源码及本地依赖，相对路径应可在新目录重建。生成实际页面预览：

```bash
python /skills/weekly-skill/scripts/pdfcheck.py ACTUAL_BUILT.pdf --out /app/output/previews
```

打开实际 PNG 检查首页、改动页、公式/表格与参考文献：无 ??、缺字、裁切、重叠、错误编号或不可读的小字。可用 `--reference ACTUAL_REFERENCE.pdf` 比较真实参考成品；页码索引相同不代表内容语义已经对齐。缺少 PyMuPDF 时用现有 pdftoppm/pdf 工具，不要为换工具耽误交付。

必要时用 `texcheck.py compare ORIGINAL_PROJECT ACTUAL_PROJECT --out /app/output/scientific-delta.json` 标出数值和公式/表格的字面变化，用 `delivery.py diff ORIGINAL_PROJECT ACTUAL_PROJECT --out /app/output/change-records.json` 保存实际差异。脚本只能提示，不能证明语义一致。为每项有意变化补来源理由。

把本次实际结果写进 `/app/output/result.json`，**原始 case_id、每个要求字段、正确类型和真实文件路径逐项检查**。若缺少字段，读契约说明并填写实际内容；不能按字段名猜答案，也不能只链接辅助报告而不回答任务。状态区分完成、部分完成与失败，并明确尚缺哪一项、具体原因及下一步。编译、版式、科学正确性与来源核验分别记录，不能互相替代。

可选最终审计（values 可以直接使用已写好的 result.json）：

```bash
python /skills/weekly-skill/scripts/delivery.py finalize --case /input/case.json --values /app/output/result.json --out /app/output --build /app/output/build/build-report.json
```

文本来源核验可另加 `--evidence ACTUAL_evidence.json`，数组元素为 `{file,line_start,line_end,quote}`，PDF 为 `{file,page,quote}`；视觉/OCR 转录另留核查记录。自然语言契约逐项人工检查后可加 `--manual-contract-checked`。脚本始终保留本次实际内容，并把问题写入独立审计；校验失败仍需修复，但不得把已有稿件退回空白骨架。最后重新打开 result.json 和实际文件确认交付成功。900 秒/64 请求优先用于实质稿件与真实验证，不运行开发示例，不虚构官方分数。
