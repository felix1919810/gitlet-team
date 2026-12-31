# stats · 存储去重统计

在已初始化的 Gitlet 仓库运行 `python gitlet.py stats`，可以比较整个可达历史中每个文件项分别保存所需的字节数与相同内容只存一次所需的字节数。统计只涉及文件内容，不能据此推算包含提交、树和文件系统开销的磁盘占用。

## 演示与手算

在项目根目录用 macOS 或 Linux 终端运行以下命令。演示在临时目录中进行，`printf` 不追加换行。

```sh
script="$PWD/gitlet.py"
(
  cd "$(mktemp -d)" || exit 1
  python "$script" init
  printf abc > a
  python "$script" add a
  python "$script" commit first
  cp a b
  python "$script" add b
  python "$script" commit second
  python "$script" branch alias
  python "$script" stats
)
```

初始快照为空，第一次提交只有 a，第二次保留 a 并增加 b。三个快照共有 0 + 1 + 2 = 3 个文件项，每项均为 3 字节的 abc。别名分支指向已有提交，所以提交数仍为 3。手算与实测一致。

```text
commits=3
entries=3
blobs=1
logical_bytes=9
unique_bytes=3
```

## 算法与边界

1. 将所有分支头的 ID 去重后放入栈。每次弹出一个提交，遍历它的全部父节点，首次发现时就标记并入栈。这样共享祖先只统计一次，合并提交的第二条父边也不会漏掉。reset 后若没有任何分支能到达旧提交，它就不再计入。
2. 每个提交取一次完整快照。快照大小累加到 entries。按内容 ID 缓存字节长度，首次出现才调用 `repo.blob`。空文件的长度 0 也会缓存。每项都累加到 logical_bytes，最后将缓存中的长度求和得到 unique_bytes，缓存项数就是 blobs。
3. 不访问暂存内容或工作文件。多余参数触发 `Incorrect operands.`。所有对象读取成功后才打印五行，因此对象损坏时只报告原错误，命令不会尝试修复或写入仓库。

## 复杂度与验证

设 R 为分支数，V 为可达提交数，E 为父边数，F 为全部快照的文件项总数，U 为不同内容数，B 为去重后的总字节数。按元数据项大小有界、哈希表平均常数时间计算，耗时 O(R + V + E + F + U + B)，其中 B 包含读取和校验内容的成本。栈、访问集合和长度缓存占 O(V + U) 空间，另需容纳单个最大快照和单个最大文件的临时数据。

macOS，Python 3.11.16。原有 33 项测试通过。新增后 `python -m unittest tests.test_stats -v` 通过 10/10，`python -m unittest discover -v` 通过 43/43。专项测试通过真实 CLI 核对退出码、完整输出和标准错误，并在成功与失败前后比较所有文件路径及字节。

AI 协助实现、编写测试和说明并运行验证。提交前请本人复算示例、核对缓存逻辑并演示合并后删除侧分支的情况。

**答辩自测**　合并后删除侧分支，为什么仍要遍历第二父节点？如果只读合并后的快照，会漏掉哪些历史信息？
