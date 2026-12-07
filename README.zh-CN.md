# agy-autocompact

[English](README.md) · 简体中文 · [Español](README.es.md)

## 如果你也在用Antigravity，我猜你想要这个很久了，现在它来了

**在侧栏看用量、自己设阈值**，一眼知道离下次压缩还有多远。

把下面这句话发给 Antigravity 就能安装。

> 请克隆 <https://github.com/NazukiMio/agy-autocompact>，运行 `./install.sh`，然后从对话侧栏的 `+` 菜单打开 Autocompact。

需要 Antigravity 桌面版和 Python 3.10 或更新版本。

<details>
<summary>用终端安装</summary>

```bash
git clone https://github.com/NazukiMio/agy-autocompact.git
cd agy-autocompact
./install.sh
```

</details>

## 为什么用它？

Antigravity 本来就会在对话接近模型上下文上限时在后台自动压缩，桌面设置里没有可调的触发阈值。这个插件补上可见用量和可调阈值，到点调用原生 `/compact`。[官方压缩说明](https://antigravity.google/docs/commands/compact/)

## 设置阈值

1. 打开一条对话，从侧栏选择 **+ → Autocompact**。面板自动跟随当前对话，显示最近一次测得的用量和距离阈值还差多少 token。
2. 在 **当前对话** 中输入阈值并点击 **保存**。
3. 开启 **自动原生压缩**。用量达到阈值且对话空闲时，插件会触发原生 Compact。这个开关默认关闭。

想让之后新建的对话自动继承，设置 **新对话默认阈值**。模型专属阈值覆盖继承来的默认值。单独为对话设定的阈值优先。面板支持简体中文、英语和西班牙语，可从顶部切换。

监测只读取本地数据，不会额外调用模型。[原生 Compact](https://antigravity.google/docs/commands/compact/) 负责生成 Checkpoint。自动触发已在 Antigravity Desktop 2.38.0 上验证。

<details>
<summary>实现参考与致谢</summary>

- 原生 `/compact` 的结构化提交参考了 [AntiGem](https://github.com/antigem/antigem/releases/tag/v2.0.6)。本地语言服务的 RPC 接入参考了 [Antigravity Mobile 的协议笔记](https://github.com/GHSaiMo/antigravity-mobile/blob/main/docs/ls_rpc_integration_notes.md)。
- 本地转录用量的调研参考了 [Context Lens](https://github.com/danilofaugusto/context-lens)。侧栏用量监测体验受 [Obsidian Prism](https://github.com/RMvdesi/obsidian-prism) 启发。
- 当前对话跟随使用宿主附在 MCP 工具调用上的元数据，已在 Antigravity Desktop 2.38.0 上验证。

</details>
