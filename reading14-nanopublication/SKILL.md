---
name: evidence-nanopublication
description: 将实际科研材料拆成有条件限定的原子断言，绑定最小原文证据，检查数字、否定、情态、来源与输出契约，并导出 JSON、JSONL、CSV 和四图 RDF 草稿。用于科研断言抽取、证据对齐、来源追溯和 nanopublication 导出。
---

# Evidence Nanopublication 2.0

产物是可逐条复核的断言与证据，不是把摘要整段塞进一个字段。语义判断由调用本 Skill 的 Agent 完成；脚本负责源文件读取、精确定位、风险检查、序列化和契约验证。机械通过不证明科学结论为真。

## 先完成一次可交付流程

读取实际 `/input/case.json`、`/input/task.md`（或任务给出的 task.md）和存在时的 `environment/resources.yaml`。记下真实 case_id、问题、覆盖章节、数量、语言和原始 output_contract。文件名、领域标签和示例不是论文事实。Skill 通常在 `/skills/weekly-skill`；先定位脚本，令 `SKILL` 指向本文件所在目录。使用 Python 3.9+ 和已有依赖；文本/DOCX/HTML/JSON 核心流程不联网、不需 API key，PDF 使用 PyMuPDF 或 Poppler。不要在正式案例中跑自测代替任务。

```bash
python "$SKILL/scripts/workflow.py" prepare --case /input/case.json --work /app/work --out /app/output
```

prepare 先落盘诚实的 partial，再读取实际材料，生成 `source-index.json`、`brief.md`、`candidates.md`/`.json`、`metadata.json`、`contract-plan.json`、空 `claims.json`。可用 `--materials ACTUAL.pdf OTHER.docx` 明确指定来源。材料清单有误时纠正实际路径再运行；不得拿自带示例替代。所有中间件在 `/app/work`，实际交付在 `/app/output`。

读 brief 和候选清单后，回到候选所在原文块及附近方法/标题/图注。候选按信息线索排序，不是全文覆盖证明；范围要求涵盖的章节、主要结果、条件、消融与限制，仍需逐项核对。对长论文按章节有目的地补读，勿将参考文献的数值当作本文结果。PDF 表格、双栏或图内证据必须渲染相应页面复核行列、单位、图例和脚注。DOCX/文本没有可靠物理分页时，page=null，保留逻辑块定位，不编造页码。

## 写断言：每条可独立判真假

读 [references/rules.md](references/rules.md) 的原子性与最小证据规则；字段见 [references/contract.md](references/contract.md)。直接编辑 `/app/work/claims.json`，保留真实 case_id。先完成能确定的一小批并 build 落盘，再补到任务要求的覆盖范围，不把全部结果攒到最后。

每条：`id,text,subject,predicate,object,qualifiers,polarity,modality,status,evidence,confidence,review`。核心原则：

- 一个主体、一种关系、一个独立结论；并列指标、比较和机制主张分别拆。区间上下限、单位、CI、分母属于同一估计，不能为凑数拆开。
- 每条分别携带人群/材料、时间、剂量、指标、比较对象和实验条件。不能让拆出的子断言依赖被删除的父句。
- 保留否定和强度：may 不变成已证明，相关不变成因果，未显著不等于无效或等效。代词先消歧，并附用于消歧的上下文证据。来源引用的别篇研究保留二手归属。
- `polarity=positive|negative`；`modality=asserted|tentative|hypothetical`；`status=supported|inferred|insufficient_evidence|conflicting|unresolved|source_unavailable`。原文没报告不是 negative。
- predicate 选受控词表：`increases,decreases,associated_with,correlates_with,causes,inhibits,activates,has_value,has_property,outperforms,underperforms,uses_method,uses_material,evaluated_on,has_limitation,defines,measures,part_of,instance_of,has_parameter,proposes,supports,contradicts,no_significant_difference,reports`。无法准确归类时保留原措辞并说明 reports 的边界，不猜外部 ontology ID。

证据可只引用候选编号，脚本补齐源 ID、块、quote 和位置：

```json
{"case_id":"COPY_ACTUAL_CASE_ID","claims":[{"id":"C1","text":"根据实际原文写一条有范围限定的完整断言","subject":"实际主体","predicate":"has_value","object":"实际测量对象","qualifiers":{},"polarity":"positive","modality":"asserted","status":"supported","evidence":[{"candidate_id":"COPY_ACTUAL_CANDIDATE_ID","role":"supports","type":"direct"}],"confidence":{"level":"high","basis":"这条证据为什么足够；有何读取限制"},"review":{"subject":true,"relation":true,"direction":true,"scope":true,"strength":true,"minimality":true,"basis":"针对这条断言逐项复核的具体依据"}}],"uncertainties":[],"change_log":[]}
```

这只是接口形状，必须替换为当前材料内容，不能提交占位文本。也可直接用 `source_id,block_id,quote,start?,end?,role,type`。quote 永远保留原文，不翻译、不拼接；多个片段用多个 evidence。指定更短的 quote 会重新精确绑定；同块重复引文需明确 start/end。`role=context` 不能单独充当支持。跨图表时分别引用值、表头、图注、条件；`minimality_basis` 解释较长引文为何无法再短。间接推断标 inferred，列出所有前提、作者或整理者身份及 derivation，不冒充直接结果。

