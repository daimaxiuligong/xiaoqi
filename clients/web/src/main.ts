/**
 * 小栖伙伴控制台（跨端 Web / PWA）
 * 页：操控 / 动作 / 对话 / 诊断；浅色默认 + 主题切换；中/英
 */
import actionsJson from "../../shared/actions.json";
import { dictionaries, normalizeLang, type Dict, type Lang } from "./i18n";
import "./style.css";

type ActionDef = { id: string; label: string; defaults: Record<string, number>; labelEn?: string };
type Status = { dialog: string; motion: string; emotion: string; camera: string; connected: boolean };
type ViewId = "control" | "motion" | "chat" | "log";
type Theme = "light" | "dark";

const ACTIONS = actionsJson.actions as ActionDef[];
let lang: Lang = normalizeLang(localStorage.getItem("xiaoqi.lang"));
let theme: Theme = (localStorage.getItem("xiaoqi.theme") as Theme) === "dark" ? "dark" : "light";
let t: Dict = dictionaries[lang];

function groupKeys() {
  return [
    { id: "all", label: t.groupAll },
    { id: "basic", label: t.groupBasic },
    { id: "show", label: t.groupShow },
    { id: "arm", label: t.groupArm },
  ] as const;
}

function guessGroup(id: string): string {
  if (["hand_wave", "hands_up", "hands_down", "windmill"].includes(id)) return "arm";
  if (["home", "walk", "turn", "jump", "sit", "bend", "updown", "shake_leg"].includes(id)) return "basic";
  return "show";
}

function actionLabel(a: ActionDef) {
  return lang === "en" ? a.labelEn || a.id : a.label;
}

class Bridge {
  private ws: WebSocket | null = null;
  private id = 0;
  onLog: (line: string) => void = () => undefined;
  onStatus: (s: Partial<Status>) => void = () => undefined;

  connect(url: string) {
    this.ws?.close();
    this.ws = new WebSocket(url);
    this.ws.onopen = () => {
      this.onStatus({ connected: true });
      this.onLog(`connected ${url}`);
      for (const topic of ["/xiaoqi/dialog_state", "/xiaoqi/motion_status", "/xiaoqi/emotion", "/xiaoqi/camera/status"]) {
        this.subscribe(topic);
      }
    };
    this.ws.onclose = () => {
      this.onStatus({ connected: false });
      this.onLog("disconnected");
    };
    this.ws.onerror = () => this.onLog("socket error");
    this.ws.onmessage = (ev) => this.handleMessage(String(ev.data));
  }

  disconnect() {
    this.ws?.close();
    this.ws = null;
  }

  private handleMessage(raw: string) {
    try {
      const msg = JSON.parse(raw);
      if (msg.op === "publish" && msg.msg) {
        const topic: string = msg.topic || "";
        if (topic.endsWith("dialog_state")) this.onStatus({ dialog: msg.msg.data ?? "" });
        else if (topic.endsWith("motion_status")) this.onStatus({ motion: msg.msg.data ?? "" });
        else if (topic.endsWith("emotion")) this.onStatus({ emotion: msg.msg.data ?? "" });
        else if (topic.endsWith("camera/status")) this.onStatus({ camera: msg.msg.data ?? "" });
        this.onLog(`<< ${raw.slice(0, 220)}`);
        return;
      }
      this.onLog(`<< ${raw.slice(0, 220)}`);
    } catch {
      this.onLog(`<< ${raw.slice(0, 220)}`);
    }
  }

