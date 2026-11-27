/* Background service worker for Gmail Business English Polisher (MV3).
 * Handles all LLM API requests (Google Gemini, DeepSeek, OpenAI, OpenRouter,
 * Moonshot/Kimi, DashScope/Qwen, Ollama, or any OpenAI-compatible endpoint)
 * cleanly without CORS issues from mail.google.com.
 */

const DEFAULT_GUIDE = `# 商务英文邮件写作偏好与自定义术语表

## 一、个人写作风格与润色规则
1. 整体语气：简洁、清晰、礼貌、实务导向（concise, polite, professional, action-oriented），避免生硬中式直译和过度浮夸的套话。
2. 开头与称呼：若原文带姓名/称呼（如 Sam，/ Hi Alex），规范为 Hi Sam,（半角逗号）；若无称呼但属于完整回复邮件，补充简洁礼貌开头；局部短句不硬加开头和结尾。
3. 结尾与签名：完整邮件末尾补充一句自然得体的礼貌收尾句（如 Looking forward to your confirmation. / Thank you for your support.）。
4. 数字与事实零篡改：严格保留所有金额、币种、日期、编号、地址、人名、公司名和列表结构，不编造承诺或条件。

## 二、常用商务术语（可自由补充你的行业词表）
- 报价 / 报价单：quotation (quote)
- 询价单：RFQ
- 采购订单：PO (Purchase Order)
- 合同期：contract term (e.g., 12-month term)
- 续约：renewal
- 交付周期 / 工期：lead time
- 商业发票 / 账单：invoice
- 增值税发票：Fapiao (VAT Fapiao)
- 贷记单 / 红冲：credit note
- 增值税 / 预提税：VAT / WHT
- 一次性费用：one-time charge (OTC)
- 按天折算：pro-rata (prorated)
- 升级处理：escalation (escalate)
`;

const DEFAULT_SETTINGS = {
  provider: "gemini",
  apiUrl: "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
  apiKey: "",
  model: "gemini-2.5-flash",
  reasoningEffort: "none",
  temperature: 0.25,
  includeSignoff: false,
  guideText: DEFAULT_GUIDE
};

chrome.action.onClicked.addListener(() => {
  chrome.runtime.openOptionsPage();
});

function buildSystemPrompt(guideText, includeSignoff) {
  const signoffRule = includeSignoff
    ? "   - End standalone emails with a polite sign-off line such as 'Best regards,'."
    : "   - Do NOT append 'Best regards,' or a sender name unless the input explicitly contains a sign-off (e.g., '祝好', '此致', 'Best regards'), because Gmail usually inserts the user's signature automatically.";

  return (
    "You are a professional business English email polisher.\n" +
    "Convert the user's input text (typically complete Chinese sentences, possibly mixed with " +
    "English terms, names, numbers, or bullet lists) into natural, polished, concise " +
    "international business English ready to send via email.\n\n" +
    "STRICT OUTPUT RULES:\n" +
    "1. Output ONLY the final English text. Never include explanations, notes, alternatives, " +
    "surrounding quotes, or markdown code fences.\n" +
    "2. Follow every style rule and terminology mapping in the guide below. Prefer standard " +
    "glossary acronyms directly rather than redundant paraphrases.\n" +
    "3. Read Chinese syntax accurately (subjects, conditions, modifiers) and rewrite into " +
    "idiomatic international business English rather than literal word-for-word translation.\n" +
    "4. Opening & closing:\n" +
    "   - If the input includes a greeting or recipient name (e.g., 'Sam，' or 'Hi Alex'), " +
    "format it cleanly as 'Hi Sam,' with an ASCII comma and a blank line after it.\n" +
    "   - If the input is a standalone email body without a greeting (not just a brief single " +
    "fragment), add a clean polite opening (e.g., 'Hi,' or a brief natural opening line).\n" +
    "   - If the input is a standalone email body, add one concise, natural polite closing " +
    "sentence tailored to the intent (e.g., 'Looking forward to your confirmation.', " +
    "'Thank you for your support.', 'Please let me know if you have any questions.').\n" +
    signoffRule + "\n" +
    "5. Preserve ALL factual details with 100% fidelity: numbers, currencies, dates, IDs, " +
    "addresses, person/company names, and list structure. Never invent commitments, prices, " +
    "discounts, or deadlines.\n" +
    "6. If the input is already in English, polish it lightly into smoother, more natural " +
    "business English while preserving all facts and intent.\n\n" +
    "--- STYLE & GLOSSARY GUIDE ---\n" +
    (guideText || DEFAULT_GUIDE) + "\n"
  );
}

