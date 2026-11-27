#!/usr/bin/env python3
"""Interactive installer / shortcut manager / uninstaller for mac-mail-en-polish.

Zero third-party dependencies (macOS built-in Python 3 stdlib only).
Installs the macOS Automator Quick Action ("Output replaces selected text") into
~/Library/Services/ and registers a global Command-based keyboard shortcut that
works reliably in New Outlook for Mac, Apple Mail, browsers, and native editors.
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parent
CONFIG_DIR = Path.home() / ".config" / "mac-mail-en-polish"
CONFIG_PATH = CONFIG_DIR / "config.json"
INSTALLED_SCRIPT = CONFIG_DIR / "mail_en_polish.py"
INSTALLED_GUIDE = CONFIG_DIR / "style_and_glossary.md"
DEFAULT_SERVICE_NAME = "转商务英文"
DEFAULT_SHORTCUT = "^@x"  # Control + Command + X

PROVIDERS = [
    (
        "Google Gemini（推荐：商务英文地道自然，约 1.5 秒返回）",
        "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        "gemini-2.5-flash",
        "none",
        True,
    ),
    (
        "DeepSeek（国内/香港直连，约 1 秒返回，性价比高）",
        "https://api.deepseek.com/chat/completions",
        "deepseek-chat",
        "",
        True,
    ),
    ("OpenAI", "https://api.openai.com/v1/chat/completions", "gpt-4o-mini", "", True),
    ("OpenRouter（可用 Gemini/Claude/GPT）", "https://openrouter.ai/api/v1/chat/completions", "google/gemini-2.5-flash", "", True),
    ("Moonshot / Kimi", "https://api.moonshot.cn/v1/chat/completions", "moonshot-v1-8k", "", True),
    ("阿里云百炼 / 通义千问 (DashScope)", "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions", "qwen-plus", "", True),
    ("本地 Ollama（完全离线，无需 API Key）", "http://127.0.0.1:11434/v1/chat/completions", "qwen2.5:7b", "", False),
    ("自定义 OpenAI 兼容接口", "", "", "", True),
]

TARGET_MAC_APPS = [
    ("/Applications/Microsoft Outlook.app", "com.microsoft.Outlook"),
    ("/System/Applications/Mail.app", "com.apple.mail"),
    ("/Applications/Safari.app", "com.apple.Safari"),
    ("/Applications/Google Chrome.app", "com.google.Chrome"),
    ("/Applications/Microsoft Edge.app", "com.microsoft.edgemac"),
    ("/Applications/Arc.app", "company.thebrowser.Browser"),
    ("/Applications/Brave Browser.app", "com.brave.Browser"),
]


def format_shortcut_human(spec: str) -> str:
    symbols = {"^": "⌃", "~": "⌥", "$": "⇧", "@": "⌘"}
    mods = "".join(symbols[c] for c in spec[:-1] if c in symbols)
    key = spec[-1:].upper()
    return f"{mods}{key}"


def validate_shortcut(spec: str) -> tuple[bool, str]:
    s = spec.strip()
    if len(s) < 2:
        return False, "快捷键格式无效（示例：^@x 代表 Control+Command+X）。"
    mods, key = s[:-1], s[-1]
    if any(c not in "^~@$" for c in mods):
        return False, "修饰键只允许使用 ^ (Control)、~ (Option)、$ (Shift)、@ (Command)。"
    if not key.isascii() or not key.isalnum():
        return False, "按键字符应为单个英文字母或数字（如 x、e）。"
    if "@" not in mods:
        return (
            False,
            "强烈建议包含 Command (@)，否则在 Mac 新版 Outlook 网页编辑区容易被当成控制字符输入（显示 [?]）。",
        )
    if key.isupper() and "$" not in mods:
        return (
            False,
            f"字母 {key} 写成了大写，macOS 会隐式要求多按 Shift。若不需要 Shift，请写小写：{mods}{key.lower()}",
        )
    return True, ""


def workflow_dir(service_name: str) -> Path:
    return Path.home() / "Library" / "Services" / f"{service_name}.workflow"


def build_workflow(service_name: str, shortcut: str, script_path: Path, dry_run: bool = False) -> None:
    wf_contents = workflow_dir(service_name) / "Contents"
    info_plist = {
        "NSServices": [
            {
                "NSKeyEquivalent": {
                    "default": shortcut,
                    "zh_CN": shortcut,
                },
                "NSMenuItem": {
                    "default": service_name,
                    "zh_CN": service_name,
                },
                "NSMessage": "runWorkflowAsService",
                "NSSendTypes": ["NSStringPboardType"],
                "NSReturnTypes": ["NSStringPboardType"],
                "NSTimeout": "60000",
            }
        ]
    }

    action_uuid = str(uuid.uuid4()).upper()
    in_uuid = str(uuid.uuid4()).upper()
    out_uuid = str(uuid.uuid4()).upper()
    command_str = (
        "export LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8\n"
        f'/usr/bin/python3 "{script_path}" --also-copy\n'
    )

    wflow = {
        "AMApplicationBuild": "528",
        "AMApplicationVersion": "2.10",
        "AMDocumentVersion": "2",
        "actions": [
            {
                "action": {
                    "AMAccepts": {
                        "Container": "List",
                        "Optional": True,
                        "Types": ["com.apple.cocoa.string"],
                    },
                    "AMActionVersion": "2.0.3",
                    "AMApplication": ["Automator"],
                    "AMParameterProperties": {
                        "COMMAND_STRING": {},
                        "CheckedForUserDefaultShell": {},
                        "inputMethod": {},
                        "shell": {},
                        "source": {},
                    },
                    "AMProvides": {"Container": "List", "Types": ["com.apple.cocoa.string"]},
                    "ActionBundlePath": "/System/Library/Automator/Run Shell Script.action",
                    "ActionName": "Run Shell Script",
                    "ActionParameters": {
                        "COMMAND_STRING": command_str,
                        "CheckedForUserDefaultShell": True,
                        "inputMethod": 0,
                        "shell": "/bin/zsh",
                        "source": "",
                    },
                    "BundleIdentifier": "com.apple.RunShellScript",
                    "CFBundleVersion": "2.0.3",
                    "CanShowSelectedItemsWhenRun": False,
                    "CanShowWhenRun": True,
                    "Category": ["AMCategoryUtilities"],
                    "Class Name": "RunShellScriptAction",
                    "InputUUID": in_uuid,
                    "Keywords": ["Shell", "Script", "Command", "Run", "Unix"],
                    "OutputUUID": out_uuid,
                    "UUID": action_uuid,
                    "UnlocalizedApplications": ["Automator"],
                    "arguments": {
                        "0": {"default value": 0, "name": "inputMethod", "required": "0", "type": "0", "uuid": "0"},
                        "1": {"default value": False, "name": "CheckedForUserDefaultShell", "required": "0", "type": "0", "uuid": "1"},
                        "2": {"default value": "", "name": "source", "required": "0", "type": "0", "uuid": "2"},
                        "3": {"default value": "", "name": "COMMAND_STRING", "required": "0", "type": "0", "uuid": "3"},
                        "4": {"default value": "/bin/sh", "name": "shell", "required": "0", "type": "0", "uuid": "4"},
                    },
                    "isViewVisible": 1,
                    "location": "309.000000:305.000000",
                    "nibPath": "/System/Library/Automator/Run Shell Script.action/Contents/Resources/Base.lproj/main.nib",
                },
                "isViewVisible": 1,
            }
        ],
        "connectors": {},
        "workflowMetaData": {
            "applicationBundleIDsByPath": {},
            "applicationPaths": [],
            "inputTypeIdentifier": "com.apple.Automator.text",
            "outputTypeIdentifier": "com.apple.Automator.text",
            "presentationMode": 11,
            "processesInput": False,
            "serviceInputTypeIdentifier": "com.apple.Automator.text",
            "serviceOutputTypeIdentifier": "com.apple.Automator.text",
            "serviceProcessesInput": False,
            "systemImageName": "NSActionTemplate",
            "useAutomaticInputType": False,
            "workflowTypeIdentifier": "com.apple.Automator.servicesMenu",
        },
    }

    if dry_run:
        print(f"[dry-run] 将创建服务包：{workflow_dir(service_name)}")
        print(f"[dry-run] 快捷键：{shortcut} ({format_shortcut_human(shortcut)})，调用脚本：{script_path}")
        return

    wf_contents.mkdir(parents=True, exist_ok=True)
    with open(wf_contents / "Info.plist", "wb") as f:
        plistlib.dump(info_plist, f, fmt=plistlib.FMT_XML)
    with open(wf_contents / "document.wflow", "wb") as f:
        plistlib.dump(wflow, f, fmt=plistlib.FMT_XML)


def register_shortcut_in_macos(service_name: str, shortcut: str, dry_run: bool = False) -> None:
    if dry_run:
        print(f"[dry-run] 将注册系统快捷键：{service_name} -> {shortcut} ({format_shortcut_human(shortcut)})")
        return

    # 1. pbs.plist via defaults import (goes cleanly through cfprefsd)
    pbs_path = Path.home() / "Library" / "Preferences" / "pbs.plist"
    pbs_data = plistlib.loads(pbs_path.read_bytes()) if pbs_path.exists() else {}
    status = pbs_data.setdefault("NSServicesStatus", {})
    status[f"(null) - {service_name} - runWorkflowAsService"] = {
        "enabled_context_menu": True,
        "enabled_services_menu": True,
        "key_equivalent": shortcut,
        "presentation_modes": {
            "ContextMenu": True,
            "ServicesMenu": True,
        },
    }
    pbs_data["ServicesShortcutsPresent"] = True

    with tempfile.NamedTemporaryFile(suffix=".plist", delete=False) as tf:
        plistlib.dump(pbs_data, tf, fmt=plistlib.FMT_XML)
        tmp_plist = tf.name
    try:
        subprocess.run(["defaults", "import", "pbs", tmp_plist], check=True)
    finally:
        Path(tmp_plist).unlink(missing_ok=True)

    # 2. Global and installed Mail/Browser menu shortcuts (Outlook, Apple Mail, Safari Gmail, Chrome, etc.)
    subprocess.run(
        ["defaults", "write", "-g", "NSUserKeyEquivalents", "-dict-add", service_name, shortcut],
        check=False,
    )
    for app_path, bundle_id in TARGET_MAC_APPS:
        if Path(app_path).exists():
            # Apple-signed sandboxed containers (Safari, Mail) are TCC-protected from Terminal
            # and natively inherit `-g` + `pbs` shortcuts; ignore harmless stderr quietly.
            subprocess.run(
                ["defaults", "write", bundle_id, "NSUserKeyEquivalents", "-dict-add", service_name, shortcut],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )

    # 3. Flush & update pbs
    subprocess.run(["/System/Library/CoreServices/pbs", "-flush"], check=False)
    subprocess.run(["/System/Library/CoreServices/pbs", "-update"], check=False)


def uninstall(service_name: str, dry_run: bool = False) -> None:
    wf = workflow_dir(service_name)
    if dry_run:
        print(f"[dry-run] 将删除服务包：{wf}")
        print(f"[dry-run] 将清理 pbs 及 NSUserKeyEquivalents 中的 {service_name}")
        return

    if wf.exists():
        shutil.rmtree(wf)
        print(f"已删除服务包：{wf}")

    pbs_path = Path.home() / "Library" / "Preferences" / "pbs.plist"
    if pbs_path.exists():
        pbs_data = plistlib.loads(pbs_path.read_bytes())
        status = pbs_data.get("NSServicesStatus") or {}
        key = f"(null) - {service_name} - runWorkflowAsService"
        if key in status:
            del status[key]
            with tempfile.NamedTemporaryFile(suffix=".plist", delete=False) as tf:
                plistlib.dump(pbs_data, tf, fmt=plistlib.FMT_XML)
                tmp_plist = tf.name
            try:
                subprocess.run(["defaults", "import", "pbs", tmp_plist], check=True)
            finally:
                Path(tmp_plist).unlink(missing_ok=True)

    for domain in ["-g"] + [bid for _, bid in TARGET_MAC_APPS]:
        try:
            out = subprocess.run(
                ["defaults", "export", domain, "-"], capture_output=True, check=False
            ).stdout
            if out:
                d = plistlib.loads(out)
                uke = d.get("NSUserKeyEquivalents")
                if isinstance(uke, dict) and service_name in uke:
                    del uke[service_name]
                    with tempfile.NamedTemporaryFile(suffix=".plist", delete=False) as tf:
                        plistlib.dump(d, tf, fmt=plistlib.FMT_XML)
                        tmp_plist = tf.name
                    try:
                        subprocess.run(["defaults", "import", domain, tmp_plist], check=True)
                    finally:
                        Path(tmp_plist).unlink(missing_ok=True)
        except Exception:
            pass

    subprocess.run(["/System/Library/CoreServices/pbs", "-flush"], check=False)
    subprocess.run(["/System/Library/CoreServices/pbs", "-update"], check=False)
    print("卸载完成（配置文件保留在 ~/.config/mac-mail-en-polish/，如需彻底删除可手动移除）。")


def run_self_test(script_path: Path, config_path: Path | None = None) -> int:
    sample = (
        "Sam，关于下季度的续约方案，经过我们内部讨论可以满足你们的目标价，"
        "但需要从 2027 年 1 月 1 日开始生效。请帮忙确认是否可以接受。"
    )
    cmd = ["/usr/bin/python3", str(script_path), "--verbose", "--quiet"]
    if config_path:
        cmd.extend(["--config", str(config_path)])
    print("\n正在运行连通性与润色测试...")
    r = subprocess.run(cmd, input=sample, text=True, capture_output=True, timeout=25)
    if r.stderr.strip():
        print(r.stderr.strip())
    print("\n--- 测试结果 ---")
    print(r.stdout.strip())
    print("----------------")
    if r.stdout.strip() == sample.strip():
        print("⚠️ 未完成翻译（原文已安全保留），请检查 API Key、模型名或网络连接。")
        return 1
    print("✅ 测试通过！")
    return 0


def interactive_install(service_name: str, dry_run: bool = False) -> int:
    print("==============================================")
    print("  mac-mail-en-polish 安装向导（macOS 快捷服务）")
    print("==============================================\n")

    print("1. 请选择大模型 API 渠道：")
    for idx, (label, _, model, _, _) in enumerate(PROVIDERS, start=1):
        suffix = f" [{model}]" if model else ""
        print(f"   {idx}. {label}{suffix}")

    choice = input("\n输入序号（默认 1）：").strip() or "1"
    try:
        idx = int(choice) - 1
        assert 0 <= idx < len(PROVIDERS)
    except Exception:
        print("无效序号，退出。")
        return 1

    _, api_url, model, reasoning_effort, needs_key = PROVIDERS[idx]
    if not api_url:
        api_url = input("请输入 OpenAI 兼容 Chat Completions URL：").strip()
        model = input("请输入模型名称：").strip()
    else:
        custom_model = input(f"模型名称（回车使用默认 {model}）：").strip()
        if custom_model:
            model = custom_model
            if not model.lower().startswith("gemini-2.5-flash"):
                reasoning_effort = ""

    existing_key = ""
    if CONFIG_PATH.is_file():
        try:
            existing_key = json.loads(CONFIG_PATH.read_text(encoding="utf-8")).get("api_key", "")
        except Exception:
            pass

    api_key = ""
    if needs_key:
        hint = "（直接回车沿用已有 Key）" if existing_key else ""
        api_key = getpass.getpass(f"请输入 API Key{hint}：").strip() or existing_key
        if not api_key:
            print("未输入 API Key，请准备好 API Key 后重新运行。")
            return 1

    signoff_ans = input(
        "\n2. 你的 Outlook / 邮箱是否已开启默认签名（如 Best regards, 你的名字）？[Y/n]（默认 Y，不重复加落款）："
    ).strip().lower()
    include_signoff = signoff_ans in ("n", "no")

    while True:
        shortcut = (
            input(
                f"\n3. 快捷键设置（回车使用默认 {DEFAULT_SHORTCUT} = {format_shortcut_human(DEFAULT_SHORTCUT)}，\n"
                "   修饰键说明：^ Control，~ Option，$ Shift，@ Command，如 ^@e 表示 ⌃⌘E）："
            ).strip()
            or DEFAULT_SHORTCUT
        )
        ok, err = validate_shortcut(shortcut)
        if ok:
            break
        print(f"⚠️ {err}")

    cfg = {
        "api_url": api_url,
        "api_key": api_key,
        "model": model,
        "reasoning_effort": reasoning_effort,
        "temperature": 0.25,
        "timeout": 15,
        "include_signoff": include_signoff,
        "guide_path": str(INSTALLED_GUIDE),
    }

    if dry_run:
        print(f"\n[dry-run] 将写入配置：{CONFIG_PATH}（api_key 已脱敏）")
        print(f"[dry-run] 将安装脚本：{INSTALLED_SCRIPT}")
        print(f"[dry-run] 将安装术语表（若不存在）：{INSTALLED_GUIDE}")
    else:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.chmod(CONFIG_PATH, 0o600)
        shutil.copy2(REPO_DIR / "mail_en_polish.py", INSTALLED_SCRIPT)
        os.chmod(INSTALLED_SCRIPT, 0o755)
        if not INSTALLED_GUIDE.exists():
            shutil.copy2(REPO_DIR / "style_and_glossary.md", INSTALLED_GUIDE)
            print(f"已创建可编辑术语表：{INSTALLED_GUIDE}")
        else:
            print(f"保留你已有的自定义术语表：{INSTALLED_GUIDE}")

    build_workflow(service_name, shortcut, INSTALLED_SCRIPT, dry_run=dry_run)
    register_shortcut_in_macos(service_name, shortcut, dry_run=dry_run)

    print("\n✅ 安装完成！")
    print(f"   • 服务名称：{service_name}")
    print(f"   • 快捷键：{format_shortcut_human(shortcut)} ({shortcut})")
    print(f"   • 术语与风格表：{INSTALLED_GUIDE}")
    print("\n👉 重要：请按 ⌘Q 完全退出并重新打开一次 Outlook / Apple Mail / Safari，让新快捷键生效。")
    print("👉 如使用 Chrome / Edge 网页版 Gmail，可加载仓库中的 chrome-extension/ 扩展实现 100% 原地替换。")

    if not dry_run:
        do_test = input("\n是否立即运行一次翻译测试？[Y/n]：").strip().lower()
        if do_test not in ("n", "no"):
            return run_self_test(INSTALLED_SCRIPT, CONFIG_PATH)
    return 0


def main() -> int:
    if sys.platform != "darwin":
        print("本工具仅支持 macOS。")
        return 1

    parser = argparse.ArgumentParser(description="Install or manage mac-mail-en-polish on macOS.")
    parser.add_argument("--service-name", default=DEFAULT_SERVICE_NAME, help="macOS Service menu name")
    parser.add_argument("--set-shortcut", metavar="SPEC", help="Update shortcut only (e.g. '^@x' or '^@e')")
    parser.add_argument("--test", action="store_true", help="Run a live polish test using installed config")
    parser.add_argument("--uninstall", action="store_true", help="Remove macOS Service and shortcut bindings")
    parser.add_argument("--dry-run", action="store_true", help="Show planned changes without modifying files")
    args = parser.parse_args()

    if args.uninstall:
        uninstall(args.service_name, dry_run=args.dry_run)
        return 0

    if args.test:
        script = INSTALLED_SCRIPT if INSTALLED_SCRIPT.exists() else (REPO_DIR / "mail_en_polish.py")
        return run_self_test(script, CONFIG_PATH if CONFIG_PATH.exists() else None)

    if args.set_shortcut:
        ok, err = validate_shortcut(args.set_shortcut)
        if not ok:
            print(f"❌ {err}")
            return 1
        script = INSTALLED_SCRIPT if INSTALLED_SCRIPT.exists() else (REPO_DIR / "mail_en_polish.py")
        build_workflow(args.service_name, args.set_shortcut, script, dry_run=args.dry_run)
        register_shortcut_in_macos(args.service_name, args.set_shortcut, dry_run=args.dry_run)
        print(
            f"✅ 快捷键已更新为 {format_shortcut_human(args.set_shortcut)} ({args.set_shortcut})，"
            "请重启 Outlook（⌘Q 后重开）生效。"
        )
        return 0

    return interactive_install(args.service_name, dry_run=args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
