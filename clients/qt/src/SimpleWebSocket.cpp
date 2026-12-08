#include "SimpleWebSocket.h"

#include <QCryptographicHash>
#include <QHostAddress>
#include <QRandomGenerator>
#include <QTcpSocket>
#include <QtEndian>

namespace {

QByteArray randomKey() {
  QByteArray key(16, Qt::Uninitialized);
  for (int i = 0; i < key.size(); ++i) {
    key[i] = static_cast<char>(QRandomGenerator::global()->bounded(256));
  }
  return key.toBase64();
}

QByteArray acceptOf(const QByteArray &key) {
  const QByteArray magic = key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";
  return QCryptographicHash::hash(magic, QCryptographicHash::Sha1).toBase64();
}

}  // namespace

SimpleWebSocket::SimpleWebSocket(QObject *parent) : QObject(parent) {
  socket_ = new QTcpSocket(this);
  connect(socket_, &QTcpSocket::connected, this, &SimpleWebSocket::onSocketConnected);
  connect(socket_, &QTcpSocket::readyRead, this, &SimpleWebSocket::onReadyRead);
  connect(socket_, &QTcpSocket::disconnected, this, &SimpleWebSocket::onSocketDisconnected);
  connect(socket_, &QAbstractSocket::errorOccurred, this, &SimpleWebSocket::onSocketError);
}

void SimpleWebSocket::open(const QUrl &url) {
  close();
  url_ = url;
  handshakeDone_ = false;
  buffer_.clear();
  expectedAccept_.clear();

  const QString scheme = url.scheme().toLower();
  if (scheme != QStringLiteral("ws") && scheme != QStringLiteral("http")) {
    emit errorOccurred(QStringLiteral("仅支持 ws://（未实现 wss）"));
    return;
  }

  const quint16 port = url.port(80);
  const QString host = url.host();
  if (host.isEmpty()) {
    emit errorOccurred(QStringLiteral("WebSocket 地址缺少主机名"));
    return;
  }
  socket_->connectToHost(host, port);
}

void SimpleWebSocket::close() {
  if (socket_->state() != QAbstractSocket::UnconnectedState) {
    if (handshakeDone_) {
      socket_->write(buildMaskedFrame(QByteArray(), 0x8));
      socket_->flush();
    }
    socket_->disconnectFromHost();
    if (socket_->state() != QAbstractSocket::UnconnectedState) {
      socket_->abort();
    }
  }
  handshakeDone_ = false;
  buffer_.clear();
}

void SimpleWebSocket::sendText(const QString &text) {
  if (!isConnected()) return;
  socket_->write(buildMaskedFrame(text.toUtf8(), 0x1));
}

QAbstractSocket::SocketState SimpleWebSocket::state() const { return socket_->state(); }

bool SimpleWebSocket::isConnected() const {
  return handshakeDone_ && socket_->state() == QAbstractSocket::ConnectedState;
}

void SimpleWebSocket::onSocketConnected() {
  const QByteArray key = randomKey();
  expectedAccept_ = acceptOf(key);

  QString path = url_.path(QUrl::FullyEncoded);
  if (path.isEmpty()) path = QStringLiteral("/");
  if (url_.hasQuery()) path += QLatin1Char('?') + url_.query(QUrl::FullyEncoded);

  const QByteArray hostHeader = url_.host().toUtf8() +
                                (url_.port() == -1 ? QByteArray()
                                                   : (':' + QByteArray::number(url_.port())));

  QByteArray req;
  req += "GET " + path.toUtf8() + " HTTP/1.1\r\n";
  req += "Host: " + hostHeader + "\r\n";
  req += "Upgrade: websocket\r\n";
  req += "Connection: Upgrade\r\n";
  req += "Sec-WebSocket-Key: " + key + "\r\n";
  req += "Sec-WebSocket-Version: 13\r\n";
  req += "\r\n";
  socket_->write(req);
}

void SimpleWebSocket::onReadyRead() {
  buffer_.append(socket_->readAll());
  if (!handshakeDone_) {
    finishHandshake();
    if (!handshakeDone_) return;
  }
  processFrames();
}