  private send(obj: unknown) {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      this.onLog("not connected");
      return;
    }
    const payload = JSON.stringify(obj);
    this.ws.send(payload);
    if ((obj as { op?: string }).op !== "subscribe") this.onLog(`>> ${payload.slice(0, 240)}`);
  }

  subscribe(topic: string, type = "std_msgs/msg/String") {
    this.send({ op: "subscribe", topic, type });
  }
  callStop() {
    this.send({ op: "call_service", id: `stop-${++this.id}`, service: "/xiaoqi/stop_motion", type: "std_srvs/srv/Trigger", args: {} });
  }
  startListen() {
    this.send({ op: "call_service", id: `listen-${++this.id}`, service: "/xiaoqi/start_listen", type: "xiaoqi_msgs/srv/StartListen", args: {} });
  }
  interrupt() {
    this.send({ op: "call_service", id: `int-${++this.id}`, service: "/xiaoqi/interrupt", type: "std_srvs/srv/Trigger", args: {} });
  }
  injectText(text: string, speak = true) {
    this.send({ op: "call_service", id: `inj-${++this.id}`, service: "/xiaoqi/inject_text", type: "xiaoqi_msgs/srv/InjectText", args: { text, speak } });
  }
  setCameraEnabled(on: boolean) {
    this.send({
      op: "call_service",
      id: `cam-${++this.id}`,
      service: "/xiaoqi/camera/set_camera_enabled",
      type: "xiaoqi_msgs/srv/SetCameraEnabled",
      args: { enabled: on },
    });
  }
  sendAction(action: ActionDef) {
    const d = action.defaults;
    this.send({
      op: "send_action_goal",
      id: `act-${++this.id}`,
      action: "/xiaoqi/perform_motion",
      action_type: "xiaoqi_msgs/action/PerformMotion",
      args: {
        action: action.id,
        steps: d.steps ?? 3,
        speed: d.speed ?? 700,
        direction: d.direction ?? 1,
        amount: d.amount ?? 30,
        arm_swing: d.arm_swing ?? 50,
      },
    });
  }
}

