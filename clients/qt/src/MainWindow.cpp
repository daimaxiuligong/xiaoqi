#include "MainWindow.h"

#include <QFile>
#include <QFrame>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QLineEdit>
#include <QNetworkAccessManager>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QScrollArea>
#include <QSizePolicy>
#include <QTimer>
#include <QUrl>
#include <QVBoxLayout>
#include <QWidget>
#include <QDateTime>

namespace {

QString appStyle() {
  return QStringLiteral(R"(
    QMainWindow, QWidget#centralRoot {
      background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                  stop:0 #eef6f2, stop:0.45 #e4ebe4, stop:1 #f3efe6);
      color: #12231f;
      font-family: "Segoe UI", "Microsoft YaHei UI", "Noto Sans SC", sans-serif;
      font-size: 13px;
    }
    QLabel#brandTitle {
      color: #12231f;
      font-size: 36px;
      font-weight: 700;
      letter-spacing: 8px;
      font-family: "Microsoft YaHei UI", "Segoe UI", serif;
    }
    QLabel#brandSub {
      color: #3d524c;
      font-size: 13px;
      font-weight: 500;
    }
    QLabel#liveTag {
      background: rgba(13, 115, 119, 0.12);
      color: #095456;
      border-radius: 14px;
      padding: 4px 12px;
      font-size: 11px;
      font-weight: 600;
    }
    QLabel.sectionTitle {
      color: #3d524c;
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 2px;
    }
    QFrame.panel, QFrame.statusChip {
      background: rgba(255, 252, 248, 0.78);
      border: 1px solid rgba(18, 35, 31, 0.08);
      border-radius: 16px;
    }
    QLabel.chipKey {
      color: #3d524c;
      font-size: 10px;
      font-weight: 600;
      letter-spacing: 1px;
    }
    QLabel.chipVal {
      color: #12231f;
      font-size: 14px;
      font-weight: 650;
    }
    QLineEdit {
      background: rgba(255, 255, 255, 0.82);
      border: 1px solid rgba(18, 35, 31, 0.1);
      border-radius: 12px;
      padding: 9px 12px;
      selection-background-color: #0d7377;
      selection-color: white;
    }
    QLineEdit:focus {
      border: 1px solid rgba(13, 115, 119, 0.5);
      background: #ffffff;
    }
    QPushButton {
      background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                  stop:0 #12929a, stop:1 #0d7377);
      color: white;
      border: none;
      border-radius: 12px;
      padding: 9px 14px;
      font-weight: 600;
      min-height: 18px;
    }
    QPushButton:hover { background: #0f858c; }
    QPushButton:pressed { background: #095456; }
    QPushButton.ghost {
      background: rgba(255, 255, 255, 0.55);
      color: #12231f;
      border: 1px solid rgba(18, 35, 31, 0.1);
    }
    QPushButton.ghost:hover { background: #ffffff; }
    QPushButton.danger {
      background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                  stop:0 #f43f5e, stop:1 #e11d48);
    }
    QPushButton.danger:hover { background: #be123c; }
    QPushButton.actionBtn {
      background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                  stop:0 #1d3430, stop:1 #152824);
      padding: 14px 8px;
    }
    QPushButton.actionBtn:hover {
      background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                  stop:0 #274740, stop:1 #1a322d);
    }
    QLabel#videoFrame {
      background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                  stop:0 #0b1c19, stop:0.55 #16332d, stop:1 #0f241f);
      color: rgba(238, 244, 241, 0.75);
      border-radius: 14px;
      font-size: 14px;
      font-weight: 500;
    }
    QPlainTextEdit#logView {
      background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                  stop:0 #10221e, stop:1 #0b1714);
      color: #d7e4df;
      border: 1px solid rgba(18, 35, 31, 0.08);
      border-radius: 16px;
      padding: 10px;
      font-family: Consolas, "Cascadia Mono", monospace;
      font-size: 12px;
      selection-background-color: #0d7377;
    }
    QScrollArea {
      background: transparent;
      border: none;
    }
    QLabel.hint {
      color: #3d524c;
      font-size: 11px;
    }
  )");
}