void SimpleWebSocket::finishHandshake() {
  const int end = buffer_.indexOf("\r\n\r\n");
  if (end < 0) return;

  const QByteArray header = buffer_.left(end);
  buffer_.remove(0, end + 4);

  const QList<QByteArray> lines = header.split('\n');
  if (lines.isEmpty() || !lines.first().contains("101")) {
    emit errorOccurred(QStringLiteral("WebSocket 握手失败: %1").arg(QString::fromUtf8(lines.value(0)).trimmed()));
    close();
    return;
  }

  QByteArray accept;
  for (const QByteArray &raw : lines) {
    const QByteArray line = raw.trimmed();
    if (line.toLower().startsWith("sec-websocket-accept:")) {
      accept = line.mid(line.indexOf(':') + 1).trimmed();
      break;
    }
  }
  if (accept != expectedAccept_) {
    emit errorOccurred(QStringLiteral("WebSocket Accept 校验失败"));
    close();
    return;
  }

  handshakeDone_ = true;
  emit connected();
}

void SimpleWebSocket::processFrames() {
  while (true) {
    if (buffer_.size() < 2) return;

    const uchar b0 = static_cast<uchar>(buffer_.at(0));
    const uchar b1 = static_cast<uchar>(buffer_.at(1));
    const bool fin = (b0 & 0x80) != 0;
    const quint8 opcode = b0 & 0x0f;
    const bool masked = (b1 & 0x80) != 0;
    quint64 payloadLen = b1 & 0x7f;
    int headerLen = 2;

    if (payloadLen == 126) {
      if (buffer_.size() < 4) return;
      payloadLen = qFromBigEndian<quint16>(reinterpret_cast<const uchar *>(buffer_.constData() + 2));
      headerLen = 4;
    } else if (payloadLen == 127) {
      if (buffer_.size() < 10) return;
      payloadLen = qFromBigEndian<quint64>(reinterpret_cast<const uchar *>(buffer_.constData() + 2));
      headerLen = 10;
    }

    const int maskLen = masked ? 4 : 0;
    if (static_cast<quint64>(buffer_.size()) < static_cast<quint64>(headerLen + maskLen) + payloadLen) {
      return;
    }

    QByteArray mask;
    if (masked) {
      mask = buffer_.mid(headerLen, 4);
    }
    QByteArray payload = buffer_.mid(headerLen + maskLen, static_cast<int>(payloadLen));
    buffer_.remove(0, headerLen + maskLen + static_cast<int>(payloadLen));

    if (masked) {
      for (int i = 0; i < payload.size(); ++i) {
        payload[i] = payload.at(i) ^ mask.at(i % 4);
      }
    }

    if (!fin && opcode != 0x0) {
      // 分片控制帧不支持；文本分片后续帧 opcode=0
    }

    switch (opcode) {
      case 0x1:  // text
        emit textMessageReceived(QString::fromUtf8(payload));
        break;
      case 0x8:  // close
        close();
        break;
      case 0x9:  // ping -> pong
        socket_->write(buildMaskedFrame(payload, 0xA));
        break;
      case 0xA:  // pong
        break;
      case 0x2:  // binary — rosbridge 不用
        break;
      default:
        break;
    }
  }
}

QByteArray SimpleWebSocket::buildMaskedFrame(const QByteArray &payload, quint8 opcode) const {
  QByteArray frame;
  frame.append(static_cast<char>(0x80 | (opcode & 0x0f)));

  const int len = payload.size();
  if (len < 126) {
    frame.append(static_cast<char>(0x80 | len));
  } else if (len <= 0xffff) {
    frame.append(static_cast<char>(0x80 | 126));
    uchar ext[2];
    qToBigEndian(static_cast<quint16>(len), ext);
    frame.append(reinterpret_cast<const char *>(ext), 2);
  } else {
    frame.append(static_cast<char>(0x80 | 127));
    uchar ext[8];
    qToBigEndian(static_cast<quint64>(len), ext);
    frame.append(reinterpret_cast<const char *>(ext), 8);
  }

  QByteArray mask(4, Qt::Uninitialized);
  for (int i = 0; i < 4; ++i) {
    mask[i] = static_cast<char>(QRandomGenerator::global()->bounded(256));
  }
  frame.append(mask);

  QByteArray masked = payload;
  for (int i = 0; i < masked.size(); ++i) {
    masked[i] = masked.at(i) ^ mask.at(i % 4);
  }
  frame.append(masked);
  return frame;
}

void SimpleWebSocket::onSocketError(QAbstractSocket::SocketError) {
  emit errorOccurred(socket_->errorString());
}

void SimpleWebSocket::onSocketDisconnected() {
  const bool was = handshakeDone_;
  handshakeDone_ = false;
  buffer_.clear();
  if (was) emit disconnected();
}
