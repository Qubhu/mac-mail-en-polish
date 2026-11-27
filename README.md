# mac-mail-en-polish

在 **Outlook**、**Gmail（Chrome / Edge / Safari / Apple Mail）** 以及 macOS 任意输入框中，写好中文后按 **`⌃⌘X`**（或在 Gmail 工具栏点击「转商务英文」），**1–2 秒内直接原地替换为地道、礼貌的商务英文**。

- **双端完整适配**：
  - **macOS 系统级服务**（零依赖 Automator + 系统自带 Python 3）：适配 **Mac 新版 Outlook**、**Apple Mail（支持 Gmail 账号）**、**Safari（含网页版 Gmail）**、飞书、备忘录等任意原生应用。
  - **Chrome / Edge 浏览器扩展（`chrome-extension/`）**：专为 **网页版 Gmail（`mail.google.com`）** 深度适配（Mac & Windows 通用），解决 Chrome 中 macOS 服务回写 `contenteditable` 不稳定的问题，支持工具栏按钮 + `⌃⌘X`（Windows `Alt+Shift+E`）一键原地替换。
- **首选 Google Gemini，支持多模型切换**：默认推荐使用 **Google Gemini（`gemini-2.5-flash`）**，商务英文表达地道自然，关闭思考模式（`reasoning_effort: "none"`）约 1.5 秒返回；同时兼容 DeepSeek、OpenAI、OpenRouter、Kimi、通义千问（DashScope）、本地离线 Ollama 或任意 OpenAI 兼容接口。
- **不破坏邮件签名与历史引用**：只替换选中的中文段落（Gmail 扩展在未选中时也能自动识别并保护 `.gmail_signature` 签名与 `.gmail_quote` 历史引用），原生支持 `⌘Z` / `Ctrl+Z` 撤回。
- **可热编辑的写作风格与行业术语表**：一个 Markdown 文件维护个人语气偏好与行业词表，保存即生效（Gmail 扩展支持一键导入 `.md` 文件）。
- **防丢稿兜底**：断网或接口报错时原样保留中文原文并弹通知，绝不清空草稿。

---

## 效果示例

**在 Outlook 或 Gmail 回复框中输入中文并选中：**
> Sam，关于上海站点下季度的续约报价，经过我们内部多轮沟通，可以满足你们的目标价格，但新价格需要从 2027 年 1 月 1 日开始生效，而且免除一次性安装费。另外，如果客户需要调整交付地址，可能会产生额外现场费用，这个需要在正式下单后才能确认。请帮忙确认一下这个方案是否可以接受。

**按下 `⌃⌘X`（Google Gemini `gemini-2.5-flash`，约 1.5 秒原地替换）：**
```text
Hi Sam,

Regarding the renewal quotation for the Shanghai site next quarter, after multiple rounds of internal discussions, we can meet your target price. The renewal will take effect from January 1, 2027, with the one-time setup fee waived.

Additionally, should the customer require a change to the delivery address, any potential on-site charges will only be confirmed once the formal order is placed.

Could you please confirm if this arrangement is acceptable to you?
```

> 默认不额外拼接 `Best regards, [Your Name]`，避免与 Outlook / Gmail / Apple Mail 的自动签名重复（可在配置中一键开启）。

---

## 方式一：Outlook / Apple Mail / Safari（含 Safari 版 Gmail）安装

适合 Mac 桌面端全局使用（零第三方软件、无需 `pip install`、无需辅助功能权限）：

```bash
git clone https://github.com/Qubhu/mac-mail-en-polish.git
cd mac-mail-en-polish
python3 install.py
```

安装向导会引导你完成：
1. 选择大模型渠道（推荐 **1. Google Gemini `gemini-2.5-flash`**，英文最地道自然；国内直连也可选择 **2. DeepSeek `deepseek-chat`**）。
2. 输入你的 API Key（仅存于本机 `~/.config/mac-mail-en-polish/config.json`，权限 `600`）。
3. 设置快捷键（默认 **`⌃⌘X` = Control + Command + X**）。
4. 自动安装并注册 `~/Library/Services/转商务英文.workflow`，同步绑定到 Outlook、Apple Mail、Safari 等应用。

安装后，**按 `⌘Q` 完全退出并重新打开一次 Outlook / Apple Mail / Safari** 即可使用：
- 选中你写的中文段落 → 按 **`⌃⌘X`**（或右键 → **服务 → 转商务英文**）→ 原地替换为英文，`⌘Z` 随时撤回。

---

## 方式二：Chrome / Edge / Brave / Arc 网页版 Gmail 专属扩展（Mac & Windows 通用）

由于 Chromium 浏览器的 `contenteditable` 编辑框对 macOS 系统服务回写支持不稳定，仓库内置了免构建的 Manifest V3 扩展 `chrome-extension/`，专门为 **`mail.google.com`** 提供原生级体验：

### 10 秒加载步骤
1. 打开 Chrome（或 Edge / Brave / Arc），地址栏输入 `chrome://extensions`（Edge 为 `edge://extensions`）。
2. 打开右上角 **「开发者模式」**。
3. 点击 **「加载已解压的扩展程序」**，选择本仓库下的 **`chrome-extension`** 文件夹。
4. 点击浏览器工具栏的扩展图标打开设置页：
   - 渠道选 **Google Gemini**（或其他任意模型），填入 API Key；
   - 可点击 **「导入本机 .md 术语表」** 导入你的自定义术语文件；
   - 点击 **「测试连接与翻译效果」** 验证通过后保存。