/** 用户只填 IP/主机名；粘贴完整 URL 时也会抽出主机 */
function normalizeBoardHost(raw: string): string {
  let s = raw.trim();
  if (!s) return "127.0.0.1";
  s = s.replace(/^https?:\/\//i, "").replace(/^wss?:\/\//i, "");
  s = s.split("/")[0] || s;
  // host:port → host（IPv6 暂不特殊处理）
  if ((s.match(/:/g) || []).length === 1) s = s.split(":")[0];
  return s || "127.0.0.1";
}

function endpointsFromHost(host: string) {
  return {
    host,
    ws: `ws://${host}:9090`,
    mjpeg: `http://${host}:8081/stream.mjpg`,
  };
}

const status: Status = { dialog: "—", motion: "—", emotion: "—", camera: "—", connected: false };
const bridge = new Bridge();
let motionFilter = "all";
let motionQuery = "";
let pendingAction: ActionDef | null = null;

const defaultHost = normalizeBoardHost(localStorage.getItem("xiaoqi.host") || "127.0.0.1");
let boardHost = defaultHost;
let defaultWs = localStorage.getItem("xiaoqi.ws") || endpointsFromHost(defaultHost).ws;
let defaultMjpeg = localStorage.getItem("xiaoqi.mjpeg") || endpointsFromHost(defaultHost).mjpeg;

const app = document.querySelector<HTMLDivElement>("#app")!;

function applyChrome() {
  document.documentElement.dataset.theme = theme;
  document.title = t.appTitle;
  document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
}

function paint() {
  applyChrome();
  app.innerHTML = `
  <div class="app">
    <header class="toolbar">
      <div class="brand">
        <div class="brand-mark">栖</div>
        <div class="brand-copy"><strong data-i18n="brand">小栖</strong><span data-i18n="brandSub">${t.brandSub}</span></div>
      </div>
      <nav class="nav">
        <button data-view="control" class="active">${t.pageControl}</button>
        <button data-view="motion">${t.pageMotion}</button>
        <button data-view="chat">${t.pageChat}</button>
        <button data-view="log">${t.pageLog}</button>
      </nav>
      <div class="top-spacer"></div>
      <div class="status-chip" id="live-chip"><span class="dot"></span><span id="live-text">${t.offline}</span></div>
      <button class="btn-ghost" id="btn-lang">${lang === "zh" ? "EN" : "中文"}</button>
      <button class="btn-ghost" id="btn-theme">${theme === "light" ? t.themeDark : t.themeLight}</button>
      <button class="btn-ghost" id="btn-connect-open">${t.connect}</button>
      <button class="btn-ghost" id="btn-settings-open">${t.settings}</button>
      <button class="btn-danger-soft" id="btn-estop-open">${t.estop}</button>
    </header>

    <div class="stage">
      <section class="view control active" id="view-control">
        <aside class="side">
          <div class="metric"><div class="k">${t.dialog}</div><div class="v" id="m-dialog">—</div></div>
          <div class="metric"><div class="k">${t.motion}</div><div class="v" id="m-motion">—</div></div>
          <div class="metric"><div class="k">${t.emotion}</div><div class="v" id="m-emotion">—</div></div>
          <div class="metric"><div class="k">${t.camera}</div><div class="v" id="m-camera">—</div></div>
          <div class="metric"><div class="k">${t.link}</div><div class="v" id="m-link">—</div></div>
          <div class="tools-row" style="margin:0.2rem 0 0">
            <button class="btn-ghost" id="listen">${t.listen}</button>
            <button class="btn-ghost" id="interrupt">${t.interrupt}</button>
          </div>
        </aside>
        <div class="video-wrap" id="video-frame">
          <div class="video-empty"><strong>小栖</strong><span>${t.awaitingFeed}<br>${t.noVideoHint}</span></div>
          <img id="video" alt="xiaoqi video" />
          <div class="control-bar">
            <span class="endpoint-hint" id="video-hint">${defaultMjpeg}</span>
            <input id="mjpeg" type="hidden" value="${defaultMjpeg}" />
            <button class="btn-primary" id="video-start">${t.openVideo}</button>
            <button class="btn-ghost" id="video-stop">${t.closeVideo}</button>
            <button class="btn-ghost" id="cam-on">${t.streamOn}</button>
            <button class="btn-ghost" id="cam-off">${t.streamOff}</button>
          </div>
        </div>
      </section>

      <section class="view page" id="view-motion">
        <div class="page-head">
          <div><h2>${t.pageMotion}</h2><p>${t.motionHint}</p></div>
          <div class="page-meta" id="motion-count"></div>
        </div>
        <div class="surface fill">
          <div class="tools-row">
            <input id="motion-search" placeholder="${t.searchMotion}" />
            <div id="motion-groups" style="display:flex;gap:0.35rem;flex-wrap:wrap"></div>
          </div>
          <div class="motion-grid" id="actions"></div>
        </div>
      </section>

      <section class="view page" id="view-chat">
        <div class="page-head"><div><h2>${t.pageChat}</h2><p>${t.chatHint}</p></div></div>
        <div class="talk-grid">
          <div class="surface fill">
            <div class="chat-thread" id="chat-thread"><div class="chat-empty">${t.chatEmpty}</div></div>
            <div class="phrases" id="phrases"></div>
            <div class="composer">
              <input id="chat" placeholder="${t.chatPlaceholder}" />
              <button class="btn-primary" id="send">${t.send}</button>
            </div>
          </div>
          <div class="surface">
            <div class="tele-list">
              <div class="tele-item"><b>${t.dialog}</b><span id="c-dialog">—</span></div>
              <div class="tele-item"><b>${t.emotion}</b><span id="c-emotion">—</span></div>
              <div class="tele-item"><b>${t.motion}</b><span id="c-motion">—</span></div>
              <div class="tele-item"><b>${t.link}</b><span id="c-link">—</span></div>
            </div>
            <div class="tools-row" style="margin-top:0.85rem;margin-bottom:0">
              <button class="btn-ghost" id="listen-2">${t.listen}</button>
              <button class="btn-ghost" id="interrupt-2">${t.interrupt}</button>
            </div>
          </div>
        </div>
      </section>

      <section class="view page" id="view-log">
        <div class="page-head">
          <div><h2>${t.pageLog}</h2><p>${t.logHint}</p></div>
          <button class="btn-ghost" id="btn-clear-log">${t.clearLog}</button>
        </div>
        <div class="diag-grid">
          <div class="diag-metrics">
            <div class="diag-card"><div class="k">${t.link}</div><div class="v" id="l-link">—</div></div>
            <div class="diag-card"><div class="k">${t.dialog}</div><div class="v" id="l-dialog">—</div></div>
            <div class="diag-card"><div class="k">${t.motion}</div><div class="v" id="l-motion">—</div></div>
            <div class="diag-card"><div class="k">${t.emotion}</div><div class="v" id="l-emotion">—</div></div>
            <div class="diag-card"><div class="k">${t.camera}</div><div class="v" id="l-camera">—</div></div>
          </div>
          <div class="log-panel">
            <div class="log-panel-head">${t.logHint}</div>
            <pre id="log"><div class="log-empty">${t.logEmpty}</div></pre>
          </div>
        </div>
      </section>
    </div>
  </div>

  <nav class="dock">
    <button data-view="control" class="active">${t.pageControl}</button>
    <button data-view="motion">${t.pageMotion}</button>
    <button data-view="chat">${t.pageChat}</button>
    <button data-view="log">${t.pageLog}</button>
  </nav>

  <div class="modal-root" id="modal-connect">
    <div class="modal">
      <h3>${t.connectTitle}</h3>
      <p>${t.connectHint}</p>
      <div class="modal-body">
        <div class="field">
          <label>${t.boardIp}</label>
          <input id="board-ip" value="${boardHost}" placeholder="${t.boardIpPh}" autocomplete="off" />
        </div>
        <p class="endpoint-preview" id="connect-preview">${t.autoEndpoints}：ws://${boardHost}:9090 · http://${boardHost}:8081</p>
        <input id="url" type="hidden" value="${defaultWs}" />
      </div>
      <div class="modal-actions">
        <button class="btn-ghost" data-close="modal-connect">${t.cancel}</button>
        <button class="btn-ghost" id="btn-disconnect">${t.disconnect}</button>
        <button class="btn-primary" id="btn-connect">${t.connectAndGo}</button>
      </div>
    </div>
  </div>

  <div class="modal-root" id="modal-settings">
    <div class="modal">
      <h3>${t.settingsTitle}</h3>
      <p>${t.settingsHint}</p>
      <div class="modal-body">
        <div class="field">
          <label>${t.theme}</label>
          <div class="seg" id="theme-seg">
            <button data-theme-pick="light" class="${theme === "light" ? "active" : ""}">${t.themeLight}</button>
            <button data-theme-pick="dark" class="${theme === "dark" ? "active" : ""}">${t.themeDark}</button>
          </div>
        </div>
        <div class="field">
          <label>${t.language}</label>
          <div class="seg" id="lang-seg">
            <button data-lang-pick="zh" class="${lang === "zh" ? "active" : ""}">中文</button>
            <button data-lang-pick="en" class="${lang === "en" ? "active" : ""}">English</button>
          </div>
        </div>
        <div class="field"><label>${t.videoUrl}</label><input id="settings-mjpeg" value="${defaultMjpeg}" /></div>
        <div class="field"><label>${t.wsUrl}</label><input id="settings-ws" value="${defaultWs}" /></div>
      </div>
      <div class="modal-actions">
        <button class="btn-ghost" data-close="modal-settings">${t.cancel}</button>
        <button class="btn-primary" id="btn-save-settings">${t.save}</button>
      </div>
    </div>
  </div>

  <div class="modal-root" id="modal-estop">
    <div class="modal">
      <h3>${t.estopTitle}</h3>
      <p>${t.estopHint}</p>
      <div class="modal-body">
        <div class="estop-slide" id="estop-slide"><span>${t.estopSlide}</span><div class="estop-knob" id="estop-knob">›</div></div>
      </div>
      <div class="modal-actions">
        <button class="btn-ghost" data-close="modal-estop">${t.cancel}</button>
        <button class="btn-danger" id="btn-estop-now">${t.estopNow}</button>
      </div>
    </div>
  </div>

  <div class="modal-root" id="modal-action">
    <div class="modal">
      <h3 id="action-title">${t.actionTitle}</h3>
      <p id="action-desc">${t.actionHint}</p>
      <div class="modal-body">
        <div class="tele-item"><b>ID</b><span id="action-id">—</span></div>
      </div>
      <div class="modal-actions">
        <button class="btn-ghost" data-close="modal-action">${t.cancel}</button>
        <button class="btn-primary" id="btn-action-run">${t.run}</button>
      </div>
    </div>
  </div>`;

  wire();
  renderGroups();
  renderMotions();
  renderPhrases();
  renderStatus();
  setView("control");
}

function $(id: string) {
  return document.getElementById(id)!;
}

function openModal(id: string) { $(id).classList.add("open"); }
function closeModal(id: string) {
  $(id).classList.remove("open");
  if (id === "modal-estop") $("estop-knob").style.left = "3px";
}

function setView(view: ViewId) {
  document.querySelectorAll<HTMLElement>(".view").forEach((el) => el.classList.toggle("active", el.id === `view-${view}`));
  document.querySelectorAll<HTMLButtonElement>("[data-view]").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === view);
  });
}

