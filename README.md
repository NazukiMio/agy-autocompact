<h1 align="left">agy-autocompact</h1>

<p align="left">
  English · <a href="./README.zh-CN.md">简体中文</a> · <a href="./README.es.md">Español</a>
</p>

<h2 align="left">If you use Antigravity too, I’m guessing you’ve wanted this for a while. It’s here.</h2>

<p align="left"><strong>Now you can more easily see where your context goes and adjust your auto-compaction threshold</strong></p>

<p align="center">
  <a href="./assets/readme/context-panel-en.png">
    <img src="./assets/readme/context-panel-en.png" width="680" alt="Context overview and top three consumers on the left, expanded categories and per-tool usage on the right">
  </a>
  <br>
  <sub>Overview on the left, breakdown on the right. Example data—click the image to enlarge.</sub>
</p>

Set a threshold with `/autocompact` and turn on automatic compaction. Once usage hits the threshold, the plugin waits for the current turn to finish, then automatically runs `/compact`.

“No need to keep watching the token count. I’m not afraid of anything anymore.”

## Let Antigravity install it

Send it this:

> Please clone <https://github.com/NazukiMio/agy-autocompact> and run `./install.sh` (macOS / Linux) or `.\install.ps1` (Windows) to install it as a global plugin.

<sub>Requires Antigravity Desktop and Python 3.10 or later (macOS / Linux; experimental Windows support).</sub>

<details>
<summary>Install from a terminal or Release archive</summary>

Option 1: From source

```bash
git clone https://github.com/NazukiMio/agy-autocompact.git
cd agy-autocompact
./install.sh        # macOS / Linux
# .\install.ps1     # Windows PowerShell
```

Option 2: Download `agy-autocompact.tar.gz` (or `agy-autocompact.zip` on Windows) from [GitHub Releases](https://github.com/NazukiMio/agy-autocompact/releases), extract it, and run the installer inside the folder.

</details>

## What agy-autocompact does

Antigravity compacts conversations in the background when they approach the model’s context limit. However, the Desktop app doesn’t let you change that threshold, nor does it show a detailed context breakdown for the conversation. [Official compaction docs](https://antigravity.google/docs/commands/compact/)

agy-autocompact adds a Claude Code-style `/autocompact` command with a configurable compaction threshold, plus a panel where you can inspect detailed usage. You can also see how much context is left and how far you are from your automatic compaction threshold.

## How to use it

1. Click **+** (or **⋮**) **→ Autocompact** in the conversation side panel, and the panel automatically picks up the active conversation.
2. Enter and save a threshold under **This conversation**, or send `/autocompact [TOKENS]` directly in the chat.
3. Turn on **Automatic native compaction**, and agy-autocompact will start compaction automatically when the limit is reached. This toggle is off by default.

| Command | What happens |
| --- | --- |
| `/autocompact 200k` | Sets this conversation’s threshold to 200,000 tokens |
| `/autocompact status` | Shows the latest model input usage and current threshold |
| `/autocompact reset` | Clears this conversation’s custom threshold |

Set the global **Default for new conversations** to automatically apply the same threshold to future conversations. This won’t interfere with a conversation’s own custom threshold. Conversations that inherit the default can still be fine-tuned per model. A threshold set for an individual conversation overrides the global setting. You can switch the panel language at the top anytime (currently supports English, Chinese, and Spanish).

<details>
<summary>Implementation references and credits</summary>

- [AntiGem](https://github.com/antigem/antigem/releases/tag/v2.0.6) informed structured `/compact` submission. [Antigravity Mobile’s protocol notes](https://github.com/GHSaiMo/antigravity-mobile/blob/main/docs/ls_rpc_integration_notes.md) informed local RPC integration.
- [Context Lens](https://github.com/danilofaugusto/context-lens) helped identify usage data in local transcripts. [Obsidian Prism](https://github.com/RMvdesi/obsidian-prism) inspired sidebar monitoring.
- The native breakdown draws on [Magpie’s local storage investigation](https://github.com/yetone/magpie/issues/6022). Automatic compaction and active-conversation tracking were verified on Antigravity Desktop 2.38.0.

</details>
