# DAIBLOS CORE（原名《交错战线》/CrossCore）Mac 启动兼容性反馈

## 现象

DAIBLOS CORE（原名《交错战线》/CrossCore）iPad 版 3.5.1（45）在 Apple
芯片 Mac 上直接运行时，多次卡在启动界面。实际运行环境为 macOS 27.2.1，客户端使用 Unity
2022.3.62f2c1 与 IL2CPP。

## 已验证的现场证据

对未修改的客户端进行多次进程采样，主线程重复出现以下等待：

```text
UnityFramework
  -> AudioOutputUnitStop
  -> AQMixEngine_Base::RemoveRunningClient
  -> AQMixEngine_Base::DevLock
  -> __ulock_wait2
```

同一时间，CRI Server Manager 位于 `AudioOutputUnitStart` 的音频图连接流程，
音频输出线程等待 UnityFramework 内部互斥锁。这个结果支持音频初始化或状态
切换发生锁等待，但目前还不能单独确认具体代码行。

客户端的 Unity AudioManager 已经配置为禁用 Unity 标准音频
（`m_DisableAudio = true`）。

## 更新服务器检查

客户端 `MJEnv.txt` 中的主、备用服务器列表地址，在直连、系统代理和原生
`URLSession` 测试中均返回 HTTP 200：

```text
https://cdn.megagamelog.com/cross/release/sl.json
https://cdn2.megagamelog.com/cross/release/sl.json
```

这些检查不能覆盖全部资源、登录服务或所有网络环境。

## 本地兼容实验结果

在用户自己的 App Store 安装副本上组合测试了以下调整：

- 使用本地最小启动器加载原客户端自带的 UnityFramework；
- 将副本的运行平台标记改为 Mac Catalyst；
- 将启动器的部署与 SDK 标记调整为旧式兼容值；
- 关闭 CRIWARE 的 `enableSonicSync` 与 `iosEnableSonicSync`。

调整后的副本显示首次协议页面，接受协议后进入资源更新界面，并观察到下载
进度达到 2.34%。尚未验证登录、战斗、支付和长时间运行。

## 请求官方核查

请在 Apple 芯片 Mac 的 iPad App 运行环境和 PlayCover/侧载环境中复现，重点
检查：

1. CRIWARE Atom 初始化和停止时的线程锁顺序；
2. 应用启动、窗口建链、前后台切换与音频会话的时序；
3. SonicSYNC 在 Mac 音频后端的兼容性；
4. 是否可以在识别 Mac 运行环境后关闭 SonicSYNC，并用正式调试构建完成单变量
   对照。

若确认问题来自客户端兼容性，建议在客户端修复，或提供经过验证的 Mac 运行
支持。

## 请勿混淆的实验错误

本地制作测试启动器时曾使用过新的 SDK 标记，触发
`UIScene life cycle is required` 并立即闪退。该闪退来自测试启动器，已经
修正，不应作为原版卡加载的根因证据。
