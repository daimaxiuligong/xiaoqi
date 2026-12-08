#include <QFile>
#include <QGuiApplication>
#include <QJsonDocument>
#include <QJsonObject>
#include <QQmlApplicationEngine>
#include <QQmlContext>
#include <QQuickStyle>
#include <QVariant>

#include "RosbridgeClient.h"

static QVariantMap loadActionsMap() {
  QFile f(QStringLiteral(":/actions.json"));
  if (!f.open(QIODevice::ReadOnly)) return {};
  const QJsonDocument doc = QJsonDocument::fromJson(f.readAll());
  return doc.object().toVariantMap();
}

int main(int argc, char *argv[]) {
  QGuiApplication app(argc, argv);
  app.setOrganizationName(QStringLiteral("Xiaoqi"));
  app.setApplicationName(QStringLiteral("XiaoqiCompanion"));
  QQuickStyle::setStyle(QStringLiteral("Basic"));

  RosbridgeClient bridge;
  const QVariantMap actionsMap = loadActionsMap();

  QQmlApplicationEngine engine;
  engine.rootContext()->setContextProperty(QStringLiteral("bridge"), &bridge);
  engine.rootContext()->setContextProperty(QStringLiteral("actionsPayload"), actionsMap);

  const QUrl url(QStringLiteral("qrc:/qml/Main.qml"));
  QObject::connect(
      &engine, &QQmlApplicationEngine::objectCreationFailed, &app, []() { QCoreApplication::exit(-1); },
      Qt::QueuedConnection);
  engine.load(url);
  return app.exec();
}
