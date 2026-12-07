cmake_minimum_required(VERSION 3.8)
project(xiaoqi_msgs)

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(std_msgs REQUIRED)
find_package(action_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "action/PerformMotion.action"
  "srv/GetMotionStatus.srv"
  "srv/InjectText.srv"
  "srv/StartListen.srv"
  "srv/GetCameraSnapshot.srv"
  "srv/SetCameraEnabled.srv"
  DEPENDENCIES std_msgs action_msgs
)

ament_export_dependencies(rosidl_default_runtime)
ament_package()
