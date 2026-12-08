#include "MainWindow.h"

#include <QDateTime>
#include <QDialog>
#include <QDialogButtonBox>
#include <QFile>
#include <QFormLayout>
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
#include <QPixmap>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QScrollArea>
#include <QSettings>
#include <QSizePolicy>
#include <QSlider>
#include <QStackedWidget>
#include <QTimer>
#include <QUrl>
#include <QVBoxLayout>
#include <QWidget>

namespace {

QString guessGroup(const QString &id) {
  if (id == QLatin1String("hand_wave") || id == QLatin1String("hands_up") || id == QLatin1String("hands_down") ||
      id == QLatin1String("windmill"))
    return QStringLiteral("手臂");
  if (id == QLatin1String("home") || id == QLatin1String("walk") || id == QLatin1String("turn") ||
      id == QLatin1String("jump") || id == QLatin1String("sit") || id == QLatin1String("bend") ||
      id == QLatin1String("updown") || id == QLatin1String("shake_leg"))
    return QStringLiteral("基础");
  return QStringLiteral("表现");
}

QFrame *makePanel(QWidget *parent) {
  auto *f = new QFrame(parent);
  f->setObjectName(QStringLiteral("panel"));
  f->setStyleSheet(QStringLiteral(
      "QFrame#panel { background:#141b1f; border:1px solid rgba(255,255,255,0.07); border-radius:12px; }"));
  return f;
}

QPushButton *ghost(const QString &text, QWidget *parent) {
  auto *b = new QPushButton(text, parent);
  b->setProperty("role", "ghost");
  b->setStyleSheet(QStringLiteral(
      "QPushButton { background:transparent; color:#f2f6f7; border:1px solid rgba(255,255,255,0.14);"
      " border-radius:7px; padding:8px 12px; font-weight:600; }"
      "QPushButton:hover { background:#1b2429; }"));
  return b;
}

QPushButton *primary(const QString &text, QWidget *parent) {
  auto *b = new QPushButton(text, parent);
  b->setStyleSheet(QStringLiteral(
      "QPushButton { background:#27c4b2; color:#06201c; border:none; border-radius:7px;"
      " padding:8px 14px; font-weight:700; }"
      "QPushButton:hover { background:#3ad4c2; }"));
  return b;
}

QLabel *monoLabel(const QString &text, QWidget *parent) {
  auto *l = new QLabel(text, parent);
  l->setStyleSheet(QStringLiteral(
      "color:#66767c; font-family:'Cascadia Mono','Consolas',monospace; font-size:10px; letter-spacing:1px;"));
  return l;
}

}  // namespace

QString MainWindow::appStyle() const {
  return QStringLiteral(R"(
    QMainWindow, QWidget#centralRoot {
      background: #07090b;
      color: #f2f6f7;
      font-family: "Bahnschrift", "Segoe UI", "Microsoft YaHei UI", sans-serif;
      font-size: 13px;
    }
    QLabel#brandName {
      color: #f2f6f7;
      font-size: 16px;
      font-weight: 700;
      letter-spacing: 2px;
    }
    QLabel#brandMeta {
      color: #66767c;
      font-family: "Cascadia Mono", "Consolas", monospace;
      font-size: 10px;
      letter-spacing: 1px;
    }
    QLabel#brandMark {
      background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #2ad4c0, stop:1 #178f84);
      color: #041512;
      border-radius: 8px;
      font-weight: 700;
      font-size: 14px;
      qproperty-alignment: AlignCenter;
    }
    QLabel#liveTag {
      background: #0d1215;
      color: #93a3a9;
      border: 1px solid rgba(255,255,255,0.14);
      border-radius: 7px;
      padding: 6px 10px;
      font-family: "Cascadia Mono", "Consolas", monospace;
      font-size: 11px;
      letter-spacing: 1px;
    }
    QPushButton.navBtn {
      background: transparent;
      color: #93a3a9;
      border: none;
      border-radius: 7px;
      padding: 8px 12px;
      font-weight: 600;
    }
    QPushButton.navBtn:hover { color: #f2f6f7; background: rgba(255,255,255,0.04); }
    QPushButton.navBtn[active="true"] {
      color: #f2f6f7;
      background: #1b2429;
      border: 1px solid rgba(255,255,255,0.14);
    }
    QLineEdit {
      background: #07090b;
      color: #f2f6f7;
      border: 1px solid rgba(255,255,255,0.14);
      border-radius: 7px;
      padding: 8px 10px;
      selection-background-color: #27c4b2;
      selection-color: #06201c;
    }
    QLineEdit:focus { border: 1px solid rgba(39,196,178,0.55); }
    QPlainTextEdit#logView {
      background: #050708;
      color: #9eb0b6;
      border: 1px solid rgba(255,255,255,0.07);
      border-radius: 8px;
      padding: 10px;
      font-family: "Cascadia Mono", "Consolas", monospace;
      font-size: 11px;
    }
    QScrollArea { background: transparent; border: none; }
  )");
}

