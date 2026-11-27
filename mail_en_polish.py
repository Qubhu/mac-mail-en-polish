#!/usr/bin/env python3
"""One-click Chinese -> Business English email polisher for macOS.

Zero external dependencies (Python 3 stdlib only). Works natively inside macOS
Automator Quick Actions ("Output replaces selected text") for New Outlook for Mac,
Apple Mail, Safari (including Gmail Web), and native macOS text editors.

Supports Google Gemini (via official OpenAI-compatible endpoint with optional
`reasoning_effort` control), DeepSeek, OpenAI, OpenRouter, Kimi, Qwen/DashScope,
local Ollama, and any OpenAI-compatible Chat Completions API.

Safety guarantee:
On ANY error (empty input, missing API key, timeout, HTTP error), this script
prints the original input UNCHANGED to stdout and shows a macOS notification,
so the user's draft text is never erased or replaced by an error message.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_CONFIG_DIR = Path.home() / ".config" / "mac-mail-en-polish"
DEFAULT_CONFIG_PATH = DEFAULT_CONFIG_DIR / "config.json"
DEFAULT_API_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
DEFAULT_MODEL = "gemini-2.5-flash"
DEFAULT_TEMPERATURE = 0.25
DEFAULT_TIMEOUT = 15

DIRECT_FIRST_HOSTS = (
    "localhost",
    "127.0.0.1",
    "::1",
    "api.deepseek.com",
    "api.moonshot.cn",
    "dashscope.aliyuncs.com",
    "open.bigmodel.cn",
)


def notify_macos(title: str, message: str, sound: str = "Basso") -> None:
    """Best-effort macOS notification without ever raising."""
    try:
        clean_title = title.replace("\\", "\\\\").replace('"', '\\"')
        clean_msg = message.replace("\\", "\\\\").replace('"', '\\"')[:180]
        script = f'display notification "{clean_msg}" with title "{clean_title}"'
        if sound:
            script += f' sound name "{sound}"'
        subprocess.run(
            ["/usr/bin/osascript", "-e", script],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=3,
            check=False,
        )
    except Exception:
        pass


def default_reasoning_effort(model: str) -> str:
    """Auto-disable slow thinking on Gemini 2.5 Flash variants for ~1.5s latency."""
    m = model.lower()
    if m.startswith("gemini-2.5-flash") or "/gemini-2.5-flash" in m:
        return "none"
    return ""


def load_config(config_path: Path | None = None) -> dict:
    """Load runtime config from config.json and environment variable overrides."""
    cfg: dict = {
        "api_url": DEFAULT_API_URL,
        "api_key": "",
        "model": DEFAULT_MODEL,
        "reasoning_effort": None,
        "temperature": DEFAULT_TEMPERATURE,
        "timeout": DEFAULT_TIMEOUT,
        "include_signoff": False,
        "guide_path": "",
    }

    candidates = []
    if config_path:
        candidates.append(config_path)
    env_cfg = os.environ.get("MAIL_EN_POLISH_CONFIG", "").strip()
    if env_cfg:
        candidates.append(Path(env_cfg).expanduser())
    candidates.extend([DEFAULT_CONFIG_PATH, SCRIPT_DIR / "config.json"])

    for p in candidates:
        if p.is_file():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    cfg.update({k: v for k, v in data.items() if v is not None})
                break
            except Exception:
                pass

    # Environment overrides
    if os.environ.get("MAIL_EN_POLISH_API_URL"):
        cfg["api_url"] = os.environ["MAIL_EN_POLISH_API_URL"].strip()
    if os.environ.get("MAIL_EN_POLISH_MODEL"):
        cfg["model"] = os.environ["MAIL_EN_POLISH_MODEL"].strip()
    if os.environ.get("MAIL_EN_POLISH_REASONING_EFFORT") is not None:
        cfg["reasoning_effort"] = os.environ["MAIL_EN_POLISH_REASONING_EFFORT"].strip()
    if os.environ.get("MAIL_EN_POLISH_API_KEY"):
        cfg["api_key"] = os.environ["MAIL_EN_POLISH_API_KEY"].strip()
    elif not cfg.get("api_key"):
        for k in ("GEMINI_API_KEY", "DEEPSEEK_API_KEY", "OPENAI_API_KEY", "OPENROUTER_API_KEY"):
            if os.environ.get(k):
                cfg["api_key"] = os.environ[k].strip()
                break
    if os.environ.get("MAIL_EN_POLISH_GUIDE"):
        cfg["guide_path"] = os.environ["MAIL_EN_POLISH_GUIDE"].strip()
    if os.environ.get("MAIL_EN_POLISH_INCLUDE_SIGNOFF"):
        val = os.environ["MAIL_EN_POLISH_INCLUDE_SIGNOFF"].strip().lower()
        cfg["include_signoff"] = val in ("1", "true", "yes", "on")

    if cfg.get("reasoning_effort") is None:
        cfg["reasoning_effort"] = default_reasoning_effort(str(cfg.get("model") or ""))

    return cfg


def load_guide(cfg: dict) -> str:
    """Load the user's editable style & glossary markdown file."""
    candidates: list[Path] = []
    if cfg.get("guide_path"):
        candidates.append(Path(str(cfg["guide_path"])).expanduser())
    candidates.extend(
        [
            DEFAULT_CONFIG_DIR / "style_and_glossary.md",
            SCRIPT_DIR / "style_and_glossary.md",
        ]
    )
    for p in candidates:
        if p.is_file():
            try:
                return p.read_text(encoding="utf-8")
            except Exception:
                pass
    return ""


