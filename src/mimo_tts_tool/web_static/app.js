const form = document.querySelector("#ttsForm");
const apiStatus = document.querySelector("#apiStatus");
const securityBox = document.querySelector("#securityBox");
const securityTitle = document.querySelector("#securityTitle");
const securityDetail = document.querySelector("#securityDetail");
const tokenField = document.querySelector("#tokenField");
const accessTokenInput = document.querySelector("#accessToken");
const voiceSelect = document.querySelector("#voice");
const voiceField = document.querySelector("#voiceField");
const voicePromptField = document.querySelector("#voicePromptField");
const sampleField = document.querySelector("#sampleField");
const styleField = document.querySelector("#styleField");
const styleInput = document.querySelector("#style");
const voicePromptInput = document.querySelector("#voicePrompt");
const textInput = document.querySelector("#text");
const textStats = document.querySelector("#textStats");
const runStatus = document.querySelector("#runStatus");
const submitButton = document.querySelector("#submitButton");
const mobileSubmitButton = document.querySelector(".mobile-submit-button");
const audioPlayer = document.querySelector("#audioPlayer");
const downloadLink = document.querySelector("#downloadLink");
const clearButton = document.querySelector("#clearButton");
const clearTextButton = document.querySelector("#clearTextButton");
const clearStyleButton = document.querySelector("#clearStyleButton");
const clearHistoryButton = document.querySelector("#clearHistoryButton");
const randomButton = document.querySelector("#randomButton");
const composeStyleButton = document.querySelector("#composeStyleButton");
const errorBox = document.querySelector("#errorBox");
const modelName = document.querySelector("#modelName");
const audioFormat = document.querySelector("#audioFormat");
const styleChips = document.querySelector("#styleChips");
const exampleChips = document.querySelector("#exampleChips");
const historyList = document.querySelector("#historyList");
const mobileSectionToggle = document.querySelector(".side-panel .mobile-section-toggle");
const sidePanel = document.querySelector(".side-panel");
const assistToggle = document.querySelector(".assist-toggle");
const editorPanel = document.querySelector(".editor-panel");
const historyToggle = document.querySelector(".history-toggle");
const historySection = document.querySelector(".history-section");

const stylePresets = [
  "温柔、自然、语速稍慢，像夜间电台主持人",
  "明亮、轻快、语尾上扬，像刚收到好消息",
  "冷静、克制、低声，带一点疏离感",
  "兴奋、语速略快，带明显笑意",
  "疲惫但温柔，有轻微气声和停顿",
  "严谨、清晰、播报感，字句有力度",
  "四川方言口音，亲切、有生活气",
  "粤语口音，轻松、利落、带笑意",
  "悬疑旁白，低沉、慢速、停顿明显",
  "儿童故事感，活泼、夸张、节奏分明",
];

const examples = [
  "今天的风很轻，像是有人把城市的音量调低了一样。",
  "老板，我有个好消息。我们不只是赶上了进度，还提前完成了测试。",
  "(低声)别出声。门外的脚步声停下来了。",
  "欢迎收听午夜频道。我是今晚陪你的人。",
  "(唱歌)月光落在窗台上，像一封迟到的信。",
  "这是一段产品演示语音，请注意语速、重音和停顿。",
];

const designPrompts = [
  "年轻女性，声音清亮、温柔，语速略慢，像深夜电台主持人。",
  "中年男性，低沉、有磁性，表达克制，适合纪录片旁白。",
  "活泼少年音，语速较快，带一点调皮和得意。",
  "年长女性，温暖、稳重、略带沙哑，像在讲旧故事。",
];

let currentAudioUrl = null;
let currentPayload = null;
let historyItems = [];
let historyDbPromise = null;
const historyLimit = 8;
let serverConfig = {
  accessTokenRequired: false,
  killSwitchActive: false,
  limits: { maxTextChars: 1000 },
};

init();

async function init() {
  renderPresetChips();
  renderExampleChips();
  historyItems = await loadPersistentHistory();
  renderHistory();
  bindModeSwitcher();
  bindForm();
  bindClear();
  bindTextTools();
  bindMobileLayout();
  await Promise.all([loadVoices(), loadConfig()]);
  updateMode();
  updateTextStats();
}

function bindModeSwitcher() {
  document.querySelectorAll('input[name="mode"]').forEach((input) => {
    input.addEventListener("change", updateMode);
  });
}

