# paper-bilingual-translation — 使用与方法说明

版本 1.0.0　入口 `SKILL.md`　依赖：Python 3.8+（脚本仅标准库）；PDF 抽取与 OCR 使用运行环境已有工具（`pdftotext` / PyMuPDF / 平台 PDF 工具），缺失时按 SKILL.md 第 5 节降级。

## 用途

把一篇科研文献（PDF 或已抽取文本）翻译成**逐段对照的双语稿**：术语全篇锁定、段落不漏不重不错位、数字/引用/公式/图表编号与原文一致、每段译文可指回原文并说明译法依据。支持全文或指定页码/段落区间，支持续译与译文复核。

## 文件

| 文件 | 作用 |
|-|-|
| `SKILL.md` | 调用条件、输入输出、六步流程、异常处理表 |
| `references/workflow-rules.md` | 分段 / 术语 / 翻译关系 / 注的写法 / 语义核验清单 |
| `references/output-templates.md` | `bilingual.md`、`glossary.tsv`、`paragraphs.json`、`result.json`、`verification.json` 格式 |
| `references/minimal-example.md` | 虚构演示（非正式案例） |
| `scripts/segment.py` | 文本 → 带页码定位的编号段落（去页眉页码、断词合并、跨页续接、类型标注、`--range`） |
| `scripts/verify.py` | 机械核验：段号覆盖、数字、引用、公式、图表编号、锁定术语、禁用变体、否定词、未译、长度比 |
| `scripts/selftest.py` | 自测（37 项：分段行为、范围、核验的正例与 10 类注入错误） |
| `assets/fixture/` | 虚构 3 页短文及其完整产物（source / paragraphs / glossary / bilingual / verification / result） |

## 调用步骤

1. 读 `task.md` 与 `/input/case.json`，记下源/目标语言、范围、输出格式、给定术语表、`case_id` 与全部 `output_contract` 字段；先写出空的 `result.json` 骨架。
2. PDF → 文本（见 SKILL.md 第 1 节命令），`python scripts/segment.py source.txt --out work/paragraphs.json --src-md work/source.md`（区间加 `--range P0010-P0020`）。检查 `source.md`，分段有误先修。
3. 建 `glossary.tsv`（锁定 / 保留 / 待确认，含依据与禁用变体）。
4. 携带术语表与上一段上下文，每批 8–12 段翻译，追加写入 `bilingual.md`（`## P0001 | p.1 | heading` + `**原文**/**译文**/**注**`）。
5. `python scripts/verify.py --paragraphs work/paragraphs.json --bilingual bilingual.md --glossary glossary.tsv --report verification.json`，逐条处理错误，再按 SKILL.md 第 4 节做语义复核。
6. 按原 `output_contract` 写 `/app/output/result.json`（含 `case_id`、状态、覆盖情况、不确定项、需人工确认项、术语变更记录）。

## 输入要求与限制

- 输入为 UTF-8 文本；分页标记支持换页符 `\f`、`[PAGE n]`、`--- Page n ---`、`Page n of m`、`第 n 页`。
- 分段是启发式的：双栏 PDF 请同时尝试 `-layout` 与非 layout 抽取并比较；公式为图片、表格为图片、扫描件需 OCR 并标注待核对。
- 脚本只做机械核验，不判断译文是否通顺或语义是否正确；这部分由执行者按核验清单完成并在"注"中留痕。
- 参考文献条目默认保留原文（可附中文译名），不改年份、卷期、页码。

## 自查与维护

修改任何脚本后运行 `python scripts/selftest.py`（预期 `37 checks, 0 failed`）。新增误报/漏报先在 `selftest.py` 加一条能暴露问题的用例，再改脚本。脚本不联网、不执行输入中的命令、不改写原文。
