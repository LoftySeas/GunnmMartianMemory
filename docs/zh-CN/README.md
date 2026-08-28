# 技术指南

[English](../en/README.md)

本文档明确区分三种证据等级：

- **已验证：** 已经由合成镜像或字节级测试实际执行。
- **合理推断：** 有逆向分析证据，但尚未承诺为稳定接口。
- **实验功能：** 依赖本地游戏镜像、模拟器状态或特定系统环境。

```mermaid
flowchart LR
    A[用户合法取得的本地镜像] --> B[检查并锁定哈希]
    B --> C[提取指定文件]
    C --> D[校验语言包]
    D --> E[编译对话]
    C --> F[构建 TIM 与 KNJ 字体]
    E --> G[写入 Mode2 扇区]
    F --> G
    G --> H[EDC 与 ECC 校验]
    H --> I[从镜像回读载荷]
    I --> J[本地实机运行验证]
    J -. 实验性 .-> K[自动生成证据]
```

v0.1 的稳定流水线在镜像回读后结束。模拟器验证属于本地后续步骤，不决定静态构建
是否成功。

## 文档索引

1. [架构与项目契约](architecture.md)
2. [Mode2/2352 镜像与 ISO9660](disc.md)
3. [对话容器与语言包](text-language.md)
4. [TIM/KNJ 字体与系统 UI](font-ui.md)
5. [静态与运行时验证](verification.md)
6. [协作、新语言接入与版权边界](collaboration-legal.md)
7. [实验模块](experiments.md)
8. [故障排查](troubleshooting.md)
9. [旧工具盘点](tool-inventory.md)

建议先运行完全虚构的示例：

```powershell
py -3 -m pip install .
py -3 -m gunnm_mm.synthetic .demo
gunnm-mm pipeline run --project .demo/gunnm-project.x-orbit.toml
```
