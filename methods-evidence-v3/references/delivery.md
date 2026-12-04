# 最终交付接口

plan.json 除 facts、resolutions、questions、changes 外，可以包含下方两个对象。示例仅说明软件接口。逐项读原始 output_contract 后填写 pointer、type、enum 和 contract_locator。原合同为自然语言时，由 Agent 记录其要求与定位，再进行机械类型检查。机械检查后仍需对照原文复核遗漏项。

```json
{
  "coverage": {
    "steps": {"state":"supported","paragraphs":[2],"fact_ids":["S1"]},
    "settings": {"state":"supported","paragraphs":[3],"fact_ids":["H1"]},
    "parameters": {"state":"supported","paragraphs":[2],"fact_ids":["P2"]},
    "data": {"state":"open","reason":"数据版本未记录","impact":"跨版本可复现性待核验","question_ids":["Q2"]},
    "comparisons": {"state":"not_applicable","reason":"本案只补写信号处理步骤","impact":"本案范围内无需基线优越性结论"},
    "reproducibility_limits": {"state":"supported","paragraphs":[4],"fact_ids":["R1"]}
  },
  "delivery": {
    "required": [
      {"pointer":"/case_id","type":"string","contract_locator":"case.json.output_contract.case_id"},
      {"pointer":"/manuscript/text","type":"string","contract_locator":"task.md 输出要求：稿件全文"}
    ],
    "bindings": [
      {"pointer":"/manuscript/text","file":"chapter.md","mode":"text"}
    ]
  }
}
```

paragraphs 使用 source-map.json 实际生成的段落序号，包括标题。supported 条目的 fact_ids 必须在这些段落实际使用，并通过来源检查。open 条目须引用仍待回答的 questions ID，记录证据不足对结论的具体影响。not_applicable 按案例实际范围解释。

required 采用 RFC 6901 JSON Pointer，支持嵌套对象和数组索引，转义 / 为 ~1、~ 为 ~0。type 可为 string、object、array、boolean、integer、number、null。枚举值仅照录原合同。case_id 必须与原始案例和台账相同。把合同的必填子字段全部列入 required。

bindings 的 mode=text 对照 result.json 字段中的全文与文件内容。mode=path 对照该字段与相对路径，并确认文件存在。文件应位于输出目录内。对 DOCX 等二进制编辑稿可以绑定 path，最终渲染和内容仍由 Agent 检查。原合同要求多段内联字段时，应为各段保存对应文件并分别绑定。

工具输出 delivery-audit.json，包含错误位置、未结问题及已绑定文件的 SHA256。它检查实际附件和内联结果的字节一致性、已声明字段的类型、证据 ID 使用及覆盖声明。它依赖 Agent 完整转录原合同并正确进行科学判断。完整六类覆盖、字段检查和问题记录共同用于最后修稿。