function bindForm() {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearError();
    setBusy(true);
    runStatus.textContent = "生成中";

    try {
      const formData = new FormData(form);
      const mode = formData.get("mode");
      validateForm(mode, formData);

      const response = await fetch("/api/synthesize", {
        method: "POST",
        headers: accessHeaders(),
        body: formData,
      });
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.error || "请求失败");
      }
      renderAudio(payload);
      addHistoryItem(mode, formData, payload);
      runStatus.textContent = "已生成";
    } catch (error) {
      runStatus.textContent = "生成失败";
      showError(error.message || String(error));
    } finally {
      setBusy(false);
    }
  });
}

function bindClear() {
  clearButton.addEventListener("click", clearOutput);
  clearTextButton.addEventListener("click", () => {
    textInput.value = "";
    textInput.focus();
    updateTextStats();
  });
  clearStyleButton.addEventListener("click", () => {
    styleInput.value = "";
    styleChips.querySelectorAll("button").forEach((button) => button.classList.remove("active"));
  });
  clearHistoryButton.addEventListener("click", () => {
    historyItems = [];
    persistHistory().catch((error) => console.warn("Could not clear history", error));
    renderHistory();
  });
}

function bindTextTools() {
  textInput.addEventListener("input", updateTextStats);
  document.querySelectorAll("[data-insert]").forEach((button) => {
    button.addEventListener("click", () => insertAtCursor(textInput, button.dataset.insert));
  });
  randomButton.addEventListener("click", applyRandomIdea);
  composeStyleButton.addEventListener("click", composeStyle);
}

function bindMobileLayout() {
  if (!mobileSectionToggle || !sidePanel) {
    return;
  }
  mobileSectionToggle.addEventListener("click", () => {
    const isOpen = sidePanel.classList.toggle("open");
    mobileSectionToggle.setAttribute("aria-expanded", String(isOpen));
  });
  if (assistToggle && editorPanel) {
    assistToggle.addEventListener("click", () => {
      const isOpen = editorPanel.classList.toggle("assist-open");
      assistToggle.setAttribute("aria-expanded", String(isOpen));
    });
  }
  if (historyToggle && historySection) {
    historyToggle.addEventListener("click", () => {
      const isOpen = historySection.classList.toggle("history-open");
      historyToggle.setAttribute("aria-expanded", String(isOpen));
    });
  }
}

async function loadVoices() {
  const response = await fetch("/api/voices");
  const payload = await response.json();
  voiceSelect.innerHTML = "";
  for (const voice of payload.voices || []) {
    const option = document.createElement("option");
    option.value = voice.voice_id;
    option.textContent = `${voice.voice_id} / ${voice.language} / ${voice.gender}`;
    voiceSelect.append(option);
  }
}

async function loadConfig() {
  const response = await fetch("/api/config");
  const payload = await response.json();
  serverConfig = payload;
  if (payload.apiKeyConfigured) {
    apiStatus.textContent = "API Key 已加载";
    apiStatus.classList.add("ready");
    apiStatus.classList.remove("missing");
  } else {
    apiStatus.textContent = "缺少 API Key";
    apiStatus.classList.add("missing");
    apiStatus.classList.remove("ready");
  }
  tokenField.classList.toggle("hidden", !payload.accessTokenRequired);
  renderSecurityState(payload);
}

function updateMode() {
  const mode = new FormData(form).get("mode");
  document.querySelectorAll(".segments label").forEach((label) => {
    const input = label.querySelector("input");
    label.classList.toggle("active", Boolean(input && input.checked));
  });
  voiceField.classList.toggle("hidden", mode !== "synth");
  voicePromptField.classList.toggle("hidden", mode !== "design");
  sampleField.classList.toggle("hidden", mode !== "clone");
  styleField.classList.toggle("hidden", mode === "design");

  if (mode === "design" && !voicePromptInput.value.trim()) {
    voicePromptInput.value = designPrompts[0];
  }
}

function validateForm(mode, formData) {
  const text = String(formData.get("text") || "").trim();
  if (!text) {
    throw new Error("文本不能为空");
  }
  const maxTextChars = getMaxTextChars();
  if ([...text].length > maxTextChars) {
    throw new Error(`文本过长，最大 ${maxTextChars} 字`);
  }
  if (serverConfig.accessTokenRequired && !accessTokenInput.value.trim()) {
    throw new Error("请输入访问口令");
  }
  if (mode === "design") {
    const prompt = String(formData.get("voice_prompt") || "").trim();
    if (!prompt) {
      throw new Error("音色描述不能为空");
    }
  }
  if (mode === "clone") {
    const sample = formData.get("sample");
    if (!sample || sample.size === 0) {
      throw new Error("请选择 mp3 或 wav 样本");
    }
  }
}

