/**
 * RosbridgeClient 实现：动作 / 对话 / 摄像头开关 / 压缩图订阅。
 */
#include "RosbridgeClient.h"

#include <QJsonDocument>
#include <QJsonArray>

RosbridgeClient::RosbridgeClient(QObject *parent) : QObject(parent) {
  connect(&socket_, &QWebSocket::connected, this, [this]() {
    emit connectedChanged(true);
    emit logLine(QStringLiteral("connected"));
    subscribe(QStringLiteral("/xiaoqi/dialog_state"));
    subscribe(QStringLiteral("/xiaoqi/motion_status"));
    subscribe(QStringLiteral("/xiaoqi/emotion"));
    subscribe(QStringLiteral("/xiaoqi/camera/status"));
  });
  connect(&socket_, &QWebSocket::disconnected, this, [this]() {
    emit connectedChanged(false);
    emit logLine(QStringLiteral("disconnected"));
  });
  connect(&socket_, &QWebSocket::textMessageReceived, this, &RosbridgeClient::onTextMessage);
}

void RosbridgeClient::connectTo(const QUrl &url) { socket_.open(url); }
void RosbridgeClient::disconnectFromHost() { socket_.close(); }
bool RosbridgeClient::isConnected() const { return socket_.state() == QAbstractSocket::ConnectedState; }
int RosbridgeClient::nextId() { return ++id_; }

void RosbridgeClient::sendJson(const QJsonObject &obj) {
  if (!isConnected()) {
    emit logLine(QStringLiteral("not connected"));
    return;
  }
  const QByteArray payload = QJsonDocument(obj).toJson(QJsonDocument::Compact);
  socket_.sendTextMessage(QString::fromUtf8(payload));
  if (obj.value(QStringLiteral("op")).toString() != QStringLiteral("subscribe")) {
    emit logLine(QStringLiteral(">> %1").arg(QString::fromUtf8(payload)));
  }
}

void RosbridgeClient::subscribe(const QString &topic, const QString &type) {
  sendJson(QJsonObject{{QStringLiteral("op"), QStringLiteral("subscribe")},
                       {QStringLiteral("topic"), topic},
                       {QStringLiteral("type"), type}});
}

void RosbridgeClient::callStop() {
  sendJson(QJsonObject{{QStringLiteral("op"), QStringLiteral("call_service")},
                       {QStringLiteral("id"), QStringLiteral("stop-%1").arg(nextId())},
                       {QStringLiteral("service"), QStringLiteral("/xiaoqi/stop_motion")},
                       {QStringLiteral("type"), QStringLiteral("std_srvs/srv/Trigger")},
                       {QStringLiteral("args"), QJsonObject{}}});
}

void RosbridgeClient::startListen() {
  sendJson(QJsonObject{{QStringLiteral("op"), QStringLiteral("call_service")},
                       {QStringLiteral("id"), QStringLiteral("listen-%1").arg(nextId())},
                       {QStringLiteral("service"), QStringLiteral("/xiaoqi/start_listen")},
                       {QStringLiteral("type"), QStringLiteral("xiaoqi_msgs/srv/StartListen")},
                       {QStringLiteral("args"), QJsonObject{}}});
}

void RosbridgeClient::interrupt() {
  sendJson(QJsonObject{{QStringLiteral("op"), QStringLiteral("call_service")},
                       {QStringLiteral("id"), QStringLiteral("int-%1").arg(nextId())},
                       {QStringLiteral("service"), QStringLiteral("/xiaoqi/interrupt")},
                       {QStringLiteral("type"), QStringLiteral("std_srvs/srv/Trigger")},
                       {QStringLiteral("args"), QJsonObject{}}});
}

void RosbridgeClient::injectText(const QString &text, bool speak) {
  QJsonObject args{{QStringLiteral("text"), text}, {QStringLiteral("speak"), speak}};
  sendJson(QJsonObject{{QStringLiteral("op"), QStringLiteral("call_service")},
                       {QStringLiteral("id"), QStringLiteral("inj-%1").arg(nextId())},
                       {QStringLiteral("service"), QStringLiteral("/xiaoqi/inject_text")},
                       {QStringLiteral("type"), QStringLiteral("xiaoqi_msgs/srv/InjectText")},
                       {QStringLiteral("args"), args}});
}

void RosbridgeClient::setCameraEnabled(bool on) {
  QJsonObject args{{QStringLiteral("enabled"), on}};
  sendJson(QJsonObject{{QStringLiteral("op"), QStringLiteral("call_service")},
                       {QStringLiteral("id"), QStringLiteral("cam-%1").arg(nextId())},
                       {QStringLiteral("service"), QStringLiteral("/xiaoqi/camera/set_camera_enabled")},
                       {QStringLiteral("type"), QStringLiteral("xiaoqi_msgs/srv/SetCameraEnabled")},
                       {QStringLiteral("args"), args}});
}

void RosbridgeClient::sendPerformMotion(const QString &action, int steps, int speed, int direction, int amount, int armSwing) {
  QJsonObject args{{QStringLiteral("action"), action},
                   {QStringLiteral("steps"), steps},
                   {QStringLiteral("speed"), speed},
                   {QStringLiteral("direction"), direction},
                   {QStringLiteral("amount"), amount},
                   {QStringLiteral("arm_swing"), armSwing}};
  sendJson(QJsonObject{{QStringLiteral("op"), QStringLiteral("send_action_goal")},
                       {QStringLiteral("id"), QStringLiteral("act-%1").arg(nextId())},
                       {QStringLiteral("action"), QStringLiteral("/xiaoqi/perform_motion")},
                       {QStringLiteral("action_type"), QStringLiteral("xiaoqi_msgs/action/PerformMotion")},
                       {QStringLiteral("args"), args}});
}

void RosbridgeClient::onTextMessage(const QString &message) {
  const QJsonObject root = QJsonDocument::fromJson(message.toUtf8()).object();
  if (root.value(QStringLiteral("op")).toString() == QStringLiteral("publish")) {
    const QString topic = root.value(QStringLiteral("topic")).toString();
    const QJsonObject msg = root.value(QStringLiteral("msg")).toObject();
    if (topic.contains(QStringLiteral("camera/image/compressed"))) {
      const QJsonValue dataVal = msg.value(QStringLiteral("data"));
      QByteArray jpeg;
      if (dataVal.isString()) {
        jpeg = QByteArray::fromBase64(dataVal.toString().toUtf8());
      } else if (dataVal.isArray()) {
        const QJsonArray arr = dataVal.toArray();
        jpeg.resize(arr.size());
        for (int i = 0; i < arr.size(); ++i) jpeg[i] = static_cast<char>(arr.at(i).toInt());
      }
      if (!jpeg.isEmpty()) emit jpegFrame(jpeg);
      return;
    }
    emit topicMessage(topic, msg);
  }
  emit logLine(QStringLiteral("<< %1").arg(message.left(220)));
}
