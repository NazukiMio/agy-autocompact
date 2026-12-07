# agy-autocompact

> **中文**：如果你也用 Antigravity，我知道你想要这个功能很久了，现在它来了。  
> **English**: If you also use Antigravity, I know you've wanted this feature for a long time — now it's here.  
> **Español**: Si tú también usas Antigravity, sé que llevabas mucho tiempo queriendo esta función: por fin está aquí.

---

## 一句话让 Antigravity 自己装 / One-Sentence Install Prompt / Prompt en una frase

直接把下面这句话发给 Antigravity：

- **中文**：
  > 帮我把这个仓库下载并安装成 Antigravity 插件：克隆或下载当前项目后运行 `./install.sh`，然后帮我打开 Autocompact Settings 面板。
- **English**:
  > Clone this repository, run `./install.sh` to install it as an Antigravity plugin, and open the Autocompact Settings panel for me.
- **Español**:
  > Clona este repositorio, ejecuta `./install.sh` para instalarlo como plugin de Antigravity y ábreme el panel Autocompact Settings.

---

## 快速安装 / Quick Install / Instalación rápida

需要本地已安装 `python3`（纯标准库实现，无需额外依赖）。  
Requires `python3` (standard library only, zero external dependencies).  
Requiere `python3` (solo librería estándar, sin dependencias externas).

```bash
# 方式 1：从 git 仓库安装 / From git / Desde git
git clone <repo-url>
cd agy-autocompact
./install.sh

# 方式 2：从发布包安装 / From release archive / Desde el paquete
tar -xzf agy-autocompact.tar.gz
cd agy-autocompact
./install.sh
```

`install.sh` 会自动识别当前 Antigravity Profile 的插件目录（或回退到 `~/.gemini/config/plugins`）。  
开发联调可用 `./install.sh --symlink`，卸载运行 `./uninstall.sh`。  
在对话侧栏打开 **Autocompact Settings**，面板默认跟随当前活跃会话，并显示「Project · 会话名称」。界面支持中文 / English / Español（默认跟随宿主语言，也可在顶部切换）。下拉框可以改看其他会话，点击 **Follow active** 恢复跟随。面板显示最近一次模型请求的已用 token、插件阈值及距离。开启 **Automatic native compaction** 后，Antigravity 会启动插件的后台组件，在已启用阈值的对话达到上限且轮次结束时提交原生 **Compact**。开关默认关闭。手动压缩仍可从输入框的斜杠菜单选中 **Compact** 后提交。

检测器读取本地转录中的计数和 Checkpoint，普通轮次不注入消息、不额外调用模型。用 `/autocompact` 修改设置或查看状态时会收到一条简短的普通回复。直接在面板里修改设置不会发起模型轮次。

从旧版升级后，如果面板提示版本不匹配，在 **插件 → Autocompact → MCP** 的更多操作中重启服务，再打开面板。

- 当前对话可以在面板里设阈值，或输入 `/autocompact 200k`。`/autocompact status` 查看状态，`/autocompact reset` 清除当前对话的自定义值。
- 全局默认留空时，新对话只监测。设置全局默认后，之后新建的对话会继承，且可以为各模型设定不同的阈值。清除全局默认会停止全局接管，手动设置的对话继续生效。
- 优先级为 **当前对话 > 模型 > 全局**。模型值只对通过全局默认启用的会话生效。Antigravity 自带的自动压缩继续使用宿主的配置。

Open **Autocompact Settings** in the side pane to follow the active conversation. The selector shows the project and conversation names, and the panel adapts to English, 简体中文, or Español (following the host locale or the header selector). Choose another conversation to inspect it, or use **Follow active** to resume following. The panel shows input usage and the distance to your plugin threshold. Enable **Automatic native compaction** to submit native **Compact** when an enrolled conversation reaches its threshold and the turn ends. You can also select **Compact** from Antigravity’s composer slash menu. Set a default to enroll new conversations, or use `/autocompact 200k` to set a threshold for one conversation. Model overrides apply to globally enrolled conversations.

Abre **Autocompact Settings** en el panel lateral para seguir la conversación activa. El selector muestra los nombres del proyecto y de la conversación, y el panel está disponible en Español, English y 简体中文 (siguiendo el idioma del sistema o el selector superior). Puedes elegir otra conversación o volver a seguir la activa con **Follow active**. Activa **Automatic native compaction** para ejecutar **Compact** al final del turno si la conversación alcanza su umbral. También puedes usar **Compact** desde el menú de comandos de Antigravity. Configura un valor global para las conversaciones nuevas o usa `/autocompact 200k` para una sola conversación.

## 参考与致谢 / References and Credits / Referencias y agradecimientos

- 原生 `/compact` 的结构化斜杠命令提交方式参考了 AntiGem。<br>
  AntiGem informed how this plugin submits native `/compact` as a structured slash command.<br>
  AntiGem sirvió de referencia para enviar `/compact` como comando de barra estructurado. [AntiGem](https://github.com/antigem/antigem/releases/tag/v2.0.6)
- 本地语言服务的 RPC 调用参考了 Antigravity Mobile 的协议笔记。<br>
  Antigravity Mobile's protocol notes informed the local language server RPC integration.<br>
  Las notas de protocolo de Antigravity Mobile sirvieron de referencia para la integración RPC con el servidor de lenguaje local. [Antigravity Mobile](https://github.com/GHSaiMo/antigravity-mobile/blob/main/docs/ls_rpc_integration_notes.md)
- 调研本地转录能提供哪些用量数据时，参考了 Context Lens。<br>
  Context Lens served as a reference when evaluating the usage data available in local transcripts.<br>
  Context Lens sirvió de referencia al evaluar los datos de uso disponibles en las transcripciones locales. [Context Lens](https://github.com/danilofaugusto/context-lens)
- 在侧栏查看上下文用量、无需向模型发送消息的体验受 Obsidian Prism 启发。<br>
  Obsidian Prism inspired the experience of viewing context usage in the side pane without sending a model message.<br>
  Obsidian Prism inspiró la visualización del uso de contexto en el panel lateral sin enviar mensajes al modelo. [Obsidian Prism](https://github.com/RMvdesi/obsidian-prism)

当前会话跟随通过 Antigravity Desktop 2.38.0 实测得到的 MCP 请求元数据 `params._meta["antigravity.google/conversation_id"]` 实现。

Active-conversation tracking uses the host's MCP request metadata, verified on Antigravity Desktop 2.38.0.

El seguimiento de la conversación activa usa los metadatos de las solicitudes MCP del anfitrión, verificados en Antigravity Desktop 2.38.0.