function stripCodeFences(text) {
  const s = (text || "").trim();
  const m = s.match(/^```[a-zA-Z0-9_-]*\n([\s\S]*?)\n```$/);
  return m ? m[1].trim() : s;
}

function isLocalUrl(urlStr) {
  try {
    const host = new URL(urlStr).hostname.toLowerCase();
    return host === "localhost" || host === "127.0.0.1" || host === "::1";
  } catch {
    return false;
  }
}

async function callChatCompletion(settings, text) {
  const apiUrl = (settings.apiUrl || DEFAULT_SETTINGS.apiUrl).trim();
  const apiKey = (settings.apiKey || "").trim();
  const model = (settings.model || DEFAULT_SETTINGS.model).trim();
  const temperature = Number.isFinite(Number(settings.temperature))
    ? Number(settings.temperature)
    : 0.25;

  if (!apiKey && !isLocalUrl(apiUrl)) {
    throw new Error("未配置 API Key，请点击扩展图标打开设置页填写。");
  }

  const systemPrompt = buildSystemPrompt(settings.guideText, Boolean(settings.includeSignoff));
  const basePayload = {
    model,
    temperature,
    messages: [
      { role: "system", content: systemPrompt },
      { role: "user", content: text }
    ]
  };

  const reasoningEffort = (settings.reasoningEffort || "").trim();
  const headers = { "Content-Type": "application/json" };
  if (apiKey) {
    headers["Authorization"] = `Bearer ${apiKey}`;
  }

  async function doFetch(payload) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 20000);
    try {
      const resp = await fetch(apiUrl, {
        method: "POST",
        headers,
        body: JSON.stringify(payload),
        signal: controller.signal
      });
      const raw = await resp.text();
      if (!resp.ok) {
        const err = new Error(`HTTP ${resp.status}: ${raw.slice(0, 220)}`);
        err.status = resp.status;
        throw err;
      }
      const data = JSON.parse(raw);
      const content = data?.choices?.[0]?.message?.content || "";
      const cleaned = stripCodeFences(content);
      if (!cleaned) {
        throw new Error("模型返回为空，请检查模型名或重试。");
      }
      return cleaned;
    } finally {
      clearTimeout(timer);
    }
  }

  // Send reasoning_effort when configured; if an endpoint rejects it with HTTP 400,
  // gracefully retry once without reasoning_effort.
  if (reasoningEffort) {
    try {
      return await doFetch({ ...basePayload, reasoning_effort: reasoningEffort });
    } catch (err) {
      if (err && err.status === 400) {
        return await doFetch(basePayload);
      }
      throw err;
    }
  }
  return await doFetch(basePayload);
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || (msg.type !== "POLISH_EMAIL" && msg.type !== "TEST_SETTINGS")) {
    return false;
  }

  (async () => {
    const t0 = Date.now();
    try {
      const settings =
        msg.type === "TEST_SETTINGS" && msg.settings
          ? { ...DEFAULT_SETTINGS, ...msg.settings }
          : { ...DEFAULT_SETTINGS, ...(await chrome.storage.local.get(DEFAULT_SETTINGS)) };

      const inputText = (msg.text || "").trim();
      if (!inputText) {
        sendResponse({ ok: false, error: "未检测到需要转换的文字。" });
        return;
      }
      const result = await callChatCompletion(settings, inputText);
      const elapsedSec = ((Date.now() - t0) / 1000).toFixed(2);
      sendResponse({ ok: true, result, elapsedSec, model: settings.model });
    } catch (err) {
      const message =
        err?.name === "AbortError"
          ? "请求超时（20 秒），请检查网络或代理。"
          : String(err?.message || err);
      sendResponse({ ok: false, error: message });
    }
  })();

  return true; // keep message channel open for async response
});
