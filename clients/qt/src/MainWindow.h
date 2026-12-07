#pragma once

#include <QMainWindow>
#include <QByteArray>

#include "RosbridgeClient.h"

class QLineEdit;
class QLabel;
class QPlainTextEdit;
class QGridLayout;
class QTimer;
class QNetworkAccessManager;

class MainWindow : public QMainWindow {
  Q_OBJECT
public:
  explicit MainWindow(QWidget *parent = nullptr);

private:
  void appendLog(const QString &line);
  void buildActionButtons(QGridLayout *grid);
  void refreshVideoFromHttp();
  void renderStatus(bool connected);
  QString cameraHttpBase() const;

  RosbridgeClient client_;
  QLineEdit *urlEdit_ = nullptr;
  QLineEdit *chatEdit_ = nullptr;
  QLineEdit *mjpegEdit_ = nullptr;
  QLabel *liveTag_ = nullptr;
  QLabel *stDialog_ = nullptr;
  QLabel *stMotion_ = nullptr;
  QLabel *stEmotion_ = nullptr;
  QLabel *stCamera_ = nullptr;
  QLabel *videoLabel_ = nullptr;
  QPlainTextEdit *logView_ = nullptr;
  QTimer *httpVideoTimer_ = nullptr;
  QNetworkAccessManager *net_ = nullptr;
  qint64 lastFrameMs_ = 0;
  bool connected_ = false;
  QString dialog_ = QStringLiteral("—");
  QString motion_ = QStringLiteral("—");
  QString emotion_ = QStringLiteral("—");
  QString camera_ = QStringLiteral("—");
};
