# 运行时数据说明（RUNTIME-SCHEMA）

版本：1.0；包版本：v1.0.0；生成日期：2026-12-26。

## 1. 文件与加载建议

| 文件 | 内容 | skill 何时读取 |
|---|---|---|
| `manifest.json` | 包版本、范围、统计、状态说明 | 初始化或显示版本时 |
| `knowledge/index.json` | 45 条单元的轻量索引：标题、问法、别名、触发、要点、置信度、复核日期 | 第一阶段召回/自建向量或全文检索 |
| `knowledge/units.jsonl` | **运行时唯一正文数据源**，一行一个单元，UTF-8 | 取回候选的完整正文与字段 |
| `knowledge/topics.json` | 知识领域与各领域单元数 | 过滤、导航 |
| `knowledge/catalog.md` | 按领域分组的人工目录 | 人工审阅，不默认塞给模型 |
| `gaps/gaps.jsonl` | 10 条登记缺口：知识库没有已确认答案的问题 | 无命中或可能命中缺口时 |
| `provenance/evidence.jsonl` | 每条单元的原文摘录、定位、置信度计算依据、核验记录、变更记录 | 仅审计/复核，不默认进入上下文 |
| `provenance/sources-public.json` | W1–W5 公开来源元数据与使用权限提示 | 引用/审计 |
| `tools/kb_lookup.py` | 纯标准库离线词面检索基线，返回 JSON | skill 可直接调用，也可替换为客户自己的检索 |
| `skill-template/SKILL.md` | 可直接改写的 skill 指令模板 | 设计 skill 时参考 |
| `evaluation/retrieval-questions.md` | 60 题回归测试集（45 原问法、5 换问法、5 无答案、5 陷阱） | skill 上线/更新后回归 |

## 2. `knowledge/units.jsonl` 字段

每行一个 JSON 对象，无注释、无 BOM。以下字段供 skill 回答使用：

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | 单元编号 `KU-0001`…`KU-0045`，引用依据时必须显示 |
| `title` | string | 问题式标题 |
| `type` | string | 事实、概念、原理、流程、规则、经验判断、案例之一 |
| `depth` | string | 了解、会做、精通之一 |
| `topic` | string | 11 个知识领域之一（带序号名称） |
| `confidence` | string | 高／中／低，系统计算并允许人工下调；回答时要如实反映风险 |
| `status` | string | 内部流程状态；本包 45 条均为“客户确认”，未改写成“已发布” |
| `sensitivity` | string | 均为“内部”，只限客户内部授权人员使用 |
| `question` | string[] | 员工可能的问法，参与检索与改写 |
| `aliases` | string[] | 别名/缩略语，参与检索 |
| `trigger` | string | 适用工作情境 |
| `scope` | object | `applies_to` 适用范围；`excludes` 排除/限制，回答不得越过 |
| `body` | string | 正文（Markdown），提供给模型的核心内容 |
| `key_points` | string[] | 核对过的要点；可辅助压缩但不得改变数字、单位、限定词 |
| `criteria` | string[] | 判断标准（规则/流程类常有）；可用于核对清单 |
| `open_questions` | string[] | 使用注意事项或低置信/下调原因；非空时回答必须提示局限 |
| `validity` | object | `source_version`、`effective_from`、`review_cycle` 等时效字段 |
| `next_review_at` | string | 下次复核日期（当前为 2027-03-26） |
| `unit_version` | string | 单元版本（本包均为 v1.0） |
| `evidence_source_ids` | string[] | 该单元依据的来源编号（W1–W5），引用出处时可用 |
| `review` | object | 客户方业务人员评审标记：`business_staff_reviewed`、`reviewer_roles`、`reviewed_at`；`industry_expert_reviewed` 固定为 false。业务评审不等于行业专家审核 |

本包不把 `evidence` 原文摘录放入运行时行，避免上下文浪费；需要核对原文时读 `provenance/evidence.jsonl` 同 `id` 的记录。`provenance` 不参与召回，不直接喂给最终回答模型。

## 3. `tools/kb_lookup.py` 输出

调用：

```text
python tools/kb_lookup.py "固定期限合同最长多久？" --top 5 --json
python tools/kb_lookup.py --id KU-0009 --json
python tools/kb_lookup.py --gaps --json
python tools/kb_lookup.py --stats --json
```

JSON 顶层键：

- `query`、`retriever`：查询与检索器标识。
- `matches[]`：按 `score` 降序，包含完整运行时字段和 `score`。`score` 仅为离线词面相关性，不是置信度；单元可信度看 `confidence`。
- `gap_warnings[]`：与查询可能相关的已登记缺口（`need_id`、`topic`、`reason`、`need_text`、`runtime_guidance`）；命中时不得编造答案。
- `answer_policy`：固定的回答约束提示。

该工具是**无依赖基线检索**，只负责召回，不生成答案、不做语义推理、不联网。客户可换成自己的 BM25/向量/混合检索；无论哪种检索，都必须保留“只根据命中单元回答、标注单元编号、处理缺口”的约束。

## 4. 置信度与时效的运行时处理

| 情况 | skill 应答要求 |
|---|---|
| `confidence=高` | 可给出确定表述，仍注明依据单元与适用条件；如正文提示公开来源、企业做法待确认，不得推断企业实际做法 |
| `confidence=中`（KU-0017、KU-0039、KU-0045） | 在答案中明确“中等置信/仅供参考”，同时给出 `open_questions` 中的限制；正式决策前核对原始法规、官方费率或专业意见 |
| `confidence=低`（KU-0008） | 明确“低置信、经验性、非制度”，只作为核对资料的操作线索，不表述为法定义务 |
| 单元有 `open_questions` | 将核心限制用简洁中文展示，不得省略后把内容说得更绝对 |
| `next_review_at` 已过期 | 不 silently 使用；提示需复核并优先查官方法规更新 |
| `gap_warnings` 非空或无可靠命中 | 回答“当前知识库未找到可直接回答的已确认依据”，说明缺口领域；不得用常识补写，不拿相近单元冒充答案；建议向客户当地 HR、法务或印尼律师确认 |
| 问企业自身制度、薪酬结构、考勤规则、历史案例 | 知识库只含公开法律规则/官方说明，不含客户内部制度；明确“无法确认贵司做法”，可给一般法律参考但不得当作企业实际 |

## 5. 内容边界

- 全部为公开官方来源（UU 27/2026 官方电子书、JDIH 官方详情摘要、BPJS 官方说明）形成的通用规则与提示，不含客户内部材料或个人信息；`sensitivity=公开`，可公开免费发布，引用官方来源时需标注来源与链接。
- 规则类正文已写明版本/生效日期；现行法为 UU No. 27 Tahun 2026（2026-10-28 生效），取代 UU 13/2003。仍以旧法、旧模板或旧案例直接作答属于错误。
- 10 条缺口（含 PPh 21 独立需求、地方最低工资具体数额、部分社保经办、外部争议程序期限、核验清单、公开案例、因果/视角类部分需求）没有单元，见 `gaps/gaps.jsonl`。
- 行业专家未审核；不替代律师意见。涉及解除、争议、行政处罚、金额/期限重大决策，提示客户咨询有资质的印尼法律顾问。
