# 故障排查

[English](../en/troubleshooting.md)

## `image size is not a multiple of 2352`

输入不是 Mode2/2352 原始轨道。请检查 CUE 和转换方式，不要手工补零。

## `PVD volume-space size does not match`

镜像可能包含多轨、额外文件头或损坏的 ISO 文件系统。请使用经过校验的单轨转储并
重新运行 `disc inspect`。

## `source hash mismatch`

语言记录来自其他基准，或来源容器已经变化。请重新导出，不要手工覆盖来源哈希。

## `control signature mismatch`

`-{...}-` 标签的顺序发生了变化。应明确审核布局或运行命令变更，再通过导出和导入
流程更新签名。

## `repacked dialogue exceeds its fixed extent`

精简译文、调整经过审核的控制布局，或采用另行证明的重定位设计。文本编译器不会自动
截断文本。

## `pipeline lock exists`

先查看 `pipeline status`。确认进程已经中断且配置未变化后，使用 `pipeline resume`。
不要通过删除锁文件来掩盖仍在运行的进程。

## 合法的原创图表仍被边界门禁拒绝

只有原创 PNG/SVG 才能登记到 `public-boundary.toml`，并填写精确 SHA-256、来源和
许可证。登记来源不能让游戏截图变成允许提交的内容。

