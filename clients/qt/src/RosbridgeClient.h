#pragma once

#include <QObject>
#include <QJsonObject>
#include <QString>
#include <QUrl>

#include "SimpleWebSocket.h"

/**
 * rosbridge 客户端，供 QML / Widgets 共用。
 * 不依赖 QtWebSockets。
 */
class RosbridgeClient : public QObject {
  Q_OBJECT
  Q_PROPERTY(bool connected READ isConnected NOTIFY connectedChanged)
  Q_PROPERTY(QString dialog READ dialog NOTIFY telemetryChanged)
  Q_PROPERTY(QString motion READ motion NOTIFY telemetryChanged)
  Q_PROPERTY(QString emotion READ emotion NOTIFY telemetryChanged)
  Q_PROPERTY(QString camera READ camera NOTIFY telemetryChanged)
  Q_PROPERTY(QString lastLog READ lastLog NOTIFY logLine)
public:
  explicit RosbridgeClient(QObject *parent = nullptr);

  bool isConnected() const;
  QString dialog() const { return dialog_; }
  QString motion() const { return motion_; }
  QString emotion() const { return emotion_; }
  QString camera() const { return camera_; }
  QString lastLog() const { return lastLog_; }

  Q_INVOKABLE void connectToUrl(const QString &url);
  Q_INVOKABLE void disconnectFromHost();
  Q_INVOKABLE void callStop();
  Q_INVOKABLE void startListen();
  Q_INVOKABLE void interrupt();
  Q_INVOKABLE void injectText(const QString &text, bool speak = true);
  Q_INVOKABLE void setCameraEnabled(bool on);
  Q_INVOKABLE void sendPerformMotion(const QString &action, int steps = 3, int speed = 700,
                                     int direction = 1, int amount = 30, int armSwing = 50);

  void connectTo(const QUrl &url);
  void subscribe(const QString &topic, const QString &type = QStringLiteral("std_msgs/msg/String"));
  void unsubscribe(const QString &topic);

signals:
  void connectedChanged();
  void telemetryChanged();
  void logLine(const QString &line);
  void topicMessage(const QString &topic, const QJsonObject &msg);
  void jpegFrame(const QByteArray &jpeg);

private slots:
  void onTextMessage(const QString &message);

private:
  void sendJson(const QJsonObject &obj);
  void pushLog(const QString &line);
  int nextId();

  SimpleWebSocket socket_;
  int id_ = 0;
  bool cameraTopicOn_ = false;
  QString dialog_ = QStringLiteral("—");
  QString motion_ = QStringLiteral("—");
  QString emotion_ = QStringLiteral("—");
  QString camera_ = QStringLiteral("—");
  QString lastLog_;
};
