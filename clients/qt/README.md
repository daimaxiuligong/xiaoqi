# 小栖 Qt 控制台

依赖：Qt 6（Core/Gui/Widgets/Network/WebSockets）

```bash
cmake -B build -DCMAKE_PREFIX_PATH=/path/to/Qt/6.x/gcc_64
cmake --build build
./build/xiaoqi_client
```

连接 `ws://<板子IP>:9090`。动作表优先读取 `../shared/actions.json`。
