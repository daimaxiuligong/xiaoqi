#pragma once

/**
 * 轻量 WebSocket 客户端（仅文本帧）。
 * 只用 Qt Network，不依赖未安装的 QtWebSockets 模块。
 */

#include <QObject>
#include <QAbstractSocket>
#include <QByteArray>
#include <QUrl>

class QTcpSocket;

class SimpleWebSocket : public QObject {
  Q_OBJECT
public:
  explicit SimpleWebSocket(QObject *parent = nullptr);

  void open(const QUrl &url);
  void close();
  void sendText(const QString &text);
  QAbstractSocket::SocketState state() const;
  bool isConnected() const;

signals:
  void connected();
  void disconnected();
  void textMessageReceived(const QString &message);
  void errorOccurred(const QString &message);

private slots:
  void onReadyRead();
  void onSocketConnected();
  void onSocketError(QAbstractSocket::SocketError error);
  void onSocketDisconnected();

private:
  void finishHandshake();
  void processFrames();
  QByteArray buildMaskedFrame(const QByteArray &payload, quint8 opcode) const;

  QTcpSocket *socket_ = nullptr;
  QUrl url_;
  QByteArray buffer_;
  QByteArray expectedAccept_;
  bool handshakeDone_ = false;
};
