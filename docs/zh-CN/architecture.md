# 架构与项目契约

[English](../en/architecture.md)

稳定核心刻意保持精简。它不会导入私有研究仓库中的模块，也不会自动搜索用户电脑上的
镜像。

```mermaid
sequenceDiagram
    participant User as 用户
    participant CLI as gunnm-mm
    participant Project as 项目 TOML
    participant Disc as Mode2 镜像
    participant Work as 本地工作目录
    User->>CLI: pipeline run --project ...
    CLI->>Project: 读取路径和预期 SHA-256
    CLI->>Disc: 校验格式与基准哈希
    CLI->>Work: 写入清单和提取记录
    CLI->>Work: 在临时文件中编译文本和字体
    CLI->>Disc: 创建独立的补丁输出镜像
    CLI->>Disc: 重新生成并校验 EDC/ECC
    CLI->>Work: 记录输出哈希并执行镜像回读
    CLI-->>User: 静态流水线完成
```

## 配置文件

实际使用的 `gunnm-project.toml` 只存在于本地，并被 Git 忽略。仓库中的
`gunnm-project.example.toml` 只有占位内容。项目会锁定：

- 技术 profile；
- 输入镜像路径和 SHA-256；
- BCP 47 语言标记及语言文件；
- 对话、KNJ 和 TIM 的 ISO 路径；
- 工作目录和输出目录。

构建前运行 `gunnm-mm doctor`。基准哈希为空或不一致都会直接失败。

## 原子阶段

每个阶段都把哈希记录写入 `.gunnm-work*/pipeline-state.json`。输出先写入临时文件，
通过验证后才替换正式目标。中断会保留 `pipeline.lock.json`；只有配置哈希未变化时，
`pipeline resume` 才会复用哈希仍然一致的已完成阶段。

