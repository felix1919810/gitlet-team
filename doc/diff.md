# diff — 两次提交的文件差异（C）

只读扩展命令：比较两个提交快照的文件集合，报告新增（A）、修改（M）、删除（D）。
不读工作区、暂存区或任何 blob 内容，也不修改仓库状态。

## 用法与手算样例

```text
python gitlet.py diff OLD NEW      # 两个提交 ID 或唯一前缀
```

OLD 有 `a.txt=old`、`gone.txt=g`、`keep.txt=k`；NEW 有 `a.txt=new`、`b.txt=b`、`keep.txt=k`：

```text
M a.txt
A b.txt
D gone.txt
A=1 M=1 D=1
```

- 行按**文件名 Python 字符串升序**输出（`a.txt` < `b.txt` < `gone.txt`）。
- 两个快照都含且 blob ID 相同 → 忽略；都含但 ID 不同 → `M`；仅 NEW 含 → `A`；仅 OLD 含 → `D`。
- 重命名按一条 D 加一条 A 处理，不做相似度猜测。
- 最后一行固定 `A=新增数 M=修改数 D=删除数`；两个快照完全相同时只输出 `A=0 M=0 D=0`。
- 每行以单个空格分隔标签与文件名，文件名内部空格原样保留，无表头、无空行，末行带换行。

## 核心算法

```python
require(len(args) == 2, BAD)
old  = repo.resolve(args[0])          # 可能抛 Error，异常原样保留
new  = repo.resolve(args[1])
before, after = repo.snapshot(old), repo.snapshot(new)   # 文件名 -> blob ID
added = modified = deleted = 0
for name in sorted(before.keys() | after.keys()):
    ...                               # 仅 after: A；仅 before: D；ID 不同: M
print(f"A={added} M={modified} D={deleted}")
```

要点：

1. **先解析后输出**：两个 `resolve` 与两次 `snapshot` 全部成功后才开始打印。
   任一步抛 `Error` 时命令还没有输出任何 A/M/D 行，因此失败时不产生部分结果。
2. **只读**：仅调用 `resolve`（读 commits 目录）、`commit`/`snapshot`（读 commits
   与 trees 对象）。不读 blob、不碰 `.gitlet` 里的 `state.json`、不访问工作区文件。
3. 标签输出只依赖 blob **ID 比较**（字符串不等即 M），不比较内容。

## 复杂度

设 OLD/NEW 快照大小为 S₁、S₂，并集大小 U = |S₁ ∪ S₂|，仓库提交总数 C，ID 长度 L（40）。

| 阶段 | 成本 | 说明 |
| --- | --- | --- |
| 前缀解析 | O(C log C) 排序 + O(C·L) 匹配 | `repo.ids()` 每次重新枚举并排序 commits 目录；逐个做 `startswith` 前缀匹配。两次 `resolve` 即两倍 |
| 快照读取 | O(S₁ + S₂) 次对象读取 | 快照存为按文件名排序的平衡二叉搜索树，`snapshot` 用栈遍历全部 S 个节点，每个节点一次 JSON 解析 |
| 集合比较 | O(S₁ + S₂) 并集 + O(U log U) 排序 | `dict.keys()` 视图并集，然后一次排序 |
| 输出 | O(U log U)（字符串拼接计入行长） | 每行一次 `print` |

整体由 O(C·L)（解析）+ O(S₁+S₂)（快照）+ O(U log U)（排序）主导；与工作区文件数无关。

## 失败边界

| 输入 | 行为 |
| --- | --- |
| 参数数目不是 2 | `Incorrect operands.`（任务书统一文案），退出码 1 |
| 不存在的前缀 | `No commit with that id exists.`（`resolve` 原样抛出） |
| 歧义前缀 | `Ambiguous commit id.`（`resolve` 原样抛出） |
| 上述任一失败 | 退出码 1，stdout 无任何 A/M/D 行或计数行，stderr 为空，仓库与工作区不变 |
| 成功 | 退出码 0，前后工作区字节级不变（测试用 `self.image()` 断言） |

## 演示

```bash
python gitlet.py init
python gitlet.py add a.txt && python gitlet.py commit "a"
python gitlet.py add gone.txt && python gitlet.py commit "gone"
python gitlet.py add keep.txt && python gitlet.py commit "keep"   # 记下 HEAD 为 OLD
python gitlet.py rm gone.txt && python gitlet.py commit "rm"
python gitlet.py diff <OLD> <HEAD>          # D gone.txt / A=0 M=0 D=1
```

## 真实测试结果

`tests/test_diff.py` 继承 `tests.cli.CLI`，共 10 个测试方法，全部通过真实子进程 CLI 断言
stdout 全文、返回码与 `self.image()` 前后相等：

```text
python -m unittest tests.test_diff -v
Ran 10 tests in 35.849s
OK

python -m unittest discover
Ran 25 tests in 61.515s
OK        # 含已有 CLI/merge 回归，无破坏
```

覆盖情形：同一提交、空↔非空双向、增改删混合与文件名排序（任务书手算例逐字比对）、
二进制内容与带空格文件名、工作区/暂存区/未跟踪文件干扰、1/8/40 位唯一前缀、
歧义前缀、不存在前缀、参数数目错误、失败与成功两种只读断言。

## AI 帮助与本人核查内容

代码由 AI（对话助手）起草；本人逐行核查了：解析顺序（先两个 resolve 再两个
snapshot，保证失败无部分输出）、排序键（文件名字符串序而非 blob ID 序）、
计数行格式、以及未触碰 `core/`、入口与其他成员文件。测试与文档中的运行结果均为
本机真实执行输出。

## 答辩自测题

如果把循环写成 `for name in sorted(before.keys() ^ after.keys())`（对称差），
输出会有什么问题？——修改的文件同时出现在两个集合里，会被对称差整体丢弃，
`M` 行全部消失且计数失真；因此必须遍历**并集**并在循环内分三类判断。
