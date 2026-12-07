# agy-autocompact

English · [简体中文](README.zh-CN.md) · [Español](README.es.md)

## If you use Antigravity too, I’m guessing you’ve wanted this for a while. It’s here.

**See your context usage and set your own threshold** right in the conversation sidebar.

Paste this into Antigravity to install.

> Clone <https://github.com/NazukiMio/agy-autocompact>, run `./install.sh`, then open Autocompact from the conversation side panel’s `+` menu.

Requires Antigravity Desktop and Python 3.10 or later.

<details>
<summary>Install from a terminal</summary>

```bash
git clone https://github.com/NazukiMio/agy-autocompact.git
cd agy-autocompact
./install.sh
```

</details>

## Why use it?

Antigravity already compacts in the background as conversations near the model’s context limit. Desktop settings don’t expose the trigger threshold. This plugin adds a visible meter and lets you choose when Antigravity runs native `/compact`. [How Antigravity compacts context](https://antigravity.google/docs/commands/compact/)

## Set your threshold

1. Open a conversation and choose **+ → Autocompact** in the side pane. The panel follows the active conversation and shows the latest measured usage and the tokens remaining to your threshold.
2. Enter a threshold under **This conversation** and click **Save**.
3. Enable **Automatic native compaction** to run Compact once the threshold is reached and the conversation is idle. The plugin’s automatic trigger is off by default.

For future conversations, set **Default for new conversations**. Model thresholds override that default for conversations that inherit it. A conversation’s own threshold takes precedence. The panel supports English, Chinese and Spanish, with a language selector in the header.

Usage monitoring reads local data and makes no model requests. The [native Compact command](https://antigravity.google/docs/commands/compact/) creates the checkpoint. Automatic triggering was verified on Antigravity Desktop 2.38.0.

<details>
<summary>Implementation references and credits</summary>

- Structured `/compact` submission was informed by [AntiGem](https://github.com/antigem/antigem/releases/tag/v2.0.6). Local language-server RPC integration drew on the [Antigravity Mobile protocol notes](https://github.com/GHSaiMo/antigravity-mobile/blob/main/docs/ls_rpc_integration_notes.md).
- [Context Lens](https://github.com/danilofaugusto/context-lens) helped identify usage data in local transcripts. [Obsidian Prism](https://github.com/RMvdesi/obsidian-prism) inspired the side-panel monitoring experience.
- Active-conversation tracking uses host metadata from MCP tool calls, verified on Antigravity Desktop 2.38.0.

</details>
