# 《铳梦 火星的记忆》多语种翻译技术工具

[English](README.md)

本仓库提供一个可复现、无原作数据的 PlayStation 游戏翻译技术流水线，包括工具、
合成测试数据和技术教程。本仓库**不包含**游戏镜像、提取文件、完整剧情、完整译文、
BIOS、存档或模拟器程序。

> **成熟度：** v0.1 正式支持 Mode2/2352 镜像、对话容器和 TIM/KNJ 字体的静态
> 处理与验证。运行时自动化和协作平台适配仍属于实验功能。

[多语言入门](docs/zh-CN/multilingual.md) · 无需游戏镜像即可验证繁体中文和西班牙语字形，也可以从法语单字样例开始试用自己的字符。

[逐页复查截图与构建差分补丁](docs/zh-CN/recheck.md)

## 快速开始

```powershell
py -3 -m pip install .
py -3 -m gunnm_mm.synthetic .demo
gunnm-mm doctor --project .demo/gunnm-project.x-orbit.toml
gunnm-mm pipeline run --project .demo/gunnm-project.x-orbit.toml
gunnm-mm disc verify .demo/dist/synthetic-x-orbit.bin
```

生成的 `.demo` 项目完全由虚构内容组成。架构、格式和扩展方法参见
[简体中文文档](docs/zh-CN/README.md)。

## 公开内容边界

请自行准备合法取得的游戏镜像，并始终将它放在 Git 管理范围之外。本地配置、生成镜像、
提取文件及真实语言包默认被忽略。每次提交前运行：

```powershell
py -3 scripts/check_public_boundary.py
```

## 许可证

代码采用 MIT；原创文档和图表采用 CC BY 4.0。原作内容及商标不在本仓库授权范围内。

