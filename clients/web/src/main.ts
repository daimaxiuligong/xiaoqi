/**
 * 小栖 Web 控制台
 * ----------------
 * WebSocket → rosbridge(:9090) 控制动作/对话
 * HTTP MJPEG → camera_node(:8081) 实时视频预览
 */
import actionsJson from "../../shared/actions.json";
import "./style.css";

type ActionDef = {
  id: string;
  label: string;
  defaults: Record<string, number>;
};

type Status = { dialog: string; motion: string; emotion: string; camera: string; connected: boolean };

class Bridge {
  private ws: WebSocket | null = null;
  private id = 0;
  onLog: (line: string) => void = () => undefined;
  onStatus: (s: Partial<Status>) => void = () => undefined;
  onFrameJpeg: (bytes: Uint8Array) => void = () => undefined;

  connect(url: string) {
    this.ws?.close();
    this.ws = new WebSocket(url);
    this.ws.onopen = () => {
      this.onStatus({ connected: true });
      this.onLog(`connected ${url}`);
      this.subscribe("/xiaoqi/dialog_state");
      this.subscribe("/xiaoqi/motion_status");
      this.subscribe("/xiaoqi/emotion");
      this.subscribe("/xiaoqi/camera/status");
    };
    this.ws.onclose = () => {
      this.onStatus({ connected: false });
      this.onLog("disconnected");
    };
    this.ws.onerror = () => this.onLog("socket error");
    this.ws.onmessage = (ev) => this.handleMessage(String(ev.data));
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
      if (msg.op === "service_response" && String(msg.id || "").startsWith("cam-")) {
        const message = String(msg.values?.message || "");
        const failed = msg.result === false || msg.values?.ok === false;
        if (failed) {
          this.onLog(
            `${message || "摄像头未开启"}。若当前是 1g 档，请用 mem_profile:=full 或 use_camera:=true`,
          );
          return;
        }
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
    if (!(obj as { op?: string }).op || (obj as { action?: string }).action?.includes("image")) {
      /* skip */
    }
    const op = (obj as { op?: string }).op;
    if (op !== "subscribe") this.onLog(`>> ${payload.slice(0, 240)}`);
  }

  subscribe(topic: string, type = "std_msgs/msg/String") {
    this.send({ op: "subscribe", topic, type });
  }

  callStop() {
    this.send({
      op: "call_service",
      id: `stop-${++this.id}`,
      service: "/xiaoqi/stop_motion",
      type: "std_srvs/srv/Trigger",
      args: {},
    });
  }

  startListen() {
    this.send({
      op: "call_service",
      id: `listen-${++this.id}`,
      service: "/xiaoqi/start_listen",
      type: "xiaoqi_msgs/srv/StartListen",
      args: {},
    });
  }

  interrupt() {
    this.send({
      op: "call_service",
      id: `int-${++this.id}`,
      service: "/xiaoqi/interrupt",
      type: "std_srvs/srv/Trigger",
      args: {},
    });
  }

  injectText(text: string, speak = true) {
    this.send({
      op: "call_service",
      id: `inj-${++this.id}`,
      service: "/xiaoqi/inject_text",
      type: "xiaoqi_msgs/srv/InjectText",
      args: { text, speak },
    });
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

function hostFromWs(wsUrl: string): string {
  try {
    const u = new URL(wsUrl);
    return u.hostname || "127.0.0.1";
  } catch {
    return "127.0.0.1";
  }
}

const status: Status = { dialog: "—", motion: "—", emotion: "—", camera: "—", connected: false };

const app = document.querySelector<HTMLDivElement>("#app")!;
app.innerHTML = `
  <header class="hero">
    <h1 class="hero-brand">小栖</h1>
    <p class="hero-sub">安静待在桌边的家庭伙伴。可对话、可动作、可看见你这边的世界。</p>
    <div class="hero-tag"><span class="dot" id="live-dot"></span><span id="live-text">尚未连接</span></div>
  </header>

  <section class="toolbar">
    <input id="url" value="ws://127.0.0.1:9090" aria-label="rosbridge 地址" />
    <button id="connect">连接</button>
    <button id="listen" class="ghost">听我说</button>
    <button id="interrupt" class="ghost">打断</button>
    <button id="stop" class="danger">急停</button>
  </section>

  <section class="status-board" aria-label="运行状态">
    <div class="status-chip"><span class="k">对话</span><span class="v" id="st-dialog">—</span></div>
    <div class="status-chip"><span class="k">动作</span><span class="v" id="st-motion">—</span></div>
    <div class="status-chip"><span class="k">情绪</span><span class="v" id="st-emotion">—</span></div>
    <div class="status-chip"><span class="k">视频</span><span class="v" id="st-camera">—</span></div>
  </section>

  <section class="stage">
    <div class="panel">
      <p class="panel-title">视野</p>
      <div class="video-toolbar toolbar">
        <input id="mjpeg" value="http://127.0.0.1:8081/stream.mjpg" aria-label="视频流地址" />
        <button id="video-start">打开视频</button>
        <button id="video-stop" class="ghost">关闭画面</button>
        <button id="cam-on" class="ghost">开启推流</button>
        <button id="cam-off" class="ghost">暂停推流</button>
      </div>
      <div class="video-frame" id="video-frame">
        <div class="video-empty"><strong>小栖</strong><span>等待画面</span></div>
        <img id="video" alt="小栖视频预览" />
      </div>
      <p class="hint">打开视频才会让板子开始采集，画面走 MJPEG（8081），不经 rosbridge 传图。</p>
    </div>
    <div class="panel chat-box">
      <p class="panel-title">对话</p>
      <div class="row">
        <input id="chat" placeholder="跟小栖说点什么…" aria-label="对话输入" />
        <button id="send">发送</button>
      </div>
      <p class="hint">文字会走板上对话节点：可先做动作，再回复你。</p>
    </div>
  </section>

  <div class="section-head">
    <h2>动作</h2>
    <span>点一下，让身体先动起来</span>
  </div>
  <section id="actions" class="grid"></section>

  <div class="section-head">
    <h2>日志</h2>
    <span>联调与排障</span>
  </div>
  <div class="log-wrap"><pre id="log"></pre></div>
`;

const bridge = new Bridge();
const logEl = document.querySelector<HTMLPreElement>("#log")!;
const videoEl = document.querySelector<HTMLImageElement>("#video")!;
const videoFrame = document.querySelector<HTMLElement>("#video-frame")!;
const mjpegInput = document.querySelector<HTMLInputElement>("#mjpeg")!;
const liveDot = document.querySelector<HTMLElement>("#live-dot")!;
const liveText = document.querySelector<HTMLElement>("#live-text")!;
let lastFrameAt = 0;

function renderStatus() {
  liveDot.classList.toggle("on", status.connected);
  liveText.textContent = status.connected ? "在线陪伴中" : "尚未连接";
  (document.querySelector("#st-dialog") as HTMLElement).textContent = status.dialog;
  (document.querySelector("#st-motion") as HTMLElement).textContent = status.motion;
  (document.querySelector("#st-emotion") as HTMLElement).textContent = status.emotion;
  (document.querySelector("#st-camera") as HTMLElement).textContent = status.camera;
}

function markVideoFeed(on: boolean) {
  videoFrame.classList.toggle("has-feed", on);
}

bridge.onLog = (line) => {
  logEl.textContent = `${line}\n` + logEl.textContent;
};
bridge.onStatus = (partial) => {
  Object.assign(status, partial);
  renderStatus();
};
bridge.onFrameJpeg = (bytes) => {
  // 节流：最多约 8fps 刷新，避免打爆浏览器
  const now = performance.now();
  if (now - lastFrameAt < 120) return;
  lastFrameAt = now;
  // 若已用 MJPEG 且画面正常，可跳过；这里作为后备始终可更新
  if (videoEl.dataset.source === "mjpeg" && videoEl.complete && videoEl.naturalWidth > 0) return;
  const blob = new Blob([bytes], { type: "image/jpeg" });
  const url = URL.createObjectURL(blob);
  const old = videoEl.src;
  videoEl.dataset.source = "rosbridge";
  videoEl.src = url;
  markVideoFeed(true);
  if (old.startsWith("blob:")) URL.revokeObjectURL(old);
};

document.querySelector("#connect")!.addEventListener("click", () => {
  const url = (document.querySelector("#url") as HTMLInputElement).value.trim();
  bridge.connect(url);
  mjpegInput.value = `http://${hostFromWs(url)}:8081/stream.mjpg`;
});
document.querySelector("#stop")!.addEventListener("click", () => bridge.callStop());
document.querySelector("#listen")!.addEventListener("click", () => bridge.startListen());
document.querySelector("#interrupt")!.addEventListener("click", () => bridge.interrupt());
const sendChat = () => {
  const input = document.querySelector("#chat") as HTMLInputElement;
  const text = input.value.trim();
  if (!text) return;
  bridge.injectText(text, true);
  input.value = "";
};
document.querySelector("#send")!.addEventListener("click", sendChat);
document.querySelector("#chat")!.addEventListener("keydown", (ev) => {
  if ((ev as KeyboardEvent).key === "Enter") sendChat();
});
function stopPreview() {
  bridge.setCameraEnabled(false);
  videoEl.removeAttribute("src");
  videoEl.dataset.source = "";
  markVideoFeed(false);
}
document.querySelector("#video-start")!.addEventListener("click", () => {
  bridge.setCameraEnabled(true);
  videoEl.dataset.source = "mjpeg";
  videoEl.src = mjpegInput.value.trim() + `?t=${Date.now()}`;
  markVideoFeed(true);
});
document.querySelector("#video-stop")!.addEventListener("click", () => stopPreview());
document.querySelector("#cam-on")!.addEventListener("click", () => bridge.setCameraEnabled(true));
document.querySelector("#cam-off")!.addEventListener("click", () => bridge.setCameraEnabled(false));

const grid = document.querySelector("#actions")!;
for (const action of actionsJson.actions as ActionDef[]) {
  const btn = document.createElement("button");
  btn.textContent = action.label;
  btn.title = action.id;
  btn.addEventListener("click", () => bridge.sendAction(action));
  grid.appendChild(btn);
}
renderStatus();
