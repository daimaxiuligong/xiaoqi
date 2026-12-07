## 改动

<!-- 一个句子说明为什么改。 -->

## 范围

<!-- 勾选实际碰到的目录。多选时说明为何不能拆开。 -->

- [ ] `xiaoqi_msgs`
- [ ] `xiaoqi_motion`
- [ ] `xiaoqi_agent`
- [ ] `xiaoqi_vision` / bringup
- [ ] `clients/web` 或 `clients/qt`
- [ ] 文档

## 契约

- [ ] 没有重命名现有 ROS 话题、服务、Action、动作 id、`mem_profile` 取值
- [ ] 若必须新增接口：已改 `docs/architecture.md`，且 Web 与 Qt 一致
- [ ] 没有把密钥或 `scripts/xiaoqi.env` 放进提交

## 验证

```text
py -3 scripts/smoke.py
```

结果：<!-- 贴上含 SMOKE_OK 的一行，或说明无法运行的原因 -->