function renderAudio(payload) {
  if (currentAudioUrl) {
    URL.revokeObjectURL(currentAudioUrl);
  }
  currentPayload = payload;
  const bytes = base64ToBytes(payload.audio);
  const blob = new Blob([bytes], { type: payload.mime });
  currentAudioUrl = URL.createObjectURL(blob);
  audioPlayer.src = currentAudioUrl;
  audioPlayer.load();
  downloadLink.href = currentAudioUrl;
  downloadLink.download = payload.filename;
  downloadLink.classList.remove("disabled");
  modelName.textContent = payload.model || "-";
  audioFormat.textContent = String(payload.format || "-").toUpperCase();
}

function clearOutput() {
  if (currentAudioUrl) {
    URL.revokeObjectURL(currentAudioUrl);
    currentAudioUrl = null;
  }
  currentPayload = null;
  audioPlayer.removeAttribute("src");
  audioPlayer.load();
  downloadLink.removeAttribute("href");
  downloadLink.classList.add("disabled");
  modelName.textContent = "-";
  audioFormat.textContent = "-";
  runStatus.textContent = "待生成";
  clearError();
}

function renderPresetChips() {
  styleChips.innerHTML = "";
  for (const preset of stylePresets) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = preset.split("，")[0];
    button.title = preset;
    button.addEventListener("click", () => {
      button.classList.toggle("active");
      syncStyleFromActiveChips();
    });
    styleChips.append(button);
  }
}

function renderExampleChips() {
  exampleChips.innerHTML = "";
  for (const example of examples) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = example.replace(/[()]/g, "").slice(0, 12);
    button.title = example;
    button.addEventListener("click", () => {
      textInput.value = example;
      updateTextStats();
    });
    exampleChips.append(button);
  }
}

function syncStyleFromActiveChips() {
  const active = [...styleChips.querySelectorAll("button.active")].map((button) => button.title);
  styleInput.value = active.join("；");
}

function composeStyle() {
  const picked = pickMany(stylePresets, 3);
  styleInput.value = picked.join("；");
  styleChips.querySelectorAll("button").forEach((button) => {
    button.classList.toggle("active", picked.includes(button.title));
  });
}

function applyRandomIdea() {
  const mode = pick(["synth", "design"]);
  document.querySelector(`input[name="mode"][value="${mode}"]`).checked = true;
  updateMode();

  if (voiceSelect.options.length > 0) {
    voiceSelect.selectedIndex = Math.floor(Math.random() * voiceSelect.options.length);
  }
  styleInput.value = pick(stylePresets);
  voicePromptInput.value = pick(designPrompts);
  textInput.value = pick(examples);
  updateTextStats();
  clearError();
}

function insertAtCursor(target, value) {
  const start = target.selectionStart || 0;
  const end = target.selectionEnd || 0;
  const before = target.value.slice(0, start);
  const after = target.value.slice(end);
  target.value = `${before}${value}${after}`;
  const next = start + value.length;
  target.focus();
  target.setSelectionRange(next, next);
  updateTextStats();
}

function updateTextStats() {
  const text = textInput.value;
  const chars = [...text].length;
  const lines = text ? text.split(/\r?\n/).length : 0;
  const maxTextChars = getMaxTextChars();
  textStats.textContent = `${chars}/${maxTextChars} 字 / ${lines} 行`;
  textStats.classList.toggle("danger", chars > maxTextChars);
}

function addHistoryItem(mode, formData, payload) {
  const item = {
    id: Date.now(),
    mode,
    text: String(formData.get("text") || ""),
    style: String(formData.get("style") || ""),
    voice: String(formData.get("voice") || ""),
    voicePrompt: String(formData.get("voice_prompt") || ""),
    model: payload.model || "",
    format: payload.format || "",
    audio: payload.audio,
    mime: payload.mime,
    filename: payload.filename,
  };
  historyItems.unshift(item);
  historyItems = historyItems.slice(0, historyLimit);
  persistHistory().catch((error) => console.warn("Could not save history", error));
  renderHistory();
}

