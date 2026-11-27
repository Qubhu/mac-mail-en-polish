const PRESETS = {
  gemini: {
    apiUrl: "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
    model: "gemini-2.5-flash",
    reasoningEffort: "none"
  },
  deepseek: {
    apiUrl: "https://api.deepseek.com/chat/completions",
    model: "deepseek-chat",
    reasoningEffort: ""
  },
  openai: {
    apiUrl: "https://api.openai.com/v1/chat/completions",
    model: "gpt-4o-mini",
    reasoningEffort: ""
  },
  openrouter: {
    apiUrl: "https://openrouter.ai/api/v1/chat/completions",
    model: "google/gemini-2.5-flash",
    reasoningEffort: ""
  },
  kimi: {
    apiUrl: "https://api.moonshot.cn/v1/chat/completions",
    model: "moonshot-v1-8k",
    reasoningEffort: ""
  },
  dashscope: {
    apiUrl: "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
    model: "qwen-plus",
    reasoningEffort: ""
  },
  ollama: {
    apiUrl: "http://127.0.0.1:11434/v1/chat/completions",
    model: "qwen2.5:7b",
    reasoningEffort: ""
  },
  custom: null
};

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

const els = {
  provider: document.getElementById("provider"),
  apiUrl: document.getElementById("apiUrl"),
  model: document.getElementById("model"),
  reasoningEffort: document.getElementById("reasoningEffort"),
  apiKey: document.getElementById("apiKey"),
  includeSignoff: document.getElementById("includeSignoff"),
  guideText: document.getElementById("guideText"),
  importConfig: document.getElementById("importConfig"),
  importGuide: document.getElementById("importGuide"),
  resetGuide: document.getElementById("resetGuide"),
  saveBtn: document.getElementById("saveBtn"),
  testBtn: document.getElementById("testBtn"),
  status: document.getElementById("status"),
  testBox: document.getElementById("testBox"),
  testOutput: document.getElementById("testOutput")
};

function inferProvider(apiUrl, explicitProvider) {
  if (explicitProvider && Object.prototype.hasOwnProperty.call(PRESETS, explicitProvider)) {
    return explicitProvider;
  }
  const u = (apiUrl || "").toLowerCase();
  if (u.includes("generativelanguage.googleapis.com")) return "gemini";
  if (u.includes("api.deepseek.com")) return "deepseek";
  if (u.includes("api.openai.com")) return "openai";
  if (u.includes("openrouter.ai")) return "openrouter";
  if (u.includes("api.moonshot.cn")) return "kimi";
  if (u.includes("dashscope.aliyuncs.com")) return "dashscope";
  if (u.includes("127.0.0.1") || u.includes("localhost")) return "ollama";
  return "custom";
}

async function applyImportedJsonText(rawText, filename) {
  let obj;
  try {
    obj = JSON.parse(rawText);
  } catch (err) {
    setStatus(`❌ 配置文件解析失败：${err.message}`, true);
    return;
  }
  if (!obj || typeof obj !== "object") {
    setStatus("❌ 配置文件格式不正确。", true);
    return;
  }

  const apiUrl = (obj.apiUrl ?? obj.api_url ?? els.apiUrl.value).trim();
  const model = (obj.model ?? els.model.value).trim();
  const apiKey = (obj.apiKey ?? obj.api_key ?? els.apiKey.value).trim();
  const reasoningEffort = obj.reasoningEffort ?? obj.reasoning_effort ?? els.reasoningEffort.value;
  const includeSignoff =
    obj.includeSignoff !== undefined
      ? Boolean(obj.includeSignoff)
      : obj.include_signoff !== undefined
        ? Boolean(obj.include_signoff)
        : els.includeSignoff.checked;
  const guideText = obj.guideText ?? obj.guide_text ?? els.guideText.value;

  els.provider.value = inferProvider(apiUrl, obj.provider);
  els.apiUrl.value = apiUrl;
  els.model.value = model;
  els.reasoningEffort.value = reasoningEffort ?? "";
  els.apiKey.value = apiKey;
  els.includeSignoff.checked = includeSignoff;
  if (guideText) {
    els.guideText.value = guideText;
  }

  const settings = readForm();
  await chrome.storage.local.set(settings);
  setStatus(`✅ 已导入 ${filename} 并保存，正在自动测试连接…`);
  await runLiveTest(settings);
}

