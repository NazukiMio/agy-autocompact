<h1 align="left">agy-autocompact</h1>

<p align="left">
  <a href="./README.md">English</a> · 简体中文 · <a href="./README.es.md">Español</a>
</p>

<h2 align="left">如果你也在用Antigravity，我猜你想要这个很久了，现在它来了</h2>

<p align="left"><strong>你现在可以更方便地查看上下文用在哪里和调整自动压缩的阈值了</strong></p>

<p align="center">
  <a href="./assets/readme/context-panel-zh.png">
    <img src="./assets/readme/context-panel-zh.png" width="680" alt="左侧是上下文总览和占用最多的三项，右侧是展开后的分类和单个工具用量">
  </a>
  <br>
  <sub>左图为总览，右图为明细。示例数据，点击图片可放大查看。</sub>
</p>
用 `/autocompact` 设好阈值，再打开自动压缩。用量到阈值后，插件会等这轮结束，再自动运行 `/compact`。

「不用一直盯着 token 数了，已经没什么好怕的了」

## 让 Antigravity 自己装

发给它：

> 请克隆 <https://github.com/NazukiMio/agy-autocompact>，按当前系统运行 `./install.sh`（macOS / Linux）或 `.\install.ps1`（Windows）安装为全局插件。

<sub>需要 Antigravity 桌面版和 Python 3.10 或更新版本（支持 macOS / Linux，Windows 为实验性支持）。</sub>

<details>
<summary>用终端或 Release 包安装</summary>

方式一：从源码安装

```bash
git clone https://github.com/NazukiMio/agy-autocompact.git
cd agy-autocompact
./install.sh        # macOS / Linux
# .\install.ps1     # Windows PowerShell
```

方式二：从 [GitHub Releases](https://github.com/NazukiMio/agy-autocompact/releases) 下载 `agy-autocompact.tar.gz`（或 Windows 下的 `agy-autocompact.zip`），解压后在目录内运行对应的安装脚本。

</details>

## agy-autocompact 做了什么

Antigravity 会在对话快到模型上下文上限时后台压缩。但是桌面版不提供修改阈值的功能，也不提供对话的上下文明细。 [官方压缩说明](https://antigravity.google/docs/commands/compact/)

agy-autocompact 提供了一个类似Claude Code的可以自定义压缩阈值的指令`/autocompact`，同时还提供了一个面板，供你查看用量的详细信息。同时你还可以查看上下文剩余多少、离你设的自动压缩阈值还有多远。

## 怎么用

1. 在对话侧栏点 **+**（或 **⋮**）**→ Autocompact**，面板会自动拾取当前对话。
2. 在 **当前对话** 填好阈值并保存，或直接在聊天框里发 `/autocompact [TOKENS]`。
3. 开启 **自动原生压缩**，agy-autocompact 就会在触及限制时自动启动压缩。这个开关默认关闭。

| 命令 | 会发生什么 |
| --- | --- |
| `/autocompact 200k` | 把当前对话的阈值设为 200,000 tokens |
| `/autocompact status` | 看最近一次模型输入用量和当前阈值 |
| `/autocompact reset` | 清除当前对话单独设定的阈值 |

设置全局的 **新对话默认阈值**，可以给之后的新对话自动应用同一个阈值。这不会干扰对话本身的自定义阈值。继承默认值的对话依然可以按模型微调。单独为对话设定的值会覆盖全局设置。面板语言随时可以在顶部切换（目前已支持英文、中文和西班牙语）。

<details>
<summary>实现参考与致谢</summary>

- 原生 `/compact` 的结构化提交参考了 [AntiGem](https://github.com/antigem/antigem/releases/tag/v2.0.6)，本地 RPC 接入参考了 [Antigravity Mobile 的协议笔记](https://github.com/GHSaiMo/antigravity-mobile/blob/main/docs/ls_rpc_integration_notes.md)。
- 读取本地转录用量参考了 [Context Lens](https://github.com/danilofaugusto/context-lens)，侧栏监测体验受 [Obsidian Prism](https://github.com/RMvdesi/obsidian-prism) 启发。
- 原生 token 分类读取参考了 [Magpie 的本地存储格式调查](https://github.com/yetone/magpie/issues/6022)。自动压缩和当前对话跟随已在 Antigravity Desktop 2.38.0 上验证。

</details>