function renderHistory() {
  historyList.innerHTML = "";
  if (historyItems.length === 0) {
    const empty = document.createElement("div");
    empty.className = "history-empty";
    empty.textContent = "还没有生成记录";
    historyList.append(empty);
    return;
  }

  for (const item of historyItems) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "history-item";
    const title = document.createElement("strong");
    title.textContent = `${modeLabel(item.mode)} / ${item.format.toUpperCase()}`;
    const preview = document.createElement("span");
    preview.textContent = item.text;
    button.append(title, preview);
    button.addEventListener("click", () => restoreHistoryItem(item));
    historyList.append(button);
  }
}

function restoreHistoryItem(item) {
  document.querySelector(`input[name="mode"][value="${item.mode}"]`).checked = true;
  updateMode();
  textInput.value = item.text;
  styleInput.value = item.style;
  voicePromptInput.value = item.voicePrompt;
  if (item.voice && [...voiceSelect.options].some((option) => option.value === item.voice)) {
    voiceSelect.value = item.voice;
  }
  renderAudio(item);
  runStatus.textContent = "已恢复";
  updateTextStats();
}

function modeLabel(mode) {
  if (mode === "design") return "声音设计";
  if (mode === "clone") return "声音克隆";
  return "内置音色";
}

function base64ToBytes(value) {
  const binary = atob(value);
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) {
    bytes[index] = binary.charCodeAt(index);
  }
  return bytes;
}

function setBusy(isBusy) {
  [submitButton, mobileSubmitButton].filter(Boolean).forEach((button) => {
    button.disabled = isBusy;
    button.textContent = isBusy ? "生成中" : "生成音频";
  });
}

function showError(message) {
  errorBox.textContent = message;
  errorBox.classList.remove("hidden");
}

function clearError() {
  errorBox.textContent = "";
  errorBox.classList.add("hidden");
}

function pick(items) {
  return items[Math.floor(Math.random() * items.length)];
}

function pickMany(items, count) {
  return [...items].sort(() => Math.random() - 0.5).slice(0, count);
}

function accessHeaders() {
  const token = accessTokenInput.value.trim();
  return token ? { "X-Mimo-Web-Token": token } : {};
}

function renderSecurityState(config) {
  securityBox.classList.toggle("blocked", config.killSwitchActive);
  if (config.killSwitchActive) {
    securityTitle.textContent = "急停已启用";
    securityDetail.textContent = "当前拒绝所有合成请求";
    return;
  }
  securityTitle.textContent = config.accessTokenRequired ? "访问口令已启用" : "访问口令未启用";
  const limits = config.limits || {};
  securityDetail.textContent = `每分钟 ${limits.maxRequestsPerMinute} 次 / 每日 ${limits.maxRequestsPerDay} 次 / 并发 ${limits.maxConcurrent}`;
}

function getMaxTextChars() {
  const limits = serverConfig && serverConfig.limits ? serverConfig.limits : {};
  return Number(limits.maxTextChars || 1000);
}

function getHistoryDb() {
  if (!("indexedDB" in window)) {
    return Promise.resolve(null);
  }
  if (historyDbPromise) {
    return historyDbPromise;
  }
  historyDbPromise = new Promise((resolve, reject) => {
    const request = indexedDB.open("mimo-tts-studio", 1);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains("history")) {
        db.createObjectStore("history", { keyPath: "id" });
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
  return historyDbPromise;
}

async function loadPersistentHistory() {
  const db = await getHistoryDb();
  if (!db) {
    return loadLocalStorageHistory();
  }
  return new Promise((resolve, reject) => {
    const transaction = db.transaction("history", "readonly");
    const store = transaction.objectStore("history");
    const request = store.getAll();
    request.onsuccess = () => {
      const items = request.result || [];
      items.sort((a, b) => b.id - a.id);
      resolve(items.slice(0, historyLimit));
    };
    request.onerror = () => reject(request.error);
  });
}

async function persistHistory() {
  const db = await getHistoryDb();
  if (!db) {
    localStorage.setItem("mimo-tts-history", JSON.stringify(historyItems));
    return;
  }
  await new Promise((resolve, reject) => {
    const transaction = db.transaction("history", "readwrite");
    const store = transaction.objectStore("history");
    transaction.oncomplete = () => resolve();
    transaction.onerror = () => reject(transaction.error);
    store.clear();
    for (const item of historyItems) {
      store.put(item);
    }
  });
}

function loadLocalStorageHistory() {
  try {
    const items = JSON.parse(localStorage.getItem("mimo-tts-history") || "[]");
    return Array.isArray(items) ? items.slice(0, historyLimit) : [];
  } catch {
    return [];
  }
}
