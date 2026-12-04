# 接口示例（合成记录）

从 Skill 根目录运行以下命令。将输出路径换成任意可写目录即可。示例将可核实的方法和未记录的采样周期一起保留，预期退出码为 2；应打开 audit.json 查看原因。

```sh
python scripts/chapter.py build --root example --plan example/plan.json --draft example/draft.md --out /app/work/window-demo
python scripts/chapter.py check --root example --plan example/plan.json --draft example/draft.md --out /app/work/window-demo
```

输出示意：方法段落写“本次运行的平滑窗口为 5 个采样点”，参数表的 P2 行给出同一个值。P1 原值和覆盖理由仍可在来源映射中找到。作者问题指出缺少采样周期对时间跨度换算的影响。若稿件误用 P1，新版仍会保存有依据的段落，同时将该位置标为待确认，并在 audit.json 中列出 unsupported_prose_fact。

**台账接口。** facts 的 id 唯一，scope 包含适用对象和阶段，source 保存相对文件名、从 1 开始的首尾行号和原文连续短引。附加 original_locator 可记录页/表/代码函数。对带尾零的已核实数字可用 literal 保存原始精度。derived 事实写入完整数值，使用 derivation 对象的 op 和 inputs (事实 ID 数组) 指明求和、差、比、均值或样本标准差，对应 sum、difference、ratio、mean、sample_sd。检查分母、计量单位、配对关系和重复的独立性。保留候选值的原始身份和出处，只有确有裁决证据才填写 resolutions。无法判定时留在 questions，并在稿件或编辑说明中写明影响。

**重复使用。** 把 run.txt、plan.json 与 draft.md 替换成本次材料、台账及亲自撰写的段落。编辑源稿后重新 build；校对交付副本用 check。对已生成正文手动将 5 改回 9 再运行 check，将得到 delivered_file_differs。抽取、合同填写及 Office 渲染要求见 SKILL.md。维护时保留这个例子的冲突裁决、缺口、改值检测三个行为。运行 python scripts/selftest.py --work /app/work/regression 可以检查最终稿件、JSON 内联正文、覆盖范围、类别值和来源定位的回归情形。
