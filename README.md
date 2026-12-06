# Antigravity Autocompact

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
cd Antigravity-Autocompact
./install.sh

# 方式 2：从发布包安装 / From release archive / Desde el paquete
tar -xzf antigravity-autocompact.tar.gz
cd antigravity-autocompact
./install.sh
```

`install.sh` 会自动识别当前 Antigravity Profile 的插件目录（或回退到 `~/.gemini/config/plugins`）。  
开发联调可用 `./install.sh --symlink`，卸载运行 `./uninstall.sh`。  
安装后无需重启，直接在侧边栏 `+` 菜单或左侧栏打开 **Autocompact Settings**，即可按 **单对话 > 单模型 > 全局** 设置 Token 上限。

---

## 安全性与合规性报告 / Security & Compliance Report / Informe de seguridad y cumplimiento

- **零外部网络请求与零第三方依赖 / Offline & Zero External Deps**:
  - 钩子与 MCP 服务仅使用 Python 标准库；设置面板（`ui/settings.html`）为单文件离线 HTML，不加载任何外部 CDN、字体或遥测脚本。
- **数据完全本地化 / Local-Only Storage**:
  - 仅读取当前会话 `transcript.jsonl` 中的 Token 计数（`input_tokens`、`cache_read_tokens`、`output_tokens`）与模型名称；配置与状态通过原子写入保存在 Antigravity 分配的本地 `${PLUGIN_DATA}` 目录，不上传任何代码、对话或密钥。
- **最小权限与显式触发 / Least Privilege**:
  - 仅在达到 Token 阈值且处于 `auto_handoff` 模式时，才按技能指引调用本地 `ConversationService.CreateConversation`（`localhost` + CSRF Token）；自带冷却防抖（`cooldownMinutes`）防止无限循环。
- **实测安全与静态检查 / Verified Checks**:
  - `gitleaks dir`：无密钥或敏感凭证泄露。
  - `python3 -m unittest`（3/3）、`ruff check`、`mypy --strict`、`shellcheck`、`ui-check.py`：全部通过，零告警。
