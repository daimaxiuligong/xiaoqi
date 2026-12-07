cmake_minimum_required(VERSION 3.16)
project(xiaoqi_client VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_AUTOMOC ON)
set(CMAKE_AUTORCC ON)
set(CMAKE_AUTOUIC ON)

find_package(Qt6 REQUIRED COMPONENTS Core Gui Widgets Network WebSockets)

# Network 用于拉取 MJPEG/snapshot 视频帧

qt_add_executable(xiaoqi_client
  src/main.cpp
  src/MainWindow.cpp
  src/MainWindow.h
  src/RosbridgeClient.cpp
  src/RosbridgeClient.h
  resources.qrc
)

target_link_libraries(xiaoqi_client PRIVATE
  Qt6::Core
  Qt6::Gui
  Qt6::Widgets
  Qt6::Network
  Qt6::WebSockets
)

install(TARGETS xiaoqi_client RUNTIME DESTINATION bin)
