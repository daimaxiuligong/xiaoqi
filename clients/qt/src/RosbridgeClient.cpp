#include "RosbridgeClient.h"

#include <QJsonArray>
#include <QJsonDocument>

RosbridgeClient::RosbridgeClient(QObject *parent) : QObject(parent) {
  connect(&socket_, &SimpleWebSocket::connected, this, [this]() {
    emit connectedChanged();
    pushLog(QStringLiteral("connected"));
    subscribe(QStringLiteral("/xiaoqi/dialog_state"));
    subscribe(QStringLiteral("/xiaoqi/motion_status"));
    subscribe(QStringLiteral("/xiaoqi/emotion"));
    subscribe(QStringLiteral("/xiaoqi/camera/status"));
  });
  connect(&socket_, &SimpleWebSocket::disconnected, this, [this]() {
    cameraTopicOn_ = false;
    emit connectedChanged();
    pushLog(QStringLiteral("disconnected"));
  });
  connect(&socket_, &SimpleWebSocket::textMessageReceived, this, &RosbridgeClient::onTextMessage);
  connect(&socket_, &SimpleWebSocket::errorOccurred, this, [this](const QString &err) {
    pushLog(QStringLiteral("ws error: %1").arg(err));
  });
}

bool RosbridgeClient::isConnected() const { return socket_.isConnected(); }
int RosbridgeClient::nextId() { return ++id_; }

void RosbridgeClient::pushLog(const QString &line) {
  lastLog_ = line;
  emit logLine(line);
}

void RosbridgeClient::connectToUrl(const QString &url) { connectTo(QUrl(url.trimmed())); }
void RosbridgeClient::connectTo(const QUrl &url) { socket_.open(url); }
void RosbridgeClient::disconnectFromHost() { socket_.close(); }

void RosbridgeClient::sendJson(const QJsonObject &obj) {
  if (!isConnected()) {
    pushLog(QStringLiteral("not connected"));
    return;
  }
  const QByteArray payload = QJsonDocument(obj).toJson(QJsonDocument::Compact);
  socket_.sendText(QString::fromUtf8(payload));
  if (obj.value(QStringLiteral("op")).toString() != QStringLiteral("subscribe")) {
    pushLog(QStringLiteral(">> %1").arg(QString::fromUtf8(payload)));
  }
}

void RosbridgeClient::subscribe(const QString &topic, const QString &type) {
  sendJson(QJsonObject{{QStringLiteral("op"), QStringLiteral("subscribe")},
                       {QStringLiteral("topic"), topic},
                       {QStringLiteral("type"), type}});
}

void RosbridgeClient::unsubscribe(const QString &topic) {
  sendJson(QJsonObject{{QStringLiteral("op"), QStringLiteral("unsubscribe")},
                       {QStringLiteral("topic"), topic}});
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
  sendJson(QJsonObject{{QStringLiteral("op"), QStringLiteral("call_service")},
                       {QStringLiteral("id"), QStringLiteral("inj-%1").arg(nextId())},
                       {QStringLiteral("service"), QStringLiteral("/xiaoqi/inject_text")},
                       {QStringLiteral("type"), QStringLiteral("xiaoqi_msgs/srv/InjectText")},
                       {QStringLiteral("args"), QJsonObject{{QStringLiteral("text"), text},
                                                           {QStringLiteral("speak"), speak}}}});
}

void RosbridgeClient::setCameraEnabled(bool on) {
  sendJson(QJsonObject{{QStringLiteral("op"), QStringLiteral("call_service")},
                       {QStringLiteral("id"), QStringLiteral("cam-%1").arg(nextId())},
                       {QStringLiteral("service"), QStringLiteral("/xiaoqi/camera/set_camera_enabled")},
                       {QStringLiteral("type"), QStringLiteral("xiaoqi_msgs/srv/SetCameraEnabled")},
                       {QStringLiteral("args"), QJsonObject{{QStringLiteral("enabled"), on}}}});
  const QString topic = QStringLiteral("/xiaoqi/camera/image/compressed");
  if (on && !cameraTopicOn_) {
    subscribe(topic, QStringLiteral("sensor_msgs/msg/CompressedImage"));
    cameraTopicOn_ = true;
  } else if (!on && cameraTopicOn_) {
    unsubscribe(topic);
    cameraTopicOn_ = false;
  }
}

void RosbridgeClient::sendPerformMotion(const QString &action, int steps, int speed, int direction, int amount,
                                        int armSwing) {
  sendJson(QJsonObject{{QStringLiteral("op"), QStringLiteral("send_action_goal")},
                       {QStringLiteral("id"), QStringLiteral("act-%1").arg(nextId())},
                       {QStringLiteral("action"), QStringLiteral("/xiaoqi/perform_motion")},
                       {QStringLiteral("action_type"), QStringLiteral("xiaoqi_msgs/action/PerformMotion")},
                       {QStringLiteral("args"),
                        QJsonObject{{QStringLiteral("action"), action},
                                    {QStringLiteral("steps"), steps},
                                    {QStringLiteral("speed"), speed},
                                    {QStringLiteral("direction"), direction},
                                    {QStringLiteral("amount"), amount},
                                    {QStringLiteral("arm_swing"), armSwing}}}});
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
    const QString data = msg.value(QStringLiteral("data")).toString();
    if (topic.endsWith(QStringLiteral("dialog_state"))) dialog_ = data;
    else if (topic.endsWith(QStringLiteral("motion_status"))) motion_ = data;
    else if (topic.endsWith(QStringLiteral("emotion"))) emotion_ = data;
    else if (topic.endsWith(QStringLiteral("camera/status"))) camera_ = data;
    emit telemetryChanged();
    emit topicMessage(topic, msg);
  }
  pushLog(QStringLiteral("<< %1").arg(message.left(220)));
}
