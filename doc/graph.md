# graph — 从 HEAD 可达的提交图（B）

只读扩展命令：从当前 HEAD 出发，沿**全部父边**做广度优先搜索（BFS），按层列出可达提交。
不读工作区、暂存区或 blob，不修改任何文件或 `.gitlet` 状态。

## 用法与输出格式

```text
python gitlet.py graph        # 不接受任何参数
```

每个可达提交输出一行，字段间用单个空格分隔：

```text
最短距离 短ID 父ID列表 分支标签 消息
```

- **最短距离**：从 HEAD 沿父边到该提交的最少边数，HEAD 为 0。
- **短ID**：40 位提交 ID 的前 7 位；**父ID列表**：按提交内父列表顺序取前 7 位，半角逗号连接，根提交写 `-`。
- **分支标签**：先建立 `提交ID → 分支列表` 索引；指向同一提交的分支按**原名**排序，当前分支名前加 `*`，再逗号连接；无分支指向写 `-`。
- **消息**：回车 `\r` 与换行 `\n` 分别替换为字面量 `\r`、`\n`，其余字符原样保留。
- 行序即 BFS 出队序（同层按父列表入队顺序）；无表头、无空行，末行带一个换行。

## 手算样例（任务书）

初始 `R` 上建 `side`；`master` 提交文件 a 得 `L`；`side` 提交文件 b 得 `T`；回 `master` 合并 `side` 得 `M`（父列表 `[L, T]`）：

```text
0 M L,T *master Merged side into master.
1 L R - left
1 T R side right
2 R - - initial commit
```

BFS 过程：出队 `M`，按父顺序入队 `L`、`T`（距离 1）；出队 `L`，入队 `R`（距离 2）；
出队 `T`，父 `R` 已在入队时记录而跳过；出队 `R`。因此 `R` 只出现一次且距离为 2。
测试 `tests/test_graph.py` 用创建时拿到的真实前 7 位 ID 逐字比对上述全文。

本机真实演示输出（内容 a、b；ID 含提交时间，重跑会不同）：

```text
0 71cad9d c9ea500,f873b77 *master Merged side into master.
1 c9ea500 29cfd25 - left
1 f873b77 29cfd25 side right
2 29cfd25 - - initial commit
```

## 核心算法

```python
require(not args, "Incorrect operands.")          # 拒绝任何参数
labels = {}                                       # 1. 分支索引：ID -> [标签]
for name in sorted(repo.state["branches"]):       #    按原名排序
    tag = ("*" if name == repo.state["current"] else "") + name
    labels.setdefault(repo.state["branches"][name], []).append(tag)

distance = {start: 0}                             # 2. 从 HEAD 迭代 BFS
queue, rows = deque([start]), []
while queue:
    oid = queue.popleft()
    record = repo.commit(oid)
    rows.append((distance[oid], oid, record["parents"], record["message"]))
    for parent in record["parents"]:              #    全部父边，按父列表顺序
        if parent not in distance:                #    入队时去重
            distance[parent] = distance[oid] + 1
            queue.append(parent)

for dist, oid, parents, message in rows:          # 3. BFS 完成后统一输出
    ...                                           #    父/标签逗号连接，空则 "-"；转义 \r \n
```

要点：

1. **迭代 BFS**：用 `deque` 而非递归，长线性历史不会触发递归深度上限；
   每个提交只在**入队时**登记一次距离，故 `distance` 即最短距离，且天然去重。
2. **遍历全部父边**：第二父边不可省。若像 `log` 那样只走 `parents[0]`，上例从 `M`
   只能得到 `M,L,R`，被合并分支的 `T` 及其 `side` 标签全部消失，可达图不完整、
   距离也会偏大；因此必须按 `parents` 原顺序逐条检查，也不能按提交时间排序。
3. **先建标签索引、BFS 后再输出**：标签按原名 `sorted` 后追加，`*` 只加在当前分支名前
   （如 `alpha,beta,*master,zeta`）；输出阶段不再访问仓库，异常不会留下半截输出。
4. **只读**：仅读取 `repo.head`、`state["branches"]/["current"]` 与 `repo.commit`（只读 commits 对象），
   不调用 `save`/`advance`/`store`，不读工作区。

## 复杂度

