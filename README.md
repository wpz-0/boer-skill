# boer-skill

收录参加 play.bohrium.com「Skill 创作」系列题目的作品（科研文献阅读 / 写作类 Agent Skill）。

| 目录 | 题目 | 说明 |
|-|-|-|
| [`paper-bilingual-translation/`](paper-bilingual-translation/) | 阅读03｜文献翻译 | 术语锁定 + 段落对齐 + 脚本核验的双语对照翻译 Skill（`segment.py` 分段编号、`verify.py` 机械核验、`selftest.py` 自测 37 项）。入口 `paper-bilingual-translation/SKILL.md`。 |
| 仓库根目录（`SKILL.md`、`scripts/lt.py`） | 阅读03｜文献翻译 | 另一版文献翻译工作流（`lt.py` 单脚本：ingest / batch / render / result）。 |

两个版本可独立使用，均只依赖 Python 3 标准库；PDF 抽取与 OCR 使用运行环境已有工具。
