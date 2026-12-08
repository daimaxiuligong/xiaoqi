# 小栖伙伴控制台（Qt Quick）

跨端原生客户端：Windows / macOS / Linux / Android / iOS（Qt Creator 选对应 Kit）。

- 页面：**操控 / 动作 / 对话 / 诊断**
- 主题：默认浅色，顶栏可切深色
- 语言：顶栏 **中文 / EN**
- 不依赖 QtWebSockets（自带 SimpleWebSocket）

## 打开

Qt Creator → 打开 `CMakeLists.txt` 或 `xiaoqi_client.pro`（不要打开仓库根目录）。

需要模块：`Core Gui Network Quick QuickControls2`。

Android 明文局域网视频已在 `android/AndroidManifest.xml` 打开 `usesCleartextTraffic`。

## 命令行示例

```bash
cmake -B build -DCMAKE_PREFIX_PATH=<Qt6路径>
cmake --build build
```