设 V 为从 HEAD 可达的提交数，E 为这些提交的父边总数（每个提交至多 2 父，E ≤ 2V），
B 为仓库分支总数，输出文本总长度为 S。

| 阶段 | 时间 | 额外空间 | 说明 |
| --- | --- | --- | --- |
| 分支标签索引 | O(B log B) | O(B) | 排序分支名，每个分支在对应提交的标签表中存一次 |
| BFS 遍历 | O(V + E) | O(V) | 每个可达提交 `repo.commit` 解析一次（对象读取/JSON 解析与对象大小成正比），每条父边检查一次；`distance`、`queue`、`rows` 各至多 O(V) |
| 输出 | O(S) | O(1) 额外（输出缓冲除外） | 每行拼接短 ID、父列表、标签与消息 |

合计：**时间 O(B log B + V + E + S)**（消息转义与打印计入 S；通常 E=O(V)，即 O(V + B log B + S)），
**额外空间 O(V + B)**（不计仓库已有对象与输出缓冲）。边只在扫描父列表时访问，不另存邻接表。

## 失败边界

| 输入/状态 | 行为 |
| --- | --- |
| 任意多余参数（如 `extra`、`-- extra`、空串） | `Incorrect operands.`，退出码 1，stdout 为空 |
| 失败路径 | stderr 为空，工作区与 `.gitlet` 字节级不变 |
| 成功路径 | 退出码 0，工作区与 `.gitlet` 字节级不变（含脏工作区、暂存区、未跟踪文件干扰） |
| 未 `init` 的目录 | 由入口 `Repo` 初始化阶段报 `Not in an initialized Gitlet directory.`，与本扩展无关 |
| 提交对象缺失或损坏 | `repo.commit` 的 `Error` 原样向上抛出，因输出在 BFS 之后，不会打印部分行 |

## 演示命令

```powershell
python gitlet.py init
python gitlet.py branch side
Set-Content a A -NoNewline; python gitlet.py add a; python gitlet.py commit "left"
python gitlet.py checkout side
Set-Content b B -NoNewline; python gitlet.py add b; python gitlet.py commit "right"
python gitlet.py checkout master
python gitlet.py merge side
python gitlet.py graph
```

输出即上文「本机真实演示输出」四行；`graph extra` 返回 `Incorrect operands.` 且退出码为 1。

## 真实测试结果

环境：Python 3.12.7，Windows（代码只用标准库 `collections.deque` 与 `core.repo.require`，兼容 Python 3.11）。
`tests/test_graph.py` 继承 `tests.cli.CLI`，共 8 个测试方法，全部通过真实子进程 CLI 断言：

```text
python -m unittest tests.test_graph -v
Ran 8 tests in 14.523s
OK

python -m unittest discover -v
Ran 33 tests in 105.153s
OK        # 含已有 CLI / merge / diff 回归，无破坏
```

覆盖情形：初始单节点、线性历史 BFS 距离顺序、任务书菱形手算例（第二父边、公共祖先去重、
真实前 7 位 ID 全文比对）、同头多分支标签按原名排序与星号位置、分叉后排除他支独有提交、
多行消息 `\r`/`\n` 转义、多余参数拒绝、成功（含脏工作区/暂存区）与失败两种只读 `self.image()` 断言。

## AI 帮助与本人核查内容

实现、测试与本文初稿由 AI（对话助手）起草；提交者对照任务书核查了：字段顺序与单空格分隔、
短 ID 7 位、父列表与标签的逗号连接及空值 `-`、标签按原名排序后加星号、CR/LF 转义、
BFS 入队去重与父列表顺序（整个流程用真实 CLI 输出逐字复核），并确认只新增
`extras/graph.py`、`tests/test_graph.py`、`doc/graph.md` 三个文件，未改动核心代码、
入口、已有测试或其他成员文件。文中的演示输出与测试摘要均来自本机真实执行。

## 答辩自测题

菱形样例中，如果把去重从「入队时」挪到「出队时」才判断，会发生什么？
—— 出队 `L` 时 `R` 入队，出队 `T` 时 `R` 又入队一次；`R` 会被重复打印（除非另设已输出集合），
`distance` 也不再能防重。更严重的是分层菱形 DAG 中队列会随路径数指数膨胀；因此必须在
**入队时**用 `distance` 标记已发现，才能保证每个提交只解析、只入队、只输出一次。