function renderStatus() {
  const chip = $("live-chip");
  chip.classList.toggle("on", status.connected);
  $("live-text").textContent = status.connected ? t.online : t.offline;
  const map: Record<string, string> = {
    "m-dialog": status.dialog,
    "m-motion": status.motion,
    "m-emotion": status.emotion,
    "m-camera": status.camera,
    "m-link": status.connected ? t.online : t.offline,
    "c-dialog": status.dialog,
    "c-emotion": status.emotion,
    "c-motion": status.motion,
    "c-link": status.connected ? t.online : t.offline,
    "l-link": status.connected ? t.online : t.offline,
    "l-dialog": status.dialog,
    "l-motion": status.motion,
    "l-emotion": status.emotion,
    "l-camera": status.camera,
  };
  for (const [id, v] of Object.entries(map)) {
    const el = document.getElementById(id);
    if (el) el.textContent = v;
  }
}

function appendLog(line: string) {
  const logEl = $("log");
  logEl.querySelector(".log-empty")?.remove();
  const row = document.createElement("div");
  row.className = "row";
  if (line.startsWith(">>")) row.classList.add("out");
  else if (line.startsWith("<<") || line.startsWith("connected")) row.classList.add("in");
  row.textContent = line;
  logEl.prepend(row);
  while (logEl.childElementCount > 250) logEl.lastElementChild?.remove();
}

