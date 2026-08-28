# 静态与运行时验证

[English](../en/verification.md)

静态成功必须同时满足：

1. 输入哈希符合项目锁定值。
2. ISO 目录记录和 extent 内部一致。
3. 来源载荷哈希及控制结构顺序一致。
4. 编码后的记录可以装入容器。
5. KNJ/TIM 映射及容量门禁通过。
6. 所有修改扇区的 EDC/ECC 正确。
7. 从最终镜像回读的载荷与编译结果逐字节一致。

```mermaid
flowchart TD
    A[锁定的输入] --> B{镜像结构正确?}
    B -- 否 --> X[停止且不替换输出]
    B -- 是 --> C{文本和字体门禁通过?}
    C -- 否 --> X
    C -- 是 --> D[修补临时镜像]
    D --> E{全部 EDC 和 ECC 正确?}
    E -- 否 --> X
    E -- 是 --> F{最终载荷回读一致?}
    F -- 否 --> X
    F -- 是 --> G[原子替换输出]
```

可以显式制造一次中断来验证恢复：

```powershell
gunnm-mm pipeline run --project local/project.toml --stop-after compile-text
gunnm-mm pipeline status --project local/project.toml
gunnm-mm pipeline resume --project local/project.toml
```

## 运行证据

![抽象的运行时字体页加载](../assets/runtime-pages.svg)

**实验性：**单张截图不能证明场景身份、当前字体页或来源镜像哈希。可靠的运行记录
应绑定镜像 SHA-256、当前容器哈希、活动 KNJ/TIM 页哈希、文本 key、模拟器版本和
捕获帧。只看场景画面或演示动画外观永远不能作为充分门禁。