QFrame *makeStatusChip(const QString &key, QLabel **valueOut, QWidget *parent) {
  auto *chip = new QFrame(parent);
  chip->setObjectName(QStringLiteral("statusChip"));
  chip->setProperty("class", "statusChip");
  chip->setStyleSheet(QStringLiteral(
      "QFrame { background: rgba(255,252,248,0.78); border: 1px solid rgba(18,35,31,0.08); border-radius: 16px; }"));
  auto *lay = new QVBoxLayout(chip);
  lay->setContentsMargins(12, 10, 12, 10);
  lay->setSpacing(2);
  auto *k = new QLabel(key, chip);
  k->setProperty("class", "chipKey");
  k->setStyleSheet(QStringLiteral("color:#3d524c;font-size:10px;font-weight:600;letter-spacing:1px;"));
  auto *v = new QLabel(QStringLiteral("—"), chip);
  v->setProperty("class", "chipVal");
  v->setStyleSheet(QStringLiteral("color:#12231f;font-size:14px;font-weight:650;"));
  v->setWordWrap(true);
  lay->addWidget(k);
  lay->addWidget(v);
  *valueOut = v;
  return chip;
}

QPushButton *makeGhost(const QString &text, QWidget *parent) {
  auto *btn = new QPushButton(text, parent);
  btn->setProperty("class", "ghost");
  btn->setStyleSheet(QStringLiteral(
      "QPushButton { background: rgba(255,255,255,0.55); color:#12231f; border:1px solid rgba(18,35,31,0.1); border-radius:12px; padding:9px 14px; font-weight:600; }"
      "QPushButton:hover { background:#ffffff; }"));
  return btn;
}

}  // namespace

