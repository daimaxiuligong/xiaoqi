cmake_minimum_required(VERSION 3.16)
project(xiaoqi_client VERSION 0.2.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_AUTOMOC ON)
set(CMAKE_AUTORCC ON)

# QML 跨端：Windows / macOS / Linux / Android / iOS（QGroundControl 同路线）
# WebSocket 自实现，不依赖 QtWebSockets
find_package(Qt6 REQUIRED COMPONENTS Core Gui Network Quick QuickControls2)

qt_add_executable(xiaoqi_client
  src/main.cpp
  src/RosbridgeClient.cpp
  src/RosbridgeClient.h
  src/SimpleWebSocket.cpp
  src/SimpleWebSocket.h
  resources.qrc
)

target_include_directories(xiaoqi_client PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)

target_link_libraries(xiaoqi_client PRIVATE
  Qt6::Core
  Qt6::Gui
  Qt6::Network
  Qt6::Quick
  Qt6::QuickControls2
)

set_target_properties(xiaoqi_client PROPERTIES
  WIN32_EXECUTABLE TRUE
  MACOSX_BUNDLE TRUE
)

if(ANDROID)
  set_property(TARGET xiaoqi_client PROPERTY QT_ANDROID_PACKAGE_SOURCE_DIR
               "${CMAKE_CURRENT_SOURCE_DIR}/android")
endif()

install(TARGETS xiaoqi_client
  BUNDLE DESTINATION .
  RUNTIME DESTINATION bin
)
