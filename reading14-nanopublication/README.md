# Evidence Nanopublication 2.0

参赛题目：阅读14｜Nanopublication，product-arena-09-0e8befd4。维护者 wpz-0。代码与原创文档 MIT 许可；源论文和第三方软件保留各自许可。

本 Skill 面向实际科学材料的断言拆解、最小证据、来源追溯和机器导出。安装整个目录后由宿主 Agent 阅读 SKILL.md。Python 3.9+ 标准库支持文本、DOCX、HTML 和导出；PDF 需要预装 PyMuPDF 或 Poppler。JSON Schema 优先使用已装 jsonschema，无依赖时仅验证明确支持的子集，不默默略过约束。无需额外模型 API、账号或在线服务。

## 完整调用

```bash
python scripts/workflow.py prepare --case /input/case.json --work /app/work --out /app/output
# 阅读实际 task、brief.md、candidates.md；填 metadata.json 和 claims.json
python scripts/np.py metadata --index /app/work/source-index.json --values /app/work/metadata.json
python scripts/workflow.py build --work /app/work --out /app/output/np
# 根据任务特有字段填写 contract-values.json；无额外字段时省略 --values
python scripts/workflow.py finalize --case /input/case.json --index /app/work/source-index.json --result /app/output/np/result.json --values /app/work/contract-values.json --out /app/output
```

SKILL.md 是执行入口；references/contract.md 是字段字典，rules.md 是拆解规则与词表，interoperability.md 是 RDF 边界。references/examples.md 与 scripts/selftest*.py 内的 20 条教学断言完全为合成内容，不是正式案例。运行 `python scripts/selftest_v2.py` 可检查安装与回归。

## 从 v1 改了什么

- 自动落盘 partial、发现实际材料、生成精确候选清单和原始契约计划；可按 candidate_id 引用证据，减少重复抄录。
- 数值/负号/指数/百分号/单位、否定作用域、情态、实体/条件、相关变因果和复合断言风险有可定位的检查结果；误报必须给具体复核理由并保留警告。
- 最终交付重新检查当前源文件与证据，并验证原始字段、嵌套类型、枚举、必需项与严格额外字段约束，不能用 status 值绕过失败。
- 支持 DOCX 表格逻辑行、HTML 可见文本；没有物理分页的材料写 page=null，避免假页码。
- 增加 JSON-LD 四图数据集，与 TriG 共享草稿 URI；使用 http 临时图标识，不冒充已签名/已发布 nanopublication。
- 相同范围下的不同 has_value 估计提示冲突候选，保留双边证据及冲突关系；不自动挑一个数字。
- 单独生成证据表、来源表、人读报告和递归工件哈希清单。

## 分数和参考来源

2026-12-03 查询：本人 v1 attempt 138901 正式得分 69；另一较早版本 138856 得 66。公开榜首返回 73879 与 126036，均为 83。没有获得详细扣分日志权限，评论为空；没有把分数变化归因于未经验证的原因。旧的 .jsonld/.trig 资源拒收问题通过仅打包允许的 UTF-8 文本资源规避，序列化在运行时生成。

阅读了以下公开同题实现，借鉴工作流设计思路，v2 代码自主编写，并未复制第三方源码或正式答案：

- [Sumnesoon/bohrium-reading-14-nanopublication](https://github.com/Sumnesoon/bohrium-reading-14-nanopublication)：候选证据、契约字段组装与最终产物检查。
- [wrunze325-dot/bohrium-nanopublication-skill](https://github.com/wrunze325-dot/bohrium-nanopublication-skill)：数字/否定/情态等可复现风险检查与字段字典。
- [Lionel-buct/bohrium-reading14-nanopublication](https://github.com/Lionel-buct/bohrium-reading14-nanopublication)：契约优先、来源单元与最终复核流程。
- [knowledgepixels/nanopub-skill](https://github.com/knowledgepixels/nanopub-skill)：四图语义与临时 http URI 的边界；网络签名/发布没有加入默认流程。

前三个仓库与榜首 83 分提交的源码关联尚未证实，因此不将它们宣称为已验证的 83 分作品。本地开发检查和真实非正式材料验证仅说明软件行为，正式增益和成绩由平台实跑决定。提交包不包含正式案例答案、评测白板、评分修改或伪造基线。

## 限制

本地验证（2026-12-03，非正式评测）：60 项回归检查通过；20 条合成断言生成 80 个命名图，TriG 与 JSON-LD 解析后的四元组完全一致。另用实际下载的 [Attention Is All You Need v7](https://arxiv.org/abs/1706.03762v7) PDF 验证 3 条断言记录及严格输出契约，保留其中 2 条内部数值冲突记录，并确认强行将两者作为已解决结果会触发复核错误。实际源图已检查，未将演示输出放入 Skill 包，也未将这些检查称为官方增益。

同条件软件对照：相同合成源文本、相同 8 类缺陷注入，故意保留修改前的人工复核记录以测试残余错误。v1 两个正常控制通过、8 类缺陷均未被软件拦截；v2 正常控制通过，8 类缺陷均给出对应错误码（数值、负号、单位、否定、情态、相关变因果、主体、人群）。这是机械检查器的回归对照，不是基础 Agent/Skill Agent 的提取正确率或正式增益。

候选排序不证明全文覆盖；正则风险信号可能误报或漏报，尤其跨语言、复杂否定和符号换算。六维语义复核仍由 Agent 对照原文完成。OCR、复杂图表和布局需源图复核，缺失软件或证据须保留可接管的 partial。自定义本地关系词表不等同于已验证的外部 ontology。本地 RDF 草稿未注册、未签名、未计算 trusty URI。未知来源字段保留 null 与理由，不能编造。