function pushChatBubble(role: "user" | "bot", text: string) {
  const thread = $("chat-thread");
  thread.querySelector(".chat-empty")?.remove();
  const bubble = document.createElement("div");
  bubble.className = `bubble ${role}`;
  bubble.textContent = text;
  thread.appendChild(bubble);
  thread.scrollTop = thread.scrollHeight;
}

function renderMotions() {
  const host = $("actions");
  host.innerHTML = "";
  const q = motionQuery.trim().toLowerCase();
  let shown = 0;
  for (const action of ACTIONS) {
    const g = guessGroup(action.id);
    if (motionFilter !== "all" && g !== motionFilter) continue;
    const label = actionLabel(action);
    if (q && !`${label}${action.id}`.toLowerCase().includes(q)) continue;
    const btn = document.createElement("button");
    btn.className = "motion-card";
    btn.innerHTML = `<strong>${label}</strong><span>${action.id}</span>`;
    btn.addEventListener("click", () => {
      pendingAction = action;
      $("action-title").textContent = label;
      $("action-desc").textContent = t.actionHint;
      $("action-id").textContent = action.id;
      openModal("modal-action");
    });
    host.appendChild(btn);
    shown += 1;
  }
  if (shown === 0) {
    const empty = document.createElement("div");
    empty.className = "motion-empty";
    empty.textContent = ACTIONS.length === 0
      ? (lang === "zh" ? "动作表未加载" : "Action list missing")
      : (lang === "zh" ? "没有匹配的动作" : "No matching motions");
    host.appendChild(empty);
  }
  const count = document.getElementById("motion-count");
  if (count) count.textContent = `${shown} / ${ACTIONS.length} ${t.motionCount}`;
}

function renderGroups() {
  const host = $("motion-groups");
  host.innerHTML = "";
  for (const g of groupKeys()) {
    const chip = document.createElement("button");
    chip.className = `chip${motionFilter === g.id ? " active" : ""}`;
    chip.textContent = g.label;
    chip.addEventListener("click", () => {
      motionFilter = g.id;
      renderGroups();
      renderMotions();
    });
    host.appendChild(chip);
  }
}