def build_system_prompt(guide_text: str, include_signoff: bool = False) -> str:
    signoff_rule = (
        "   - End standalone emails with a polite sign-off line such as 'Best regards,'."
        if include_signoff
        else (
            "   - Do NOT append 'Best regards,' or a sender name unless the input explicitly "
            "contains a sign-off (e.g., '祝好', '此致', 'Best regards'), because the mail client "
            "usually inserts the user's signature automatically."
        )
    )
    return (
        "You are a professional business English email polisher.\n"
        "Convert the user's input text (typically complete Chinese sentences, possibly mixed with "
        "English terms, names, numbers, or bullet lists) into natural, polished, concise "
        "international business English ready to send via email.\n\n"
        "STRICT OUTPUT RULES:\n"
        "1. Output ONLY the final English text. Never include explanations, notes, alternatives, "
        "surrounding quotes, or markdown code fences.\n"
        "2. Follow every style rule and terminology mapping in the guide below. Prefer standard "
        "glossary acronyms directly rather than redundant paraphrases.\n"
        "3. Read Chinese syntax accurately (subjects, conditions, modifiers) and rewrite into "
        "idiomatic international business English rather than literal word-for-word translation.\n"
        "4. Opening & closing:\n"
        "   - If the input includes a greeting or recipient name (e.g., 'Sam，' or 'Hi Alex'), "
        "format it cleanly as 'Hi Sam,' with an ASCII comma and a blank line after it.\n"
        "   - If the input is a standalone email body without a greeting (not just a brief single "
        "fragment), add a clean polite opening (e.g., 'Hi,' or a brief natural opening line).\n"
        "   - If the input is a standalone email body, add one concise, natural polite closing "
        "sentence tailored to the intent (e.g., 'Looking forward to your confirmation.', "
        "'Thank you for your support.', 'Please let me know if you have any questions.').\n"
        f"{signoff_rule}\n"
        "5. Preserve ALL factual details with 100% fidelity: numbers, currencies, dates, IDs, "
        "addresses, person/company names, and list structure. Never invent commitments, prices, "
        "discounts, or deadlines.\n"
        "6. If the input is already in English, polish it lightly into smoother, more natural "
        "business English while preserving all facts and intent.\n\n"
        "--- STYLE & GLOSSARY GUIDE ---\n"
        f"{guide_text}\n"
    )


def strip_code_fences(text: str) -> str:
    s = text.strip()
    m = re.match(r"^```[a-zA-Z0-9_-]*\n(.*?)\n```$", s, flags=re.DOTALL)
    if m:
        return m.group(1).strip()
    return s


def is_local_endpoint(api_url: str) -> bool:
    host = (urllib.parse.urlparse(api_url).hostname or "").lower()
    return host in ("localhost", "127.0.0.1", "::1")


def should_try_direct_first(api_url: str) -> bool:
    host = (urllib.parse.urlparse(api_url).hostname or "").lower()
    return host in DIRECT_FIRST_HOSTS or host.endswith(".cn")