## 来源元数据与跨语言对齐

从实际首页/正文或明确的来源元数据核对 title、authors、year、version、doi/arxiv、url。文献年份与所读版本修订年份分别记录，源文件哈希由脚本生成。缺项保留 null/[]，说明理由；不要从任务标题、文件名或常识补造。修改 `/app/work/metadata.json`（按 source_id 索引），再运行：

```bash
python "$SKILL/scripts/np.py" metadata --index /app/work/source-index.json --values /app/work/metadata.json
```

只修改元数据，不改原文。元数据或 OCR 块变更后必须重新 build/finalize。论文作者属于文献来源，整理 Agent 属于发布信息，不能互相冒充。

断言语言服从任务，quote 保留源语言。实体的译名/简称不同于原文时，可增加 `entity_mentions:{"subject":"原文称谓","object":"原文称谓"}`；这只是原文词面对齐，不证明翻译等价，仍需人工核对。

## Build、修复、按契约交付

```bash
python "$SKILL/scripts/workflow.py" build --work /app/work --out /app/output/np --creator "实际整理者标签"
```

读 `np/validation.json`。错误定位到 claim_id 与代码。修正断言、证据、范围或字段再 build：

- `number_not_supported`：数值、符号、指数或百分号与证据不一致；核对原值及单位。
- `unit_not_supported`：单位缺失/改变；需要换算时给出原值、算式与依据。
- `entity_alignment_review` / `qualifier_alignment_review`：实体、范围或比较对象可能未对上，补真正的上下文或等价原文称谓。
- `negation_scope_review` / `negative_polarity_unsupported`：判断否定修饰主关系还是条件，不能机械反转整句。
- `hedging_may_be_lost` / `association_to_causation`：保留原文证据强度；没有因果依据就降低关系强度。
- `compound_assertion`：检查是否应拆独立结果；`long_evidence_needs_minimality`：缩到最小充分片段。
- `numeric_conflict_requires_review`：同主体/指标/范围报告不同 value。核对是否确为同一实验；若仍冲突，保留双边、相互 conflicts_with，并将记录标 conflicting；不能把证据位置伪装成不同实验条件。

规则可能误报。确认是误报或有可复算的换算后，才为该代码写 `risk_reviews:{"具体代码":{"decision":"accepted_with_reason","basis":"具体语法作用域、原文位置或换算式"}}`。这会保留 reviewed 警告，不删除发现。不能用通用理由批量放行、为过检查改坏断言或一律降为 unresolved。`review` 的六项是语义复核记录，不是自动真值证书。

`build` 生成 canonical result、JSONL、CSV、TriG、JSON-LD；它们还不是任务指定的最终字段。阅读 contract-plan，向 `/app/work/contract-values.json` 填写任务特有字段（如覆盖说明、指定表格/报告文本、语义改名后的数组）。保留原始字段名、类型、嵌套结构、枚举和要求的语言；不因有通用 claims 就省略任务字段。claims/assertions/nanopublications 等常见字段可自动对应 canonical；若合同定义不同，手工提供符合实际语义的值并核对与 canonical 一致。

```bash
python "$SKILL/scripts/workflow.py" finalize --case /input/case.json --index /app/work/source-index.json --result /app/output/np/result.json --values /app/work/contract-values.json --out /app/output
```

没有额外字段可省略 `--values`。finalize 重新检查来源、证据和 case_id，验证原始契约（优先 preinstalled jsonschema；无依赖时明确限定的 schema 子集），再写根目录 `result.json`、`delivery-validation.json`、证据 JSONL/CSV、来源表、`report.md`、工件哈希清单。字段缺失或类型错误必须修复；不能用 values 把 partial/失败提升为 success。schema 未支持的约束需用已有标准验证工具检查，不声称未检查的约束通过。

最后检查根 result.json 真实 case_id、任务范围和条数、全部必填字段、每条证据/来源、状态/不确定性与实际工件一致。实际要求的序列化、报告和附件必须存在。严格 additionalProperties=false 时，核验说明放独立报告，不向 result 塞额外字段。未交完的项必须具名说明。

## 异常与时间预算

缺源保留请求项和 source_unavailable；未找到充分支持用 insufficient_evidence；矛盾保留双边证据、条件及 conflicting；读不清实体/数值用 unresolved。缺元数据逐字段说明。扫描 PDF 先用已装 OCR/渲染工具，核对后以 `np.py add-block` 登记转录文件、真实页码、图表位置和复核说明；禁止伪造源文本和 PDF 字节偏移。多栏、续表和公式不得只凭自动文本判断关系。

平台预算 64 次模型请求、900 秒。优先完成实际读取→一批断言→build→finalize；预留最后 60 秒给契约和文件自查。有不确定项也保留已完成结果。不要在正式案例中联网找其他答案、跑演示、反复装依赖或扩大成完整 nanopub 发布系统。网络发布、身份/签名、trusty URI 不在默认流程，所有 RDF 是未签名的本地草稿。

开发自测：`python scripts/selftest_v2.py`；20 条教学样例在 [references/examples.md](references/examples.md)，不属于正式案例。RDF 细节见 [references/interoperability.md](references/interoperability.md)。维护者 wpz-0，版本 2.0.0。