MainWindow::MainWindow(QWidget *parent) : QMainWindow(parent) {
  setWindowTitle(QStringLiteral("小栖 · 家庭伙伴"));
  resize(1040, 820);
  setStyleSheet(appStyle());
  net_ = new QNetworkAccessManager(this);

  auto *central = new QWidget(this);
  central->setObjectName(QStringLiteral("centralRoot"));
  setCentralWidget(central);
  auto *root = new QVBoxLayout(central);
  root->setContentsMargins(22, 18, 22, 18);
  root->setSpacing(12);

  // 品牌头
  auto *brandTitle = new QLabel(QStringLiteral("小栖"), this);
  brandTitle->setObjectName(QStringLiteral("brandTitle"));
  auto *brandSub = new QLabel(QStringLiteral("安静待在桌边的家庭伙伴。可对话、可动作、可看见你这边的世界。"), this);
  brandSub->setObjectName(QStringLiteral("brandSub"));
  brandSub->setWordWrap(true);
  liveTag_ = new QLabel(QStringLiteral("●  尚未连接"), this);
  liveTag_->setObjectName(QStringLiteral("liveTag"));
  liveTag_->setSizePolicy(QSizePolicy::Maximum, QSizePolicy::Preferred);
  root->addWidget(brandTitle);
  root->addWidget(brandSub);
  root->addWidget(liveTag_);

  // 工具条
  auto *row = new QHBoxLayout();
  row->setSpacing(8);
  urlEdit_ = new QLineEdit(QStringLiteral("ws://127.0.0.1:9090"), this);
  auto *connectBtn = new QPushButton(QStringLiteral("连接"), this);
  auto *listenBtn = makeGhost(QStringLiteral("听我说"), this);
  auto *interruptBtn = makeGhost(QStringLiteral("打断"), this);
  auto *stopBtn = new QPushButton(QStringLiteral("急停"), this);
  stopBtn->setProperty("class", "danger");
  stopBtn->setStyleSheet(QStringLiteral(
      "QPushButton { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #f43f5e, stop:1 #e11d48); color:white; border:none; border-radius:12px; padding:9px 14px; font-weight:600; }"
      "QPushButton:hover { background:#be123c; }"));
  row->addWidget(urlEdit_, 1);
  row->addWidget(connectBtn);
  row->addWidget(listenBtn);
  row->addWidget(interruptBtn);
  row->addWidget(stopBtn);
  root->addLayout(row);

  // 状态芯片
  auto *statusRow = new QHBoxLayout();
  statusRow->setSpacing(8);
  statusRow->addWidget(makeStatusChip(QStringLiteral("对话"), &stDialog_, this), 1);
  statusRow->addWidget(makeStatusChip(QStringLiteral("动作"), &stMotion_, this), 1);
  statusRow->addWidget(makeStatusChip(QStringLiteral("情绪"), &stEmotion_, this), 1);
  statusRow->addWidget(makeStatusChip(QStringLiteral("视频"), &stCamera_, this), 1);
  root->addLayout(statusRow);

  // 视频面板
  auto *videoPanel = new QFrame(this);
  videoPanel->setObjectName(QStringLiteral("panel"));
  videoPanel->setStyleSheet(QStringLiteral(
      "QFrame#panel { background: rgba(255,252,248,0.78); border:1px solid rgba(18,35,31,0.08); border-radius:16px; }"));
  auto *videoLay = new QVBoxLayout(videoPanel);
  videoLay->setContentsMargins(14, 12, 14, 12);
  videoLay->setSpacing(8);
  auto *visionTitle = new QLabel(QStringLiteral("视野"), videoPanel);
  visionTitle->setProperty("class", "sectionTitle");
  visionTitle->setStyleSheet(QStringLiteral("color:#3d524c;font-size:11px;font-weight:700;letter-spacing:2px;"));

  auto *videoRow = new QHBoxLayout();
  videoRow->setSpacing(8);
  mjpegEdit_ = new QLineEdit(QStringLiteral("http://127.0.0.1:8081"), this);
  auto *videoStart = new QPushButton(QStringLiteral("打开视频"), this);
  auto *videoStop = makeGhost(QStringLiteral("关闭画面"), this);
  auto *camOn = makeGhost(QStringLiteral("开启推流"), this);
  auto *camOff = makeGhost(QStringLiteral("暂停推流"), this);
  videoRow->addWidget(mjpegEdit_, 1);
  videoRow->addWidget(videoStart);
  videoRow->addWidget(videoStop);
  videoRow->addWidget(camOn);
  videoRow->addWidget(camOff);

  videoLabel_ = new QLabel(this);
  videoLabel_->setObjectName(QStringLiteral("videoFrame"));
  videoLabel_->setMinimumHeight(260);
  videoLabel_->setAlignment(Qt::AlignCenter);
  videoLabel_->setText(QStringLiteral("小栖\n等待画面"));

  auto *videoHint = new QLabel(QStringLiteral("优先 HTTP 快照轮询；仅开放 9090 时自动用 rosbridge 压缩图兜底。"), this);
  videoHint->setProperty("class", "hint");
  videoHint->setStyleSheet(QStringLiteral("color:#3d524c;font-size:11px;"));

  videoLay->addWidget(visionTitle);
  videoLay->addLayout(videoRow);
  videoLay->addWidget(videoLabel_);
  videoLay->addWidget(videoHint);
  root->addWidget(videoPanel);

  // 对话
  auto *chatPanel = new QFrame(this);
  chatPanel->setObjectName(QStringLiteral("chatPanel"));
  chatPanel->setStyleSheet(QStringLiteral(
      "QFrame#chatPanel { background: rgba(255,252,248,0.78); border:1px solid rgba(18,35,31,0.08); border-radius:16px; }"));
  auto *chatLay = new QVBoxLayout(chatPanel);
  chatLay->setContentsMargins(14, 12, 14, 12);
  chatLay->setSpacing(8);
  auto *chatTitle = new QLabel(QStringLiteral("对话"), chatPanel);
  chatTitle->setStyleSheet(QStringLiteral("color:#3d524c;font-size:11px;font-weight:700;letter-spacing:2px;"));
  auto *chatRow = new QHBoxLayout();
  chatRow->setSpacing(8);
  chatEdit_ = new QLineEdit(this);
  chatEdit_->setPlaceholderText(QStringLiteral("跟小栖说点什么…"));
  auto *sendBtn = new QPushButton(QStringLiteral("发送"), this);
  chatRow->addWidget(chatEdit_, 1);
  chatRow->addWidget(sendBtn);
  auto *chatHint = new QLabel(QStringLiteral("文字会走板上对话节点：可先做动作，再回复你。"), this);
  chatHint->setStyleSheet(QStringLiteral("color:#3d524c;font-size:11px;"));
  chatLay->addWidget(chatTitle);
  chatLay->addLayout(chatRow);
  chatLay->addWidget(chatHint);
  root->addWidget(chatPanel);

  // 动作
  auto *actionHead = new QHBoxLayout();
  auto *actionTitle = new QLabel(QStringLiteral("动作"), this);
  actionTitle->setStyleSheet(QStringLiteral("color:#3d524c;font-size:11px;font-weight:700;letter-spacing:2px;"));
  auto *actionHint = new QLabel(QStringLiteral("点一下，让身体先动起来"), this);
  actionHint->setStyleSheet(QStringLiteral("color:#3d524c;font-size:11px;"));
  actionHead->addWidget(actionTitle);
  actionHead->addStretch();
  actionHead->addWidget(actionHint);
  root->addLayout(actionHead);

  auto *scroll = new QScrollArea(this);
  scroll->setWidgetResizable(true);
  scroll->setFrameShape(QFrame::NoFrame);
  auto *gridHost = new QWidget(scroll);
  gridHost->setStyleSheet(QStringLiteral("background: transparent;"));
  auto *grid = new QGridLayout(gridHost);
  grid->setSpacing(8);
  buildActionButtons(grid);
  scroll->setWidget(gridHost);
  scroll->setMinimumHeight(170);
  root->addWidget(scroll);

  // 日志
  auto *logHead = new QHBoxLayout();
  auto *logTitle = new QLabel(QStringLiteral("日志"), this);
  logTitle->setStyleSheet(QStringLiteral("color:#3d524c;font-size:11px;font-weight:700;letter-spacing:2px;"));
  auto *logHint = new QLabel(QStringLiteral("联调与排障"), this);
  logHint->setStyleSheet(QStringLiteral("color:#3d524c;font-size:11px;"));
  logHead->addWidget(logTitle);
  logHead->addStretch();
  logHead->addWidget(logHint);
  root->addLayout(logHead);

  logView_ = new QPlainTextEdit(this);
  logView_->setObjectName(QStringLiteral("logView"));
  logView_->setReadOnly(true);
  root->addWidget(logView_, 1);

  httpVideoTimer_ = new QTimer(this);
  httpVideoTimer_->setInterval(120);
  connect(httpVideoTimer_, &QTimer::timeout, this, &MainWindow::refreshVideoFromHttp);

  connect(connectBtn, &QPushButton::clicked, this, [this]() {
    const QUrl ws(urlEdit_->text().trimmed());
    client_.connectTo(ws);
    mjpegEdit_->setText(QStringLiteral("http://%1:8081").arg(ws.host()));
  });
  connect(listenBtn, &QPushButton::clicked, &client_, &RosbridgeClient::startListen);
  connect(stopBtn, &QPushButton::clicked, &client_, &RosbridgeClient::callStop);
  connect(interruptBtn, &QPushButton::clicked, &client_, &RosbridgeClient::interrupt);
  connect(camOn, &QPushButton::clicked, this, [this]() { client_.setCameraEnabled(true); });
  connect(camOff, &QPushButton::clicked, this, [this]() { client_.setCameraEnabled(false); });
  connect(videoStart, &QPushButton::clicked, this, [this]() {
    client_.setCameraEnabled(true);
    httpVideoTimer_->start();
    refreshVideoFromHttp();
  });
  connect(videoStop, &QPushButton::clicked, this, [this]() {
    httpVideoTimer_->stop();
    client_.setCameraEnabled(false);
    videoLabel_->setText(QStringLiteral("小栖\n画面已关闭"));
    videoLabel_->setPixmap(QPixmap());
  });
  connect(sendBtn, &QPushButton::clicked, this, [this]() {
    const QString text = chatEdit_->text().trimmed();
    if (text.isEmpty()) return;
    client_.injectText(text, true);
    chatEdit_->clear();
  });
  connect(chatEdit_, &QLineEdit::returnPressed, sendBtn, &QPushButton::click);
  connect(&client_, &RosbridgeClient::logLine, this, &MainWindow::appendLog);
  connect(&client_, &RosbridgeClient::connectedChanged, this, [this](bool on) {
    if (!on && httpVideoTimer_->isActive()) {
      httpVideoTimer_->stop();
      client_.setCameraEnabled(false);
      videoLabel_->setText(QStringLiteral("小栖\n画面已关闭"));
      videoLabel_->setPixmap(QPixmap());
    }
    connected_ = on;
    renderStatus(on);
  });
  connect(&client_, &RosbridgeClient::topicMessage, this, [this](const QString &topic, const QJsonObject &msg) {
    const QString data = msg.value(QStringLiteral("data")).toString();
    if (topic.endsWith(QStringLiteral("dialog_state"))) dialog_ = data;
    else if (topic.endsWith(QStringLiteral("motion_status"))) motion_ = data;
    else if (topic.endsWith(QStringLiteral("emotion"))) emotion_ = data;
    else if (topic.endsWith(QStringLiteral("camera/status"))) camera_ = data;
    renderStatus(connected_);
  });
  connect(&client_, &RosbridgeClient::jpegFrame, this, [this](const QByteArray &jpeg) {
    if (httpVideoTimer_->isActive()) return;
    const qint64 now = QDateTime::currentMSecsSinceEpoch();
    if (now - lastFrameMs_ < 100) return;
    lastFrameMs_ = now;
    QPixmap pix;
    pix.loadFromData(jpeg, "JPG");
    if (!pix.isNull()) {
      videoLabel_->setPixmap(pix.scaled(videoLabel_->size(), Qt::KeepAspectRatio, Qt::SmoothTransformation));
    }
  });

  renderStatus(false);
}

