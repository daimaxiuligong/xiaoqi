#pragma once

/**
 * @file RosbridgeClient.h
 * @brief 小栖 Qt 端 rosbridge WebSocket 客户端（含视频相关服务）。
 */

#include <QObject>
#include <QJsonObject>
#include <QWebSocket>

class RosbridgeClient : public QObject {
  Q_OBJECT
public:
  explicit RosbridgeClient(QObject *parent = nullptr);

  void connectTo(const QUrl &url);
  void disconnectFromHost();
  bool isConnected() const;

  void subscribe(const QString &topic, const QString &type = QStringLiteral("std_msgs/msg/String"));
  void callStop();
  void startListen();
  void interrupt();
  void injectText(const QString &text, bool speak = true);
  void setCameraEnabled(bool on);
  void sendPerformMotion(const QString &action, int steps, int speed, int direction, int amount, int armSwing);

signals:
  void connectedChanged(bool on);
  void logLine(const QString &line);
  void topicMessage(const QString &topic, const QJsonObject &msg);
  /** rosbridge 压缩视频帧（JPEG 原始字节） */
  void jpegFrame(const QByteArray &jpeg);

private slots:
  void onTextMessage(const QString &message);

private:
  void sendJson(const QJsonObject &obj);
  int nextId();

  QWebSocket socket_;
  int id_ = 0;
};
