# idn-employment-law-kb-v1.0.0

印尼用工法律法规离线知识库成品包（供自建 skill 读取，公开免费发布）。

- 请先读 **`HANDOVER.md`**：包结构、skill 集成方法、回答约束、置信度/缺口与验收。
- 运行时字段与工具：`RUNTIME-SCHEMA.md`；可直接改写的 skill 指令：`skill-template/SKILL.md`。
- 快速试用（Python 3.8+，无第三方依赖）：

```bash
python tools/kb_lookup.py "固定期限合同最长多久？" --top 3 --json
python tools/kb_lookup.py --gaps --json
```

- 运行时正文：`knowledge/units.jsonl`（45 行，一行一单元）；缺口：`gaps/gaps.jsonl`（10 行）。
- 解压后校验：`sha256sum -c SHA256SUMS`（Windows 用 `Get-FileHash <file> -Algorithm SHA256` 对照）。

使用范围：公开免费使用；所有单元为公开官方来源形成的通用规则，不含任何客户内部制度或个案；不替代律师意见。
