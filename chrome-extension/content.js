/* Content script for Gmail Web (https://mail.google.com/*).
 *
 * Features:
 * 1. Global hotkey inside any Gmail compose/reply box:
 *    - macOS: Control + Command + X (⌃⌘X)
 *    - Windows/Linux: Alt + Shift + E
 * 2. Native-styled "转商务英文" button injected into Gmail's compose toolbar.
 * 3. Safe in-place replacement via document.execCommand('insertText') so Gmail's
 *    native ⌘Z / Ctrl+Z undo, formatting, signature (.gmail_signature), and quoted
 *    email threads (.gmail_quote / .gmail_extra) remain 100% intact.
 */

(() => {
  const BTN_CLASS = "mep-gmail-btn";
  const TOAST_ID = "mep-gmail-toast";
  let toastTimer = null;

  function showToast(message, isError = false) {
    let el = document.getElementById(TOAST_ID);
    if (!el) {
      el = document.createElement("div");
      el.id = TOAST_ID;
      document.body.appendChild(el);
    }
    el.textContent = message;
    el.className = isError ? "mep-toast mep-toast-err mep-show" : "mep-toast mep-show";
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      el.classList.remove("mep-show");
    }, isError ? 4200 : 2200);
  }

  function findActiveComposeBox() {
    const active = document.activeElement;
    if (active && active.matches?.('div[role="textbox"][contenteditable="true"]')) {
      return active;
    }
    const sel = window.getSelection();
    if (sel && sel.rangeCount > 0) {
      let node = sel.anchorNode;
      while (node && node !== document.body) {
        if (
          node.nodeType === Node.ELEMENT_NODE &&
          node.matches?.('div[role="textbox"][contenteditable="true"]')
        ) {
          return node;
        }
        node = node.parentNode;
      }
    }
    return null;
  }

  function isProtectedGmailNode(node) {
    if (!node || node.nodeType !== Node.ELEMENT_NODE) return false;
    return Boolean(
      node.matches?.(
        ".gmail_signature, .gmail_quote, .gmail_extra, .gmail_attr, [data-smartmail='gmail_signature'], div[data-smartmail='gmail_signature']"
      ) ||
        node.querySelector?.(".gmail_signature, .gmail_quote, .gmail_extra")
    );
  }

  /**
   * Build a Range covering either:
   *  (a) the user's current non-empty selection inside composeBox, OR
   *  (b) if nothing is selected, only the newly typed nodes ABOVE Gmail's
   *      signature / quoted thread blocks (so signature & thread are never touched).
   */
  function getTargetRange(composeBox) {
    const sel = window.getSelection();
    if (sel && sel.rangeCount > 0 && !sel.isCollapsed) {
      const r = sel.getRangeAt(0);
      if (composeBox.contains(r.commonAncestorContainer)) {
        return { range: r.cloneRange(), text: sel.toString(), isSelection: true };
      }
    }

    // No explicit selection: select from start of composeBox up to the first
    // signature / quoted-thread boundary node.
    const range = document.createRange();
    const children = Array.from(composeBox.childNodes);
    let stopNode = null;
    for (const child of children) {
      if (isProtectedGmailNode(child)) {
        stopNode = child;
        break;
      }
    }

    if (stopNode) {
      range.setStart(composeBox, 0);
      range.setEndBefore(stopNode);
    } else {
      range.selectNodeContents(composeBox);
    }

    // Extract text preserving newlines
    const frag = range.cloneContents();
    const temp = document.createElement("div");
    temp.style.position = "fixed";
    temp.style.left = "-99999px";
    temp.style.whiteSpace = "pre-wrap";
    temp.appendChild(frag);
    document.body.appendChild(temp);
    const text = (temp.innerText || temp.textContent || "").trim();
    temp.remove();

    return { range, text, isSelection: false };
  }

  function replaceRangeWithPlainText(composeBox, range, newText, wasFullBodyAboveSig) {
    composeBox.focus();
    const sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);

    // Keep clean breathing room before signature when replacing whole body above signature
    const finalText = wasFullBodyAboveSig ? `${newText}\n\n` : newText;

    // execCommand('insertText') integrates natively with Gmail's Undo (⌘Z / Ctrl+Z)
    const ok = document.execCommand("insertText", false, finalText);
    if (!ok) {
      // Fallback DOM replacement if execCommand is unavailable
      range.deleteContents();
      const frag = document.createDocumentFragment();
      const lines = finalText.split("\n");
      lines.forEach((line, i) => {
        if (i > 0) frag.appendChild(document.createElement("br"));
        if (line) frag.appendChild(document.createTextNode(line));
      });
      range.insertNode(frag);
      composeBox.dispatchEvent(new InputEvent("input", { bubbles: true }));
    }
  }

  async function polishComposeBox(composeBox, triggerBtn = null) {
    if (!composeBox || composeBox.dataset.mepBusy === "1") return;

    const target = getTargetRange(composeBox);
    if (!target.text || !target.text.trim()) {
      showToast("请先输入或选中需要转换的中文段落。", true);
      return;
    }

    composeBox.dataset.mepBusy = "1";
    const origBtnText = triggerBtn ? triggerBtn.textContent : "";
    if (triggerBtn) {
      triggerBtn.disabled = true;
      triggerBtn.classList.add("mep-busy");
      triggerBtn.textContent = "润色中…";
    } else {
      showToast("正在润色为商务英文…");
    }

    try {
      const resp = await chrome.runtime.sendMessage({
        type: "POLISH_EMAIL",
        text: target.text
      });

      if (!resp || !resp.ok) {
        showToast(`转换失败（原文已保留）：${resp?.error || "未知错误"}`, true);
        return;
      }

      const hasProtectedAfter = Array.from(composeBox.childNodes).some(isProtectedGmailNode);
      replaceRangeWithPlainText(
        composeBox,
        target.range,
        resp.result,
        !target.isSelection && hasProtectedAfter
      );

      // Backup to clipboard (best-effort)
      navigator.clipboard?.writeText(resp.result).catch(() => {});
      showToast(`已替换为商务英文（${resp.elapsedSec}s，⌘Z 可撤回）`);
    } catch (err) {
      showToast(`转换失败（原文已保留）：${err?.message || err}`, true);
    } finally {
      delete composeBox.dataset.mepBusy;
      if (triggerBtn) {
        triggerBtn.disabled = false;
        triggerBtn.classList.remove("mep-busy");
        triggerBtn.textContent = origBtnText || "转商务英文";
      }
    }
  }

  // Hotkey listener inside Gmail compose boxes:
  // macOS: Control + Command + X (⌃⌘X)
  // Windows/Linux: Alt + Shift + E
  document.addEventListener(
    "keydown",
    (e) => {
      const isMacShortcut = e.ctrlKey && e.metaKey && !e.altKey && !e.shiftKey && e.key.toLowerCase() === "x";
      const isWinShortcut = !e.ctrlKey && !e.metaKey && e.altKey && e.shiftKey && e.key.toLowerCase() === "e";
      if (!isMacShortcut && !isWinShortcut) return;

      const box = findActiveComposeBox();
      if (!box) return;

      e.preventDefault();
      e.stopPropagation();
      polishComposeBox(box);
    },
    true
  );

  // Inject "转商务英文" toolbar button into every Gmail compose/reply window
  function injectButtons() {
    const composeBoxes = document.querySelectorAll('div[role="textbox"][contenteditable="true"]');
    composeBoxes.forEach((box) => {
      // Walk up to the compose form/dialog container
      const container =
        box.closest('div[role="dialog"]') ||
        box.closest("table.iN") ||
        box.closest("div.M9") ||
        box.closest("form");
      if (!container) return;

      // Find the send button row / bottom toolbar
      const toolbar =
        container.querySelector("tr.btC td.gU.Up") ||
        container.querySelector("div.dC") ||
        container.querySelector('div[role="button"][data-tooltip*="发送"]')?.parentElement ||
        container.querySelector('div[role="button"][data-tooltip*="Send"]')?.parentElement;
      if (!toolbar) return;

      if (container.querySelector(`.${BTN_CLASS}`)) return;

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = BTN_CLASS;
      btn.textContent = "转商务英文";
      btn.title = "将选中中文（或签名前正文）一键替换为商务英文（快捷键 ⌃⌘X）";
      btn.addEventListener("mousedown", (ev) => {
        // Prevent losing selection inside the compose box when clicking the button
        ev.preventDefault();
      });
      btn.addEventListener("click", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        polishComposeBox(box, btn);
      });

      toolbar.insertAdjacentElement("afterend", btn);
    });
  }

  const observer = new MutationObserver(() => injectButtons());
  observer.observe(document.documentElement, { childList: true, subtree: true });
  injectButtons();
})();