function renderPhrases() {
  const host = $("phrases");
  host.innerHTML = "";
  const phrases = lang === "zh"
    ? ["你好小栖", "向前走两步", "挥挥手", "坐下", "复位"]
    : ["Hello Xiaoqi", "Walk forward", "Wave", "Sit down", "Home"];
  for (const text of phrases) {
    const btn = document.createElement("button");
    btn.textContent = text;
    btn.addEventListener("click", () => {
      pushChatBubble("user", text);
      bridge.injectText(text, true);
    });
    host.appendChild(btn);
  }
}

function wire() {
  const mjpegInput = $("mjpeg") as HTMLInputElement;
  const urlInput = $("url") as HTMLInputElement;
  const boardIpInput = $("board-ip") as HTMLInputElement;
  const connectPreview = $("connect-preview");
  const videoHint = $("video-hint");

  function refreshEndpointsFromIp(raw: string) {
    const ep = endpointsFromHost(normalizeBoardHost(raw));
    boardHost = ep.host;
    defaultWs = ep.ws;
    defaultMjpeg = ep.mjpeg;
    urlInput.value = ep.ws;
    mjpegInput.value = ep.mjpeg;
    connectPreview.textContent = `${t.autoEndpoints}：${ep.ws} · http://${ep.host}:8081`;
    videoHint.textContent = ep.mjpeg;
    return ep;
  }

  boardIpInput.addEventListener("input", () => refreshEndpointsFromIp(boardIpInput.value));

  document.querySelectorAll<HTMLElement>("[data-view]").forEach((el) => {
    el.addEventListener("click", () => setView(el.dataset.view as ViewId));
  });
  document.querySelectorAll<HTMLElement>("[data-close]").forEach((el) => {
    el.addEventListener("click", () => closeModal(el.dataset.close!));
  });
  document.querySelectorAll<HTMLElement>(".modal-root").forEach((root) => {
    root.addEventListener("click", (ev) => {
      if (ev.target === root) closeModal(root.id);
    });
  });

  $("btn-lang").addEventListener("click", () => {
    lang = lang === "zh" ? "en" : "zh";
    t = dictionaries[lang];
    localStorage.setItem("xiaoqi.lang", lang);
    paint();
  });
  $("btn-theme").addEventListener("click", () => {
    theme = theme === "light" ? "dark" : "light";
    localStorage.setItem("xiaoqi.theme", theme);
    paint();
  });

  $("btn-connect-open").addEventListener("click", () => openModal("modal-connect"));
  $("btn-settings-open").addEventListener("click", () => {
    ($("settings-mjpeg") as HTMLInputElement).value = mjpegInput.value;
    ($("settings-ws") as HTMLInputElement).value = urlInput.value;
    openModal("modal-settings");
  });
  $("btn-estop-open").addEventListener("click", () => openModal("modal-estop"));

  document.querySelectorAll<HTMLButtonElement>("[data-theme-pick]").forEach((btn) => {
    btn.addEventListener("click", () => {
      theme = btn.dataset.themePick as Theme;
      localStorage.setItem("xiaoqi.theme", theme);
      applyChrome();
      document.querySelectorAll("[data-theme-pick]").forEach((b) => b.classList.toggle("active", (b as HTMLElement).dataset.themePick === theme));
      $("btn-theme").textContent = theme === "light" ? t.themeDark : t.themeLight;
    });
  });
  document.querySelectorAll<HTMLButtonElement>("[data-lang-pick]").forEach((btn) => {
    btn.addEventListener("click", () => {
      lang = normalizeLang(btn.dataset.langPick);
      t = dictionaries[lang];
      localStorage.setItem("xiaoqi.lang", lang);
      paint();
      openModal("modal-settings");
    });
  });

  $("btn-connect").addEventListener("click", () => {
    const ep = refreshEndpointsFromIp(boardIpInput.value);
    bridge.connect(ep.ws);
    localStorage.setItem("xiaoqi.host", ep.host);
    localStorage.setItem("xiaoqi.ws", ep.ws);
    localStorage.setItem("xiaoqi.mjpeg", ep.mjpeg);
    closeModal("modal-connect");
    setView("control");
  });
  boardIpInput.addEventListener("keydown", (ev) => {
    if ((ev as KeyboardEvent).key === "Enter") ($("btn-connect") as HTMLButtonElement).click();
  });
  $("btn-disconnect").addEventListener("click", () => {
    bridge.disconnect();
    closeModal("modal-connect");
  });
  $("btn-save-settings").addEventListener("click", () => {
    const ws = ($("settings-ws") as HTMLInputElement).value.trim();
    const mjpeg = ($("settings-mjpeg") as HTMLInputElement).value.trim();
    const host = normalizeBoardHost(ws || boardIpInput.value);
    boardHost = host;
    boardIpInput.value = host;
    urlInput.value = ws || endpointsFromHost(host).ws;
    mjpegInput.value = mjpeg || endpointsFromHost(host).mjpeg;
    videoHint.textContent = mjpegInput.value;
    localStorage.setItem("xiaoqi.host", host);
    localStorage.setItem("xiaoqi.mjpeg", mjpegInput.value);
    localStorage.setItem("xiaoqi.ws", urlInput.value);
    localStorage.setItem("xiaoqi.theme", theme);
    localStorage.setItem("xiaoqi.lang", lang);
    closeModal("modal-settings");
    paint();
  });
  $("btn-estop-now").addEventListener("click", () => {
    bridge.callStop();
    closeModal("modal-estop");
  });
  $("btn-action-run").addEventListener("click", () => {
    if (pendingAction) bridge.sendAction(pendingAction);
    closeModal("modal-action");
  });
  $("btn-clear-log").addEventListener("click", () => { $("log").innerHTML = ""; });

  $("video-start").addEventListener("click", () => {
    bridge.setCameraEnabled(true);
    ($("video") as HTMLImageElement).src = mjpegInput.value.trim() + `?t=${Date.now()}`;
    $("video-frame").classList.add("has-feed");
  });
  $("video-stop").addEventListener("click", () => {
    bridge.setCameraEnabled(false);
    ($("video") as HTMLImageElement).removeAttribute("src");
    $("video-frame").classList.remove("has-feed");
  });
  $("cam-on").addEventListener("click", () => bridge.setCameraEnabled(true));
  $("cam-off").addEventListener("click", () => bridge.setCameraEnabled(false));
  $("listen").addEventListener("click", () => bridge.startListen());
  $("listen-2").addEventListener("click", () => bridge.startListen());
  $("interrupt").addEventListener("click", () => bridge.interrupt());
  $("interrupt-2").addEventListener("click", () => bridge.interrupt());
  const sendChat = (text: string) => {
    const value = text.trim();
    if (!value) return;
    pushChatBubble("user", value);
    bridge.injectText(value, true);
  };
  $("send").addEventListener("click", () => {
    const input = $("chat") as HTMLInputElement;
    sendChat(input.value);
    input.value = "";
  });
  $("chat").addEventListener("keydown", (ev) => {
    if ((ev as KeyboardEvent).key === "Enter") ($("send") as HTMLButtonElement).click();
  });
  $("motion-search").addEventListener("input", (ev) => {
    motionQuery = (ev.target as HTMLInputElement).value;
    renderMotions();
  });

  const slide = $("estop-slide");
  const knob = $("estop-knob");
  let dragging = false;
  let startX = 0;
  let startLeft = 0;
  const maxSlide = () => slide.clientWidth - knob.clientWidth - 6;
  knob.addEventListener("pointerdown", (ev) => {
    dragging = true;
    startX = ev.clientX;
    startLeft = knob.offsetLeft;
    knob.setPointerCapture(ev.pointerId);
  });
  knob.addEventListener("pointermove", (ev) => {
    if (!dragging) return;
    const next = Math.min(maxSlide(), Math.max(3, startLeft + (ev.clientX - startX)));
    knob.style.left = `${next}px`;
    if (next >= maxSlide() - 2) {
      bridge.callStop();
      closeModal("modal-estop");
    }
  });
  knob.addEventListener("pointerup", () => {
    dragging = false;
    if (knob.offsetLeft < maxSlide() - 2) knob.style.left = "3px";
  });
}

bridge.onLog = appendLog;
bridge.onStatus = (p) => {
  Object.assign(status, p);
  renderStatus();
};

paint();
setTimeout(() => openModal("modal-connect"), 280);

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => undefined);
  });
}