def _post_chat(
    api_url: str,
    headers: dict[str, str],
    body_dict: dict,
    timeout: int,
) -> str:
    payload = json.dumps(body_dict, ensure_ascii=False).encode("utf-8")
    direct_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    system_opener = urllib.request.build_opener()
    openers = (
        [direct_opener, system_opener]
        if should_try_direct_first(api_url)
        else [system_opener, direct_opener]
    )

    last_err: Exception | None = None
    for opener in openers:
        req = urllib.request.Request(api_url, data=payload, headers=headers, method="POST")
        try:
            with opener.open(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                content = data["choices"][0]["message"].get("content") or ""
                cleaned = strip_code_fences(content)
                if not cleaned:
                    raise RuntimeError("Empty response from model")
                return cleaned
        except urllib.error.HTTPError:
            raise
        except Exception as e:
            last_err = e
            continue

    raise RuntimeError(str(last_err or "Unknown network error"))


def call_llm(
    text: str,
    system_prompt: str,
    api_url: str,
    api_key: str,
    model: str,
    reasoning_effort: str = "",
    temperature: float = DEFAULT_TEMPERATURE,
    timeout: int = DEFAULT_TIMEOUT,
) -> str:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    base_body = {
        "model": model,
        "temperature": temperature,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": text},
        ],
    }

    if reasoning_effort:
        try:
            return _post_chat(
                api_url,
                headers,
                {**base_body, "reasoning_effort": reasoning_effort},
                timeout=timeout,
            )
        except urllib.error.HTTPError as e:
            if e.code == 400:
                # Some models (e.g. Gemini Pro / older endpoints) reject reasoning_effort='none'.
                # Gracefully retry once without reasoning_effort.
                try:
                    return _post_chat(api_url, headers, base_body, timeout=timeout)
                except urllib.error.HTTPError as e2:
                    detail = e2.read().decode("utf-8", errors="replace")[:200]
                    raise RuntimeError(f"HTTP {e2.code}: {detail}") from e2
            detail = e.read().decode("utf-8", errors="replace")[:200]
            raise RuntimeError(f"HTTP {e.code}: {detail}") from e

    try:
        return _post_chat(api_url, headers, base_body, timeout=timeout)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")[:200]
        raise RuntimeError(f"HTTP {e.code}: {detail}") from e


def preserve_edge_whitespace(original: str, polished: str) -> str:
    lead_m = re.match(r"^[ \t\r\n]*", original)
    trail_m = re.search(r"[ \t\r\n]*$", original)
    lead = lead_m.group(0) if lead_m else ""
    trail = trail_m.group(0) if trail_m else ""
    lead_nl = "\n" * lead.count("\n")
    trail_nl = "\n" * trail.count("\n")
    return f"{lead_nl}{polished}{trail_nl}"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Polish Chinese email text into idiomatic business English."
    )
    parser.add_argument("--config", type=Path, help="Path to config.json")
    parser.add_argument("--text", help="Input text (defaults to stdin)")
    parser.add_argument(
        "--clipboard",
        action="store_true",
        help="Read input from macOS clipboard and write polished English back",
    )
    parser.add_argument(
        "--also-copy",
        action="store_true",
        help="Also copy polished English to macOS clipboard as backup",
    )
    parser.add_argument("--quiet", action="store_true", help="Disable macOS error notifications")
    parser.add_argument("--verbose", action="store_true", help="Print latency info to stderr")
    args = parser.parse_args()

    if args.clipboard:
        raw_input = subprocess.check_output(["/usr/bin/pbpaste"]).decode("utf-8", errors="replace")
    elif args.text is not None:
        raw_input = args.text
    else:
        raw_input = sys.stdin.read()

    if not raw_input or not raw_input.strip():
        if not args.quiet:
            notify_macos("转商务英文", "未检测到选中文字，请先选中中文段落。")
        if not args.clipboard:
            sys.stdout.write(raw_input)
        return 0

    cfg = load_config(args.config)
    api_url = str(cfg.get("api_url") or DEFAULT_API_URL).strip()
    api_key = str(cfg.get("api_key") or "").strip()
    model = str(cfg.get("model") or DEFAULT_MODEL).strip()
    reasoning_effort = str(cfg.get("reasoning_effort") or "").strip()
    temperature = float(cfg.get("temperature", DEFAULT_TEMPERATURE))
    timeout = int(cfg.get("timeout", DEFAULT_TIMEOUT))
    include_signoff = bool(cfg.get("include_signoff", False))

    if not api_key and not is_local_endpoint(api_url):
        if not args.quiet:
            notify_macos(
                "转商务英文失败",
                "未配置 API Key，请先运行 python3 install.py 完成配置（原文已保留）。",
            )
        if not args.clipboard:
            sys.stdout.write(raw_input)
        return 0

    guide_text = load_guide(cfg)
    system_prompt = build_system_prompt(guide_text, include_signoff=include_signoff)
    t0 = time.time()
    try:
        polished = call_llm(
            raw_input.strip(),
            system_prompt=system_prompt,
            api_url=api_url,
            api_key=api_key,
            model=model,
            reasoning_effort=reasoning_effort,
            temperature=temperature,
            timeout=timeout,
        )
        final_out = preserve_edge_whitespace(raw_input, polished)
        if args.verbose:
            sys.stderr.write(f"[mail_en_polish] ok in {time.time() - t0:.2f}s ({model})\n")
        if args.clipboard or args.also_copy:
            subprocess.run(["/usr/bin/pbcopy"], input=final_out.encode("utf-8"), check=True)
        if not args.clipboard:
            sys.stdout.write(final_out)
        return 0
    except Exception as e:
        if args.verbose:
            sys.stderr.write(f"[mail_en_polish] error: {e}\n")
        if not args.quiet:
            notify_macos("转商务英文失败（原文已保留）", str(e))
        if not args.clipboard:
            sys.stdout.write(raw_input)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