void MainWindow::renderStatus(bool connected) {
  liveTag_->setText(connected ? QStringLiteral("●  在线陪伴中") : QStringLiteral("●  尚未连接"));
  liveTag_->setStyleSheet(connected
                              ? QStringLiteral("background: rgba(20,184,166,0.18); color:#095456; border-radius:14px; padding:4px 12px; font-size:11px; font-weight:600;")
                              : QStringLiteral("background: rgba(13,115,119,0.12); color:#095456; border-radius:14px; padding:4px 12px; font-size:11px; font-weight:600;"));
  stDialog_->setText(dialog_);
  stMotion_->setText(motion_);
  stEmotion_->setText(emotion_);
  stCamera_->setText(camera_);
}

QString MainWindow::cameraHttpBase() const {
  QString base = mjpegEdit_->text().trimmed();
  while (base.endsWith('/')) base.chop(1);
  return base;
}

void MainWindow::refreshVideoFromHttp() {
  const QUrl url(cameraHttpBase() + QStringLiteral("/snapshot.jpg"));
  QNetworkReply *reply = net_->get(QNetworkRequest(url));
  connect(reply, &QNetworkReply::finished, this, [this, reply]() {
    reply->deleteLater();
    if (reply->error() != QNetworkReply::NoError) {
      videoLabel_->setText(QStringLiteral("视频拉取失败: %1\n若是 1g 档请改 mem_profile:=full").arg(reply->errorString()));
      return;
    }
    const QByteArray bytes = reply->readAll();
    QPixmap pix;
    pix.loadFromData(bytes, "JPG");
    if (!pix.isNull()) {
      videoLabel_->setPixmap(pix.scaled(videoLabel_->size(), Qt::KeepAspectRatio, Qt::SmoothTransformation));
    }
  });
}

