QT += core gui network quick quickcontrols2
CONFIG += c++17
TEMPLATE = app
TARGET = xiaoqi_client

SOURCES += \
    src/main.cpp \
    src/RosbridgeClient.cpp \
    src/SimpleWebSocket.cpp

HEADERS += \
    src/RosbridgeClient.h \
    src/SimpleWebSocket.h

RESOURCES += resources.qrc
INCLUDEPATH += $$PWD/src

win32: CONFIG += windows
macx: CONFIG += app_bundle
android: QT += androidextras