5. 刷新已打开的 Gmail 页面即可使用！

### Gmail 中的两种用法
- **方式 A（精准替换）**：选中你要翻译的中文段落 → 按 **`⌃⌘X`**（Windows 为 **`Alt+Shift+E`**）或点击撰写工具栏里的 **「转商务英文」** 按钮。
- **方式 B（整段免选中）**：写完中文后直接点击工具栏的 **「转商务英文」** 按钮，扩展会自动识别并只替换 Gmail 签名和历史引用上方的新写正文，不碰签名和引用链。

---

## 模型对比与推荐

| 模型渠道 | 默认模型 | 典型耗时 | 特点与适用场景 |
|---|---|---|---|
| **Google Gemini**（推荐） | `gemini-2.5-flash`（`reasoning_effort="none"`） | ~1.5s | **商务英文最地道自然**，句式流畅、少中式直译；可通过 [Google AI Studio](https://aistudio.google.com/apikey) 获取 API Key |
| **DeepSeek** | `deepseek-chat` | ~0.8–1.1s | 国内/香港直连无需代理、极快、成本极低 |
| **OpenAI** | `gpt-4o-mini` | ~1.2–2.0s | 稳定均衡，英文自然 |
| **本地 Ollama** | `qwen2.5:7b` 等 | 视本机算力 | 100% 离线，数据不出本机，无需 API Key |

> **小提示**：`gemini-2.5-flash` 支持通过 `reasoning_effort: "none"` 关闭深度思考以获得 ~1.5 秒的极速响应；如果你改用 `gemini-2.5-pro` 或 `gemini-3.5-flash` 等始终开启思考的模型，本工具会自动兼容（无需手动排错）。

---

## 自定义写作风格与行业术语表

- **macOS 桌面服务**：直接编辑 `~/.config/mac-mail-en-polish/style_and_glossary.md`，保存即生效：
  ```bash
  open ~/.config/mac-mail-en-polish/style_and_glossary.md
  ```
- **Gmail 浏览器扩展**：在扩展设置页直接编辑，或点「导入本机 .md 术语表」同步同一份文件。
- 仓库 `examples/` 中附有行业词表示例（如 [examples/glossary-telecom.md](examples/glossary-telecom.md)）。

---

## 常用维护命令（macOS 服务）

```bash
# 修改快捷键（示例：改为 Control + Command + E，必须含 Command `@` 且字母小写）
python3 install.py --set-shortcut '^@e'

# 测试当前配置、网络连通性与润色效果
python3 install.py --test

# 仅预览安装操作，不修改系统文件
python3 install.py --dry-run

# 彻底卸载 macOS 系统服务与快捷键绑定
python3 install.py --uninstall
```

---

## 常见问题（FAQ）

### 1. 为什么 macOS 服务快捷键必须带 `⌘`（如 `⌃⌘X`）？
在 Mac 新版 Outlook 的 WebView 编辑区中，不带 `⌘`（Command）的组合键（如 `⌃⌥E`）会被编辑器或输入法当成普通控制字符输入（显示 `[?]`）。使用带 `⌘` 的组合键（如 `⌃⌘X`、`⌃⌘E`）才能稳定路由到系统服务。

### 2. 中文输入法或 Caps Lock（大写锁定）会影响 `⌃⌘X` 吗？
- **中文/英文输入法、Caps Lock**：均不影响，直接按 `Control + Command + X` 即可触发。
- **不要多按 `Shift`**：按住 `Shift`（`⌃⇧⌘X`）会被 macOS 识别为另一组快捷键。

### 3. 安装后快捷键没反应，但右键「服务 → 转商务英文」可用？
1. 按 `⌘Q` 完全退出并重新打开一次目标应用（Outlook / Apple Mail / Safari）。
2. 检查左上角菜单栏「应用名 → 服务」中，「转商务英文」右侧是否已显示 `⌃⌘X`。
3. 如使用 **Chrome 网页版 Gmail**，请直接安装本仓库的 `chrome-extension/` 扩展以获得 100% 稳定的原地替换体验。

### 4. 数据隐私说明
- 无论 macOS 服务还是 Gmail 扩展，每次都**只发送你选中的文本（或签名前新写正文）+ 本地术语表**，不读取邮箱附件、收发件人列表或历史引用邮件。
- 如需完全离线，可在设置中选择 **本地 Ollama**。

---

## English Overview

**mac-mail-en-polish** converts selected Chinese draft text into idiomatic, polite business English **in-place** across **New Outlook for Mac**, **Gmail Web (Chrome / Edge / Brave / Arc / Safari)**, **Apple Mail**, and any macOS editor via `⌃⌘X` (or `Alt+Shift+E` on Windows Gmail).

- **Google Gemini (`gemini-2.5-flash`)** first-class support (with `reasoning_effort="none"` for ~1.5s latency) plus DeepSeek, OpenAI, OpenRouter, Kimi, Qwen/DashScope, and offline Ollama.
- **macOS Quick Action** (`python3 install.py`): zero external dependencies, preserves signatures & quoted threads, supports `⌘Z` undo.
- **Gmail Browser Extension** (`chrome-extension/`): MV3 zero-build extension with a native toolbar button + `⌃⌘X` / `Alt+Shift+E` shortcut that safely preserves `.gmail_signature`, `.gmail_quote`, and native Undo.

---

## License

[MIT](LICENSE)