void MainWindow::appendLog(const QString &line) { logView_->appendPlainText(line); }

void MainWindow::buildActionButtons(QGridLayout *grid) {
  QJsonArray actions;
  const QStringList candidates = {
      QStringLiteral(":/actions.json"),
      QStringLiteral("../shared/actions.json"),
      QStringLiteral("../../shared/actions.json"),
      QStringLiteral("actions.json"),
  };
  for (const QString &path : candidates) {
    QFile f(path);
    if (f.open(QIODevice::ReadOnly)) {
      actions = QJsonDocument::fromJson(f.readAll()).object().value(QStringLiteral("actions")).toArray();
      if (!actions.isEmpty()) break;
    }
  }

  int i = 0;
  for (const QJsonValue &v : actions) {
    const QJsonObject o = v.toObject();
    const QString id = o.value(QStringLiteral("id")).toString();
    const QString label = o.value(QStringLiteral("label")).toString(id);
    const QJsonObject d = o.value(QStringLiteral("defaults")).toObject();
    auto *btn = new QPushButton(label, this);
    btn->setToolTip(id);
    btn->setProperty("class", "actionBtn");
    btn->setStyleSheet(QStringLiteral(
        "QPushButton { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1d3430, stop:1 #152824); color:white; border:none; border-radius:12px; padding:14px 8px; font-weight:600; }"
        "QPushButton:hover { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #274740, stop:1 #1a322d); }"));
    connect(btn, &QPushButton::clicked, this, [this, id, d]() {
      client_.sendPerformMotion(
          id,
          d.value(QStringLiteral("steps")).toInt(3),
          d.value(QStringLiteral("speed")).toInt(700),
          d.value(QStringLiteral("direction")).toInt(1),
          d.value(QStringLiteral("amount")).toInt(30),
          d.value(QStringLiteral("arm_swing")).toInt(50));
    });
    grid->addWidget(btn, i / 4, i % 4);
    ++i;
  }
}
