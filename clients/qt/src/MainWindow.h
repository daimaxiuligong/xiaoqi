#pragma once

#include <QMainWindow>
#include <QByteArray>
#include <QHash>
#include <QJsonObject>
#include <QString>

#include "RosbridgeClient.h"

class QLineEdit;
class QLabel;
class QPlainTextEdit;
class QStackedWidget;
class QTimer;
class QNetworkAccessManager;
class QPushButton;
class QDialog;
class QScrollArea;
class QWidget;

class MainWindow : public QMainWindow {
  Q_OBJECT
public:
  explicit MainWindow(QWidget *parent = nullptr);

private:
  void appendLog(const QString &line);
  void refreshVideoFromHttp();
  void renderStatus(bool connected);
  void setPage(int index);
  void rebuildMotionGrid(const QString &query, const QString &group);
  void openConnectDialog();
  void openSettingsDialog();
  void openEstopDialog();
  void openActionDialog(const QString &id, const QString &label, const QJsonObject &defaults);
  QString cameraHttpBase() const;
  QString appStyle() const;

  RosbridgeClient client_;
  QStackedWidget *stack_ = nullptr;
  QHash<QString, QPushButton *> navButtons_;

  QLineEdit *urlEdit_ = nullptr;
  QLineEdit *chatEdit_ = nullptr;
  QLineEdit *mjpegEdit_ = nullptr;
  QLineEdit *motionSearch_ = nullptr;
  QLabel *liveTag_ = nullptr;
  QLabel *stDialog_ = nullptr;
  QLabel *stMotion_ = nullptr;
  QLabel *stEmotion_ = nullptr;
  QLabel *stCamera_ = nullptr;
  QLabel *homeLink_ = nullptr;
  QLabel *homeMotion_ = nullptr;
  QLabel *homeDialog_ = nullptr;
  QLabel *hudDialog_ = nullptr;
  QLabel *hudMotion_ = nullptr;
  QLabel *hudEmotion_ = nullptr;
  QLabel *hudCamera_ = nullptr;
  QLabel *videoLabel_ = nullptr;
  QPlainTextEdit *logView_ = nullptr;
  QWidget *motionGridHost_ = nullptr;
  QTimer *httpVideoTimer_ = nullptr;
  QNetworkAccessManager *net_ = nullptr;
  qint64 lastFrameMs_ = 0;
  bool connected_ = false;
  QString dialog_ = QStringLiteral("—");
  QString motion_ = QStringLiteral("—");
  QString emotion_ = QStringLiteral("—");
  QString camera_ = QStringLiteral("—");
  QString motionGroup_ = QStringLiteral("全部");
};