async function runLiveTest(settings) {
  els.testBox.classList.remove("hidden");
  els.testOutput.textContent = "请求中…";

  const sample =
    "Sam，关于下季度的续约报价，经过我们内部多轮沟通，可以满足你们的目标价格，但新价格需要从 2027 年 1 月 1 日开始生效。请帮忙确认一下是否可以接受。";

  const resp = await chrome.runtime.sendMessage({
    type: "TEST_SETTINGS",
    settings,
    text: sample
  });

  if (resp && resp.ok) {
    setStatus(`✅ 配置已生效并通过测试（${resp.model}，耗时 ${resp.elapsedSec}s）`);
    els.testOutput.textContent = resp.result;
  } else {
    setStatus(`❌ 测试失败：${resp?.error || "未知错误"}`, true);
    els.testOutput.textContent = resp?.error || "未知错误";
  }
}

function setStatus(msg, isErr = false) {
  els.status.textContent = msg;
  els.status.className = isErr ? "status err" : "status";
}

function readForm() {
  return {
    provider: els.provider.value,
    apiUrl: els.apiUrl.value.trim(),
    model: els.model.value.trim(),
    reasoningEffort: els.reasoningEffort.value,
    apiKey: els.apiKey.value.trim(),
    includeSignoff: els.includeSignoff.checked,
    guideText: els.guideText.value
  };
}

async function loadSettings() {
  const defaults = {
    provider: "gemini",
    apiUrl: PRESETS.gemini.apiUrl,
    model: PRESETS.gemini.model,
    reasoningEffort: PRESETS.gemini.reasoningEffort,
    apiKey: "",
    includeSignoff: false,
    guideText: DEFAULT_GUIDE
  };
  const saved = await chrome.storage.local.get(defaults);
  els.provider.value = saved.provider || "gemini";
  els.apiUrl.value = saved.apiUrl || "";
  els.model.value = saved.model || "";
  els.reasoningEffort.value = saved.reasoningEffort ?? "";
  els.apiKey.value = saved.apiKey || "";
  els.includeSignoff.checked = Boolean(saved.includeSignoff);
  els.guideText.value = saved.guideText || DEFAULT_GUIDE;
}

els.provider.addEventListener("change", () => {
  const preset = PRESETS[els.provider.value];
  if (preset) {
    els.apiUrl.value = preset.apiUrl;
    els.model.value = preset.model;
    els.reasoningEffort.value = preset.reasoningEffort;
  }
});

els.importConfig.addEventListener("change", async (ev) => {
  const file = ev.target.files?.[0];
  if (!file) return;
  await applyImportedJsonText(await file.text(), file.name);
});

els.importGuide.addEventListener("change", async (ev) => {
  const file = ev.target.files?.[0];
  if (!file) return;
  const text = await file.text();
  els.guideText.value = text;
  setStatus(`已导入术语表：${file.name}（请点击“保存配置”）`);
});

// Support dragging & dropping a .json config file or .md glossary onto the page
document.addEventListener("dragover", (ev) => {
  ev.preventDefault();
  document.body.classList.add("drag-over");
});

document.addEventListener("dragleave", (ev) => {
  if (!ev.relatedTarget) {
    document.body.classList.remove("drag-over");
  }
});

document.addEventListener("drop", async (ev) => {
  ev.preventDefault();
  document.body.classList.remove("drag-over");
  const file = ev.dataTransfer?.files?.[0];
  if (!file) return;
  const text = await file.text();
  if (file.name.toLowerCase().endsWith(".json")) {
    await applyImportedJsonText(text, file.name);
  } else {
    els.guideText.value = text;
    await chrome.storage.local.set(readForm());
    setStatus(`✅ 已拖入并保存术语表：${file.name}`);
  }
});

els.resetGuide.addEventListener("click", () => {
  els.guideText.value = DEFAULT_GUIDE;
  setStatus("已恢复默认模板（请点击“保存配置”）");
});

els.saveBtn.addEventListener("click", async () => {
  await chrome.storage.local.set(readForm());
  setStatus("✅ 已保存，立即在 Gmail 中生效");
});

els.testBtn.addEventListener("click", async () => {
  const settings = readForm();
  await chrome.storage.local.set(settings);
  setStatus("正在测试连接与润色…");
  await runLiveTest(settings);
});

loadSettings();
