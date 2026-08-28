# 对话容器与语言包

[English](../en/text-language.md)

![对话块字节布局](../assets/ldp-layout.svg)

稳定解析器会定位扇区对齐的对话块，校验每个偏移和序列化长度，并要求间隙及尾部填充
全部为零。未作修改时，解析再序列化必须保持字节完全一致。

## 语言记录

每条 JSONL 记录包含稳定的 `容器|序号` key、来源载荷 SHA-256、目标文本、状态、
语言和控制结构签名。数据契约不要求英语或其他中间语言。

```json
{"key":"DIALOG.LDP|1","source_sha256":"0000000000000000000000000000000000000000000000000000000000000000","target":"ORBIT-{br}-READY","status":"draft","control_signature":"replace-after-edit","locale":"x-example"}
```

上面的哈希故意无效。请从自己的本地文件生成真实记录：

```powershell
gunnm-mm text export local/DIALOG.LDP local/dialogue.jsonl --locale x-example
gunnm-mm text sign local/dialogue.jsonl local/dialogue-signed.jsonl
gunnm-mm text validate local/DIALOG.LDP local/dialogue-signed.jsonl
```

## 便于阅读的控制结构

`-{...}-` 包装让审核者能看见运行时命令。编译时会去掉包装；`BL*` 布局注解通常
不写入载荷，只有 `BL1601` 作为字面运行命令保留。控制标签的顺序会参与哈希；如果
修改标签却没有更新并重新审核签名，验证会失败。

```mermaid
stateDiagram-v2
    [*] --> untranslated
    untranslated --> draft: 按合法来源翻译
    draft --> reviewed: 语言审核
    reviewed --> approved: 发布决定
    draft --> draft: 修改文本或布局
    reviewed --> draft: 来源或术语变化
    approved --> draft: 来源哈希变化
```

审核状态不代表文本一定能装入容器。来源哈希、控制结构、编码和容量仍是相互独立的
强制门禁。

## 多语言

每个语言目录拥有自己的 `manifest.json`、对话和系统 UI JSONL、术语库及可选字体
更新；技术 profile 可以复用。目录使用 BCP 47 标记，虚构测试语言使用 `x-*`。
