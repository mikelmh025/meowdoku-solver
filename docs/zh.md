# Meowdoku 求解器

[在线使用](https://mikelmh025.github.io/meowdoku-solver/) · [English](../README.md) · [下载项目](https://github.com/mikelmh025/meowdoku-solver/archive/refs/heads/main.zip)

解压后用浏览器打开 `index.html`，无需安装或联网。直接粘贴、拖入截图，或点击 **Solve screenshot** 选择图片。截图要包含完整棋盘和格子之间的白色间隙。求解器会从颜色还原空棋盘，忽略图中已有的标记。

![5×5 棋盘与解答](example.svg)

每行、每列、每个颜色区域各有一只猫，任意两只猫不能相邻，包括斜角。图中红色和黄色区域都只有一格。放好这两只猫后，第四行只剩中间一格可放。

- **Next hint** 解释下一步，**Apply hint** 执行这一步。
- **Solve board** 显示完整解答。拖动进度条查看每一步，**Back to my board** 返回自己的棋盘。
- **How to play** 用图例说明规则，也介绍了标记、撤销、检查和键盘快捷键。
- **Generate new level** 可以随机出题。选择 4 × 4 到 10 × 10 的尺寸后点 **Generate**。每道题的色块都连通，且只有一个解。点击棋盘上方的关卡名可以切回之前的题，刷新后随机题和操作记录会清空。
- **Settings → Board files** 里点 **Save board** 可以保存棋盘布局，点 **Open board** 可以重新打开并从空棋盘开始。文件不保存落子进度。点 **Play example** 可以直接试玩 [5 × 5 示例](../puzzles/generated-5.txt)。

练习题预放了三只猫，点 **Reset** 可以清空。Mac 上也可以双击 `Start-Meowdoku.command`，用 Python 3 在 `http://127.0.0.1:8794/index.html` 启动预览。保持终端窗口打开，按 Control+C 停止服务。

图片在本机处理。浏览器允许本地存储时会记住棋盘布局、颜色和文件名，不保存原图。

## 命令行

使用 Python 3.9 或更高版本，在项目目录运行以下命令。

```sh
python3 meowdoku.py solve puzzles/generated-5.txt
python3 meowdoku.py count puzzles/generated-5.txt
python3 meowdoku.py logic puzzles/generated-8.txt --trace
```

第一条命令返回 `[2, 4, 1, 3, 5]`，表示从上到下每行猫所在的列，最左列为 1。第二条检查是否有唯一解。第三条只使用推理规则，返回 `stuck` 时可以继续用 `solve` 搜索完整答案。

## 保存并回放推理过程

```sh
python3 meowdoku.py logic puzzles/generated-8.txt --trace > proof.json
python3 meowdoku.py replay puzzles/generated-8.txt proof.json
```

回放可以直接读取 `logic --trace` 的完整输出，也能读取只含动作的 JSON 数组。程序会根据当前棋盘逐步验证推理，并核对文件里给出的 `status`、`cats` 和 `steps`。上面的示例需要九步。

完成求解时退出码为 0。推理有效但尚未完成时，回放返回 `partial`。如果某条已验证的推理排除了某行、列或区域的全部候选格，程序会以 `contradiction` 结束推理。这两种情况的退出码都是 1。交互式会话仍会拒绝导致候选格清空的操作。输入格式错误或某一步无法证明时，退出码为 2。`.jsonl` 文件专用于回放智能体会话记录。

本项目采用 [MIT 许可证](../LICENSE)。
