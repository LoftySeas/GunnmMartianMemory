# 实验模块

[English](../en/experiments.md)

实验模块刻意不进入 `gunnm-mm` 稳定命令空间。只有源码不含原作数据且局限已经明确
说明时，才可以公开其代码。

| 领域 | 当前证据 | 已知阻碍 | 转正条件 |
|---|---|---|---|
| 系统 UI 适配 | 私有静态与画面研究 | 来源分散在可执行文件和纹理 | 为每类存储提供虚构 fixture，并完成最终镜像回读 |
| 协作平台同步 | 私有服务集成 | 网络状态、权限和冲突语义 | 不含凭据的模拟回环及明确冲突测试 |
| DuckStation 验证 | 特定环境下的原型 | 输入焦点、演示播放、场景身份和暂停状态 | 不依赖画面猜测的内存门禁与确定性捕帧 |
| 场景跳转 | 私有逆向探针 | 场景状态依赖不止一个地图编号 | 合成状态模型及用户自有镜像上的可逆验证 |
| 连续证据渲染 | 私有原型 | 截图不能单独绑定活动字体数据 | 在同一记录绑定镜像、载荷、字体页和帧哈希 |

```mermaid
stateDiagram-v2
    [*] --> private_research
    private_research --> experimental: 源码已脱敏且限制明确
    experimental --> stable_candidate: 虚构端到端测试通过
    stable_candidate --> stable: 跨平台接口和文档完成
    experimental --> private_research: 发现隐藏依赖
    stable_candidate --> experimental: 验证失败
```

v0.1 wheel 不安装实验模块，默认静态流水线也不得调用它们。

