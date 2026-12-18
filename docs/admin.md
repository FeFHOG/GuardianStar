# 守护星云控后台

独立 ASP.NET Core 10 Razor Pages 服务。正式环境与 GuardianStar.Cloud 分开部署，管理端通过现有家属 API 读取数据和修改配置，不直接操作云端状态文件。页面统一使用北京时间。

## 本机演示

从项目根目录执行以下命令。Demo 编译时使用独立的内存处理器，自动进入模拟管理员会话，无需任何真实凭证。只在本机运行，不对外代理。重启后恢复两台示例设备及其初始数据。

~~~powershell
dotnet run --project software/GuardianStar.Admin -c Demo -p:DefineConstants=GUARDIAN_DEMO
~~~

访问 http://127.0.0.1:5188/ 。概览在页面可见、无焦点操作、无展开详情时每 30 秒刷新。点击事件名称可查看编号和可用的位置。演示版不接入实际云端。

## 正式部署

使用 Release 构建，不指定演示编译常量。先按 deployment.md 启动设备云服务。后台每个目标对应一个已绑定设备的 Cloud 实例。设备编号需唯一。服务端从环境变量或部署平台的密钥管理器读取以下设置。

| 变量 | 用途 |
|---|---|
| AdminPassword | 管理员登录密码，至少 16 个字符，单独生成 |
| Targets__0__Id | Cloud 的 DeviceId，例如 guardian-01 |
| Targets__0__Name | 页面显示名称，可选 |
| Targets__0__Url | Cloud 根地址，例如 http://127.0.0.1:5080，非回环使用 HTTPS |
| Targets__0__Token | 对应 Cloud 的 FamilyToken，不能使用设备密钥 |
| ASPNETCORE_URLS | 管理站监听地址，建议 http://127.0.0.1:5180 |

添加实例时按 1、2 递增目标索引。请勿将密钥加入源代码、前端或发布包。对外提供服务时使用 HTTPS，限制管理网络访问。当前为单管理员模式，所有配置目标对该管理员可见。登录有效期 30 分钟。

~~~powershell
dotnet publish software/GuardianStar.Admin -c Release -p:UseAppHost=false -o software/GuardianStar.Admin/bin/admin-release
Set-Location software/GuardianStar.Admin/bin/admin-release
dotnet GuardianStar.Admin.dll
~~~

发布包解压后也可在包含 wwwroot 的目录执行最后一条命令，需要 ASP.NET Core 10 运行时。访问上面配置的管理站地址。

正式环境确认告警会通知设备停止持续提醒并清除对应的场景更新。配置保存使用版本校验，冲突时重新显示最新内容。设备同步后生效。当前管理站按类型从 Cloud 逐页拉取历史告警或轨迹，再在页面内分页。大量历史数据时建议先给云端增加聚合和倒序分页能力。

## 回归测试

从项目根目录运行。测试使用临时目录、随机凭证和本机临时端口，结束后关闭测试进程。

~~~powershell
dotnet build software/GuardianStar.Cloud -c Release
dotnet build software/GuardianStar.Admin -c Release
python software/tests/admin_smoke.py
~~~
