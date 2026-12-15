# 对照截图与制作差分补丁

[English](../en/recheck.md)

只想校核台词时，登录 [ParaTranz 中文校核项目](https://paratranz.cn/projects/20482)，打开词条，展开编辑区的「上下文」并向上滚动。图片从左到右、从上到下排列，点击可放大。用日文核对语义。截图记录的是拍摄时的版本。

## 单条复查（实验功能）

使用 Python 3.11 或更高版本，在仓库根目录运行 `python -m pip install .`。以下命令适用于 Windows、macOS 和 Linux。使用仓库之外的私有工作目录保存数据。将命令里的 123 换成词条「复制链接」里的数字 ID。

```sh
python -m gunnm_mm.recheck --project 20482 --id 123 --page 2 --output review.html
```

工具只请求这一个词条。请在终端的隐藏输入提示中填写自己的 Token，也可以使用 PARATRANZ_TOKEN 环境变量。打开 review.html 时，浏览器从 ParaTranz 加载图片。省略 --page 可以看全部已标页图片。选错页码会提示可用页。没有截图时仍可查看文字。

已有包含 key、original、translation 和 context 的 ParaTranz JSON 导出时，可在本地按键值选择一条。以下键值为虚构示例。把整条候选译文按 UTF-8 保存为 proposal.txt，保留所有控制符。用自己的模拟器在对应版本中走到相同场景、分支和页码，等待文字与箭头稳定后存为 PNG。

```sh
python -m gunnm_mm.recheck --export entries.json --key "demo|4" --page 2 --capture current.png --proposal proposal.txt --output compare.html
```

对照页会标明历史图和用户提供的本地图。核对前后句是否相接、框边是否遮字、箭头和选项是否错位。换页位置变化时逐页对照相邻文字，不能仅按页号判断。工具只比较整条控制符序列，不启动模拟器，不会把候选文字绘制进游戏，也不会上传本地图。生成的 HTML 含原文、译文和可选的本地图，请留在本机。反馈时在词条「注释」写明页码、游戏版本、现象及建议。

## 根据两份本地镜像创建补丁

使用已经构建并检查过的单轨 MODE2/2352 BIN。制作中文 R11 测试补丁时，起点是英文 v0.19，目标是维护者在私有构建环境中编译的中文候选。请从已有构建记录核对两个 SHA-256 后替换占位符。输出目录必须尚不存在。

```sh
python -m gunnm_mm.delta create base.bin translated.bin delivery --name translation --source-sha256 SOURCE_HASH --target-sha256 TARGET_HASH
```

程序生成线性 BPS，临时回打后逐字节摘要比对。成功后 delivery 中有补丁、单轨 CUE、manifest.json 和打包这三项的 ZIP。还原验证证明输出与指定目标相同，不验证译文质量或运行时显示。补丁可能包含改动过的游戏数据，请在本地保存并核实分发权限。公开仓库仅收录工具和合成测试。

## 应用本工具生成的补丁

核对可信来源的包摘要，把 ZIP 解压到新的 delivery 目录，保留原文件名。自行准备匹配的基线。请勿把原始日版、其他改版或整张镜像放进 Git。

```sh
python -m gunnm_mm.delta apply base.bin delivery/translation.bps
```

成功后用对应的 CUE 打开新 BIN。工具拒绝覆盖已有 BIN，校验基线、补丁和目标的 SHA-256 以及三个 BPS CRC。内置解码仅支持本工具输出的无元数据 SourceRead、TargetRead 子集，目标最大 1 GiB。格式参见 [BPS 规范](https://github.com/Sir-Walrus/Flips/blob/master/bps_spec.md)。