MainWindow::MainWindow(QWidget *parent) : QMainWindow(parent) {
  setWindowTitle(QStringLiteral("小栖 · Companion Console"));
  resize(1280, 860);
  setStyleSheet(appStyle());
  net_ = new QNetworkAccessManager(this);

  QSettings settings(QStringLiteral("Xiaoqi"), QStringLiteral("Console"));
  const QString ws = settings.value(QStringLiteral("ws"), QStringLiteral("ws://127.0.0.1:9090")).toString();
  const QString mjpeg = settings.value(QStringLiteral("mjpeg"), QStringLiteral("http://127.0.0.1:8081")).toString();

  auto *central = new QWidget(this);
  central->setObjectName(QStringLiteral("centralRoot"));
  setCentralWidget(central);
  auto *root = new QVBoxLayout(central);
  root->setContentsMargins(0, 0, 0, 0);
  root->setSpacing(0);

  // Top bar
  auto *top = new QWidget(central);
  top->setStyleSheet(QStringLiteral(
      "background: rgba(7,9,11,0.92); border-bottom: 1px solid rgba(255,255,255,0.07);"));
  auto *topLay = new QHBoxLayout(top);
  topLay->setContentsMargins(14, 10, 14, 10);
  topLay->setSpacing(10);

  auto *mark = new QLabel(QStringLiteral("栖"), top);
  mark->setObjectName(QStringLiteral("brandMark"));
  mark->setFixedSize(34, 34);
  auto *brandCol = new QVBoxLayout();
  brandCol->setSpacing(0);
  auto *brandName = new QLabel(QStringLiteral("小栖"), top);
  brandName->setObjectName(QStringLiteral("brandName"));
  auto *brandMeta = new QLabel(QStringLiteral("COMPANION CONSOLE"), top);
  brandMeta->setObjectName(QStringLiteral("brandMeta"));
  brandCol->addWidget(brandName);
  brandCol->addWidget(brandMeta);
  topLay->addWidget(mark);
  topLay->addLayout(brandCol);

  const QStringList pages = {QStringLiteral("首页"), QStringLiteral("操控"), QStringLiteral("动作"),
                             QStringLiteral("对话"), QStringLiteral("诊断")};
  for (int i = 0; i < pages.size(); ++i) {
    auto *btn = new QPushButton(pages[i], top);
    btn->setProperty("class", "navBtn");
    btn->setProperty("active", i == 0 ? "true" : "false");
    btn->setStyleSheet(QStringLiteral(
        "QPushButton { background:transparent; color:#93a3a9; border:none; border-radius:7px; padding:8px 12px; font-weight:600; }"
        "QPushButton:hover { color:#f2f6f7; background: rgba(255,255,255,0.04); }"));
    connect(btn, &QPushButton::clicked, this, [this, i]() { setPage(i); });
    navButtons_.insert(QString::number(i), btn);
    topLay->addWidget(btn);
  }
  topLay->addStretch(1);

  liveTag_ = new QLabel(QStringLiteral("●  OFFLINE"), top);
  liveTag_->setObjectName(QStringLiteral("liveTag"));
  auto *connectOpen = ghost(QStringLiteral("连接"), top);
  auto *settingsOpen = ghost(QStringLiteral("设置"), top);
  auto *estopOpen = new QPushButton(QStringLiteral("急停"), top);
  estopOpen->setStyleSheet(QStringLiteral(
      "QPushButton { background: rgba(255,79,110,0.14); color:#ffb0bd; border:1px solid rgba(255,79,110,0.35);"
      " border-radius:7px; padding:8px 12px; font-weight:600; }"
      "QPushButton:hover { background: rgba(255,79,110,0.24); color:#fff; }"));
  topLay->addWidget(liveTag_);
  topLay->addWidget(connectOpen);
  topLay->addWidget(settingsOpen);
  topLay->addWidget(estopOpen);
  root->addWidget(top);

  stack_ = new QStackedWidget(central);
  root->addWidget(stack_, 1);

  urlEdit_ = new QLineEdit(ws);
  mjpegEdit_ = new QLineEdit(mjpeg);

  // —— Page 0 Home ——
  auto *home = new QWidget;
  auto *homeLay = new QVBoxLayout(home);
  homeLay->setContentsMargins(24, 36, 24, 24);
  homeLay->addStretch(1);
  auto *homeCard = makePanel(home);
  homeCard->setMaximumWidth(560);
  auto *hc = new QVBoxLayout(homeCard);
  hc->setContentsMargins(22, 22, 22, 18);
  hc->setSpacing(8);
  hc->addWidget(monoLabel(QStringLiteral("XIAOQI FAMILY ROBOT"), homeCard));
  auto *homeTitle = new QLabel(QStringLiteral("小栖"), homeCard);
  homeTitle->setStyleSheet(QStringLiteral("font-size:42px; font-weight:700; letter-spacing:8px;"));
  auto *homeDesc = new QLabel(
      QStringLiteral("参考 Unitree Go / Spot：先连接，再进入视野优先的操控舱。动作库、对话与诊断分页管理。"),
      homeCard);
  homeDesc->setWordWrap(true);
  homeDesc->setStyleSheet(QStringLiteral("color:#93a3a9;"));
  hc->addWidget(homeTitle);
  hc->addWidget(homeDesc);
  auto *stats = new QHBoxLayout();
  auto addStat = [&](const QString &k, QLabel **out) {
    auto *box = new QFrame(homeCard);
    box->setStyleSheet(QStringLiteral(
        "QFrame { background: rgba(0,0,0,0.22); border:1px solid rgba(255,255,255,0.07); border-radius:7px; }"));
    auto *bl = new QVBoxLayout(box);
    bl->setContentsMargins(10, 10, 10, 10);
    bl->addWidget(monoLabel(k, box));
    auto *v = new QLabel(QStringLiteral("—"), box);
    v->setStyleSheet(QStringLiteral("font-weight:600;"));
    bl->addWidget(v);
    *out = v;
    stats->addWidget(box);
  };
  addStat(QStringLiteral("LINK"), &homeLink_);
  addStat(QStringLiteral("MOTION"), &homeMotion_);
  addStat(QStringLiteral("DIALOG"), &homeDialog_);
  hc->addLayout(stats);
  auto *homeBtns = new QHBoxLayout();
  auto *goBtn = primary(QStringLiteral("进入操控"), homeCard);
  auto *homeConnect = ghost(QStringLiteral("配置连接"), homeCard);
  auto *browseMotion = ghost(QStringLiteral("浏览动作库"), homeCard);
  homeBtns->addWidget(goBtn);
  homeBtns->addWidget(homeConnect);
  homeBtns->addWidget(browseMotion);
  homeBtns->addStretch(1);
  hc->addLayout(homeBtns);
  homeLay->addWidget(homeCard, 0, Qt::AlignHCenter);
  homeLay->addStretch(2);
  stack_->addWidget(home);

  // —— Page 1 Operate ——
  auto *operate = new QWidget;
  auto *opLay = new QVBoxLayout(operate);
  opLay->setContentsMargins(12, 12, 12, 12);
  opLay->setSpacing(10);
  auto *stage = new QFrame(operate);
  stage->setObjectName(QStringLiteral("visionStage"));
  stage->setStyleSheet(QStringLiteral(
      "QFrame#visionStage { background:#050708; border:1px solid rgba(255,255,255,0.14); border-radius:14px; }"));
  auto *stageLay = new QVBoxLayout(stage);
  stageLay->setContentsMargins(12, 12, 12, 12);
  auto *hudTop = new QHBoxLayout();
  auto makeHud = [&](const QString &k, QLabel **out) {
    auto *col = new QVBoxLayout();
    col->addWidget(monoLabel(k, stage));
    auto *v = new QLabel(QStringLiteral("—"), stage);
    v->setStyleSheet(QStringLiteral(
        "color:#f2f6f7; font-family:'Cascadia Mono','Consolas',monospace; font-size:12px;"
        " background: rgba(7,9,11,0.62); border:1px solid rgba(255,255,255,0.1); border-radius:8px; padding:6px 8px;"));
    col->addWidget(v);
    *out = v;
    return col;
  };
  hudTop->addLayout(makeHud(QStringLiteral("DIALOG"), &hudDialog_));
  hudTop->addLayout(makeHud(QStringLiteral("MOTION"), &hudMotion_));
  hudTop->addStretch(1);
  hudTop->addLayout(makeHud(QStringLiteral("EMOTION"), &hudEmotion_));
  hudTop->addLayout(makeHud(QStringLiteral("CAMERA"), &hudCamera_));
  stageLay->addLayout(hudTop);

  videoLabel_ = new QLabel(stage);
  videoLabel_->setMinimumHeight(360);
  videoLabel_->setAlignment(Qt::AlignCenter);
  videoLabel_->setText(QStringLiteral("小栖\nAWAITING CAMERA FEED"));
  videoLabel_->setStyleSheet(QStringLiteral(
      "background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #10161a, stop:1 #050708);"
      " color:#93a3a9; border-radius:8px; font-size:14px; letter-spacing:2px;"));
  stageLay->addWidget(videoLabel_, 1);

  auto *hudBottom = new QHBoxLayout();
  auto *videoStart = primary(QStringLiteral("打开视频"), stage);
  auto *videoStop = ghost(QStringLiteral("关闭画面"), stage);
  auto *camOn = ghost(QStringLiteral("推流开"), stage);
  auto *camOff = ghost(QStringLiteral("推流停"), stage);
  auto *listenBtn = ghost(QStringLiteral("听我说"), stage);
  auto *interruptBtn = ghost(QStringLiteral("打断"), stage);
  hudBottom->addWidget(videoStart);
  hudBottom->addWidget(videoStop);
  hudBottom->addWidget(camOn);
  hudBottom->addWidget(camOff);
  hudBottom->addStretch(1);
  hudBottom->addWidget(listenBtn);
  hudBottom->addWidget(interruptBtn);
  stageLay->addLayout(hudBottom);
  opLay->addWidget(stage, 1);

  auto *opBar = new QHBoxLayout();
  opBar->addWidget(mjpegEdit_, 1);
  auto *toTalk = ghost(QStringLiteral("发送对话"), operate);
  auto *estop2 = new QPushButton(QStringLiteral("急停"), operate);
  estop2->setStyleSheet(estopOpen->styleSheet());
  opBar->addWidget(toTalk);
  opBar->addWidget(estop2);
  opLay->addLayout(opBar);
  stack_->addWidget(operate);

  // —— Page 2 Motion ——
  auto *motionPage = new QWidget;
  auto *motionLay = new QVBoxLayout(motionPage);
  motionLay->setContentsMargins(16, 16, 16, 16);
  auto *mTitle = new QLabel(QStringLiteral("动作库"), motionPage);
  mTitle->setStyleSheet(QStringLiteral("font-size:22px; font-weight:700;"));
  auto *mSub = new QLabel(QStringLiteral("点击动作后弹出确认框，再下发 PerformMotion"), motionPage);
  mSub->setStyleSheet(QStringLiteral("color:#93a3a9;"));
  motionLay->addWidget(mTitle);
  motionLay->addWidget(mSub);
  auto *tools = new QHBoxLayout();
  motionSearch_ = new QLineEdit(motionPage);
  motionSearch_->setPlaceholderText(QStringLiteral("搜索动作…"));
  tools->addWidget(motionSearch_, 1);
  const QStringList groups = {QStringLiteral("全部"), QStringLiteral("基础"), QStringLiteral("表现"),
                              QStringLiteral("手臂")};
  for (const QString &g : groups) {
    auto *chip = ghost(g, motionPage);
    connect(chip, &QPushButton::clicked, this, [this, g]() {
      motionGroup_ = g;
      rebuildMotionGrid(motionSearch_->text(), motionGroup_);
    });
    tools->addWidget(chip);
  }
  motionLay->addLayout(tools);
  auto *scroll = new QScrollArea(motionPage);
  scroll->setWidgetResizable(true);
  motionGridHost_ = new QWidget(scroll);
  motionGridHost_->setLayout(new QGridLayout(motionGridHost_));
  scroll->setWidget(motionGridHost_);
  motionLay->addWidget(scroll, 1);
  stack_->addWidget(motionPage);

  // —— Page 3 Talk ——
  auto *talkPage = new QWidget;
  auto *talkLay = new QVBoxLayout(talkPage);
  talkLay->setContentsMargins(16, 16, 16, 16);
  auto *tTitle = new QLabel(QStringLiteral("对话"), talkPage);
  tTitle->setStyleSheet(QStringLiteral("font-size:22px; font-weight:700;"));
  talkLay->addWidget(tTitle);
  auto *talkPanel = makePanel(talkPage);
  auto *tp = new QVBoxLayout(talkPanel);
  tp->setContentsMargins(14, 14, 14, 14);
  auto *chatRow = new QHBoxLayout();
  chatEdit_ = new QLineEdit(talkPanel);
  chatEdit_->setPlaceholderText(QStringLiteral("跟小栖说点什么…"));
  auto *sendBtn = primary(QStringLiteral("发送"), talkPanel);
  chatRow->addWidget(chatEdit_, 1);
  chatRow->addWidget(sendBtn);
  tp->addLayout(chatRow);
  auto *phrases = new QHBoxLayout();
  for (const QString &p : {QStringLiteral("你好小栖"), QStringLiteral("向前走两步"), QStringLiteral("挥挥手"),
                           QStringLiteral("坐下"), QStringLiteral("复位")}) {
    auto *b = ghost(p, talkPanel);
    connect(b, &QPushButton::clicked, this, [this, p]() { client_.injectText(p, true); });
    phrases->addWidget(b);
  }
  phrases->addStretch(1);
  tp->addLayout(phrases);
  talkLay->addWidget(talkPanel);
  auto *listen2 = ghost(QStringLiteral("听我说"), talkPage);
  auto *interrupt2 = ghost(QStringLiteral("打断"), talkPage);
  auto *talkActs = new QHBoxLayout();
  talkActs->addWidget(listen2);
  talkActs->addWidget(interrupt2);
  talkActs->addStretch(1);
  talkLay->addLayout(talkActs);
  talkLay->addStretch(1);
  stack_->addWidget(talkPage);

  // —— Page 4 Diag ——
  auto *diagPage = new QWidget;
  auto *diagLay = new QHBoxLayout(diagPage);
  diagLay->setContentsMargins(16, 16, 16, 16);
  auto *telePanel = makePanel(diagPage);
  auto *teleLay = new QVBoxLayout(telePanel);
  teleLay->setContentsMargins(12, 12, 12, 12);
  auto addTele = [&](const QString &k, QLabel **out) {
    teleLay->addWidget(monoLabel(k, telePanel));
    auto *v = new QLabel(QStringLiteral("—"), telePanel);
    v->setStyleSheet(QStringLiteral(
        "font-family:'Cascadia Mono','Consolas',monospace; background:#07090b; border:1px solid rgba(255,255,255,0.07);"
        " border-radius:8px; padding:8px;"));
    v->setWordWrap(true);
    teleLay->addWidget(v);
    *out = v;
  };
  addTele(QStringLiteral("DIALOG"), &stDialog_);
  addTele(QStringLiteral("MOTION"), &stMotion_);
  addTele(QStringLiteral("EMOTION"), &stEmotion_);
  addTele(QStringLiteral("CAMERA"), &stCamera_);
  teleLay->addStretch(1);
  telePanel->setFixedWidth(240);
  auto *logPanel = makePanel(diagPage);
  auto *logLay = new QVBoxLayout(logPanel);
  logLay->setContentsMargins(12, 12, 12, 12);
  logView_ = new QPlainTextEdit(logPanel);
  logView_->setObjectName(QStringLiteral("logView"));
  logView_->setReadOnly(true);
  logView_->setMaximumBlockCount(400);
  logLay->addWidget(logView_);
  diagLay->addWidget(telePanel);
  diagLay->addWidget(logPanel, 1);
  stack_->addWidget(diagPage);

  rebuildMotionGrid(QString(), QStringLiteral("全部"));

  httpVideoTimer_ = new QTimer(this);
  httpVideoTimer_->setInterval(120);
  connect(httpVideoTimer_, &QTimer::timeout, this, &MainWindow::refreshVideoFromHttp);

  connect(connectOpen, &QPushButton::clicked, this, &MainWindow::openConnectDialog);
  connect(homeConnect, &QPushButton::clicked, this, &MainWindow::openConnectDialog);
  connect(settingsOpen, &QPushButton::clicked, this, &MainWindow::openSettingsDialog);
  connect(estopOpen, &QPushButton::clicked, this, &MainWindow::openEstopDialog);
  connect(estop2, &QPushButton::clicked, this, &MainWindow::openEstopDialog);
  connect(goBtn, &QPushButton::clicked, this, [this]() {
    if (!connected_) openConnectDialog();
    setPage(1);
  });
  connect(browseMotion, &QPushButton::clicked, this, [this]() { setPage(2); });
  connect(toTalk, &QPushButton::clicked, this, [this]() { setPage(3); });
  connect(videoStart, &QPushButton::clicked, this, [this]() {
    client_.setCameraEnabled(true);
    httpVideoTimer_->start();
    refreshVideoFromHttp();
  });
  connect(videoStop, &QPushButton::clicked, this, [this]() {
    httpVideoTimer_->stop();
    client_.setCameraEnabled(false);
    videoLabel_->setText(QStringLiteral("小栖\nAWAITING CAMERA FEED"));
    videoLabel_->setPixmap(QPixmap());
  });
  connect(camOn, &QPushButton::clicked, this, [this]() { client_.setCameraEnabled(true); });
  connect(camOff, &QPushButton::clicked, this, [this]() { client_.setCameraEnabled(false); });
  connect(listenBtn, &QPushButton::clicked, &client_, &RosbridgeClient::startListen);
  connect(listen2, &QPushButton::clicked, &client_, &RosbridgeClient::startListen);
  connect(interruptBtn, &QPushButton::clicked, &client_, &RosbridgeClient::interrupt);
  connect(interrupt2, &QPushButton::clicked, &client_, &RosbridgeClient::interrupt);
  connect(sendBtn, &QPushButton::clicked, this, [this]() {
    const QString text = chatEdit_->text().trimmed();
    if (text.isEmpty()) return;
    client_.injectText(text, true);
    chatEdit_->clear();
  });
  connect(chatEdit_, &QLineEdit::returnPressed, sendBtn, &QPushButton::click);
  connect(motionSearch_, &QLineEdit::textChanged, this, [this](const QString &t) {
    rebuildMotionGrid(t, motionGroup_);
  });
  connect(&client_, &RosbridgeClient::logLine, this, &MainWindow::appendLog);
  connect(&client_, &RosbridgeClient::connectedChanged, this, [this](bool on) {
    if (!on && httpVideoTimer_->isActive()) {
      httpVideoTimer_->stop();
      client_.setCameraEnabled(false);
      videoLabel_->setText(QStringLiteral("小栖\nAWAITING CAMERA FEED"));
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

  setPage(0);
  renderStatus(false);
}

void MainWindow::setPage(int index) {
  stack_->setCurrentIndex(index);
  for (auto it = navButtons_.begin(); it != navButtons_.end(); ++it) {
    const bool on = it.key().toInt() == index;
    it.value()->setProperty("active", on ? "true" : "false");
    it.value()->setStyleSheet(on ? QStringLiteral(
                                       "QPushButton { background:#1b2429; color:#f2f6f7; border:1px solid rgba(255,255,255,0.14);"
                                       " border-radius:7px; padding:8px 12px; font-weight:600; }")
                                 : QStringLiteral(
                                       "QPushButton { background:transparent; color:#93a3a9; border:none; border-radius:7px;"
                                       " padding:8px 12px; font-weight:600; }"
                                       "QPushButton:hover { color:#f2f6f7; background: rgba(255,255,255,0.04); }"));
  }
}

void MainWindow::rebuildMotionGrid(const QString &query, const QString &group) {
  auto *grid = qobject_cast<QGridLayout *>(motionGridHost_->layout());
  if (!grid) return;
  while (QLayoutItem *item = grid->takeAt(0)) {
    delete item->widget();
    delete item;
  }

  QJsonArray actions;
  for (const QString &path : {QStringLiteral(":/actions.json"), QStringLiteral("../shared/actions.json"),
                              QStringLiteral("../../shared/actions.json")}) {
    QFile f(path);
    if (f.open(QIODevice::ReadOnly)) {
      actions = QJsonDocument::fromJson(f.readAll()).object().value(QStringLiteral("actions")).toArray();
      if (!actions.isEmpty()) break;
    }
  }

  int i = 0;
  const QString q = query.trimmed().toLower();
  for (const QJsonValue &v : actions) {
    const QJsonObject o = v.toObject();
    const QString id = o.value(QStringLiteral("id")).toString();
    const QString label = o.value(QStringLiteral("label")).toString(id);
    const QString g = guessGroup(id);
    if (group != QStringLiteral("全部") && g != group) continue;
    if (!q.isEmpty() && !label.toLower().contains(q) && !id.toLower().contains(q)) continue;
    const QJsonObject d = o.value(QStringLiteral("defaults")).toObject();
    auto *btn = new QPushButton(QStringLiteral("%1\n%2").arg(label, id), motionGridHost_);
    btn->setMinimumHeight(64);
    btn->setStyleSheet(QStringLiteral(
        "QPushButton { text-align:left; background:#1b2429; color:#f2f6f7; border:1px solid rgba(255,255,255,0.14);"
        " border-radius:10px; padding:10px 12px; font-weight:600; }"
        "QPushButton:hover { background: rgba(39,196,178,0.08); border:1px solid rgba(39,196,178,0.45); }"));
    connect(btn, &QPushButton::clicked, this, [this, id, label, d]() { openActionDialog(id, label, d); });
    grid->addWidget(btn, i / 4, i % 4);
    ++i;
  }
}

void MainWindow::openConnectDialog() {
  QDialog dlg(this);
  dlg.setWindowTitle(QStringLiteral("连接机器人"));
  dlg.setStyleSheet(appStyle() + QStringLiteral("QDialog { background:#10161a; }"));
  auto *lay = new QVBoxLayout(&dlg);
  lay->addWidget(new QLabel(QStringLiteral("填写板上 rosbridge 地址（默认 :9090）"), &dlg));
  auto *form = new QFormLayout();
  auto *edit = new QLineEdit(urlEdit_->text(), &dlg);
  form->addRow(QStringLiteral("WebSocket"), edit);
  lay->addLayout(form);
  auto *box = new QDialogButtonBox(QDialogButtonBox::Ok | QDialogButtonBox::Cancel, &dlg);
  auto *disconnectBtn = box->addButton(QStringLiteral("断开"), QDialogButtonBox::ActionRole);
  lay->addWidget(box);
  connect(box, &QDialogButtonBox::accepted, &dlg, &QDialog::accept);
  connect(box, &QDialogButtonBox::rejected, &dlg, &QDialog::reject);
  connect(disconnectBtn, &QPushButton::clicked, this, [this, &dlg]() {
    client_.disconnectFromHost();
    dlg.reject();
  });
  if (dlg.exec() == QDialog::Accepted) {
    urlEdit_->setText(edit->text().trimmed());
    const QUrl ws(urlEdit_->text());
    client_.connectTo(ws);
    mjpegEdit_->setText(QStringLiteral("http://%1:8081").arg(ws.host()));
    QSettings settings(QStringLiteral("Xiaoqi"), QStringLiteral("Console"));
    settings.setValue(QStringLiteral("ws"), urlEdit_->text());
    settings.setValue(QStringLiteral("mjpeg"), mjpegEdit_->text());
    setPage(1);
  }
}

void MainWindow::openSettingsDialog() {
  QDialog dlg(this);
  dlg.setWindowTitle(QStringLiteral("设置"));
  dlg.setStyleSheet(appStyle() + QStringLiteral("QDialog { background:#10161a; }"));
  auto *lay = new QVBoxLayout(&dlg);
  auto *form = new QFormLayout();
  auto *mjpeg = new QLineEdit(mjpegEdit_->text(), &dlg);
  auto *ws = new QLineEdit(urlEdit_->text(), &dlg);
  form->addRow(QStringLiteral("MJPEG 基址"), mjpeg);
  form->addRow(QStringLiteral("默认 rosbridge"), ws);
  lay->addLayout(form);
  auto *box = new QDialogButtonBox(QDialogButtonBox::Save | QDialogButtonBox::Cancel, &dlg);
  lay->addWidget(box);
  connect(box, &QDialogButtonBox::accepted, &dlg, &QDialog::accept);
  connect(box, &QDialogButtonBox::rejected, &dlg, &QDialog::reject);
  if (dlg.exec() == QDialog::Accepted) {
    mjpegEdit_->setText(mjpeg->text().trimmed());
    urlEdit_->setText(ws->text().trimmed());
    QSettings settings(QStringLiteral("Xiaoqi"), QStringLiteral("Console"));
    settings.setValue(QStringLiteral("ws"), urlEdit_->text());
    settings.setValue(QStringLiteral("mjpeg"), mjpegEdit_->text());
  }
}

void MainWindow::openEstopDialog() {
  QDialog dlg(this);
  dlg.setWindowTitle(QStringLiteral("紧急停止"));
  dlg.setStyleSheet(appStyle() + QStringLiteral("QDialog { background:#10161a; }"));
  auto *lay = new QVBoxLayout(&dlg);
  lay->addWidget(new QLabel(QStringLiteral("将取消当前动作并回正姿。向右拖动滑块确认，或点立即急停。"), &dlg));
  auto *slider = new QSlider(Qt::Horizontal, &dlg);
  slider->setRange(0, 100);
  slider->setValue(0);
  lay->addWidget(slider);
  auto *box = new QDialogButtonBox(QDialogButtonBox::Cancel, &dlg);
  auto *now = box->addButton(QStringLiteral("立即急停"), QDialogButtonBox::AcceptRole);
  now->setStyleSheet(QStringLiteral(
      "QPushButton { background:#ff4f6e; color:white; border:none; border-radius:7px; padding:8px 12px; font-weight:700; }"));
  lay->addWidget(box);
  connect(slider, &QSlider::valueChanged, this, [this, &dlg](int v) {
    if (v >= 98) {
      client_.callStop();
      dlg.accept();
    }
  });
  connect(now, &QPushButton::clicked, this, [this, &dlg]() {
    client_.callStop();
    dlg.accept();
  });
  connect(box, &QDialogButtonBox::rejected, &dlg, &QDialog::reject);
  dlg.exec();
}

void MainWindow::openActionDialog(const QString &id, const QString &label, const QJsonObject &defaults) {
  QDialog dlg(this);
  dlg.setWindowTitle(QStringLiteral("执行动作"));
  dlg.setStyleSheet(appStyle() + QStringLiteral("QDialog { background:#10161a; }"));
  auto *lay = new QVBoxLayout(&dlg);
  lay->addWidget(new QLabel(QStringLiteral("确认下发「%1」到 /xiaoqi/perform_motion").arg(label), &dlg));
  lay->addWidget(new QLabel(QStringLiteral("ID: %1").arg(id), &dlg));
  lay->addWidget(new QLabel(
      QStringLiteral("steps=%1 speed=%2 dir=%3")
          .arg(defaults.value(QStringLiteral("steps")).toInt(3))
          .arg(defaults.value(QStringLiteral("speed")).toInt(700))
          .arg(defaults.value(QStringLiteral("direction")).toInt(1)),
      &dlg));
  auto *box = new QDialogButtonBox(QDialogButtonBox::Ok | QDialogButtonBox::Cancel, &dlg);
  lay->addWidget(box);
  connect(box, &QDialogButtonBox::accepted, &dlg, &QDialog::accept);
  connect(box, &QDialogButtonBox::rejected, &dlg, &QDialog::reject);
  if (dlg.exec() == QDialog::Accepted) {
    client_.sendPerformMotion(
        id,
        defaults.value(QStringLiteral("steps")).toInt(3),
        defaults.value(QStringLiteral("speed")).toInt(700),
        defaults.value(QStringLiteral("direction")).toInt(1),
        defaults.value(QStringLiteral("amount")).toInt(30),
        defaults.value(QStringLiteral("arm_swing")).toInt(50));
  }
}

void MainWindow::renderStatus(bool connected) {
  liveTag_->setText(connected ? QStringLiteral("●  ONLINE") : QStringLiteral("●  OFFLINE"));
  liveTag_->setStyleSheet(connected ? QStringLiteral(
                                          "background: rgba(69,213,154,0.08); color:#45d59a;"
                                          " border:1px solid rgba(69,213,154,0.35); border-radius:7px;"
                                          " padding:6px 10px; font-family:'Cascadia Mono','Consolas',monospace;"
                                          " font-size:11px; letter-spacing:1px;")
                                    : QStringLiteral(
                                          "background:#0d1215; color:#93a3a9;"
                                          " border:1px solid rgba(255,255,255,0.14); border-radius:7px;"
                                          " padding:6px 10px; font-family:'Cascadia Mono','Consolas',monospace;"
                                          " font-size:11px; letter-spacing:1px;"));
  homeLink_->setText(connected ? QStringLiteral("已连接") : QStringLiteral("未连接"));
  homeMotion_->setText(motion_);
  homeDialog_->setText(dialog_);
  hudDialog_->setText(dialog_);
  hudMotion_->setText(motion_);
  hudEmotion_->setText(emotion_);
  hudCamera_->setText(camera_);
  stDialog_->setText(dialog_);
  stMotion_->setText(motion_);
  stEmotion_->setText(emotion_);
  stCamera_->setText(camera_);
}

QString MainWindow::cameraHttpBase() const {
  QString base = mjpegEdit_->text().trimmed();
  while (base.endsWith('/')) base.chop(1);
  if (base.endsWith(QLatin1String("/stream.mjpg"))) base.chop(12);
  return base;
}

void MainWindow::refreshVideoFromHttp() {
  const QUrl url(cameraHttpBase() + QStringLiteral("/snapshot.jpg"));
  QNetworkReply *reply = net_->get(QNetworkRequest(url));
  connect(reply, &QNetworkReply::finished, this, [this, reply]() {
    reply->deleteLater();
    if (reply->error() != QNetworkReply::NoError) {
      videoLabel_->setText(QStringLiteral("视频拉取失败: %1").arg(reply->errorString()));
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
