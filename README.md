# WPS 本地自动化与报告排版

## 2026-12-12 · snapshot-20261212-r1

[下载本次 Git 源码 ZIP](https://github.com/EagleRanger/wps-local-automation-skills/archive/refs/heads/main.zip) · [历史正式包 v1.0.0](https://github.com/EagleRanger/wps-local-automation-skills/releases/tag/v1.0.0)

- 截图、OCR 和模拟输入需要本次任务明确授权，不能沿用发布者的授权。
- 安装前一次检查所有选中项，存在冲突时不提前复制。先在解压后的项目根运行 `pwsh -File ./install.ps1 -All -WhatIf`，核对后再去掉 `-WhatIf`。
- 单装同步工具可参考[后端接入](skills/wps-local-sync/references/bridge-setup.md)。两份调用脚本均需 PowerShell 7。报告工作流清单已复核全部 58 个文件。
- 已核验离线安装与冲突、重复安装和后端缺失的处理。实际 WPS 连接、写入及重开仍需在接收方电脑验收。

WPS 本地自动化 Skill：Writer / Calc / Impress 操作、报告排版、会话准入与并发租约；含可迁移 wps-cli 后端。

<!-- project-support:start -->
> 如果本项目对你或你的 AI 开发有帮助，下载使用或借鉴后，欢迎点个 [Star](https://github.com/EagleRanger/wps-local-automation-skills) 支持，也让更多有同类需求的人找到它。
<!-- project-support:end -->

这是独立的软件自动化项目，源文件、安装包和版本在本仓库分别维护。总合集只提供[项目分类索引](https://github.com/EagleRanger/windows-app-automation-skills)，不替代本仓库。

## 包含内容

- [wps-local-sync](skills/wps-local-sync/SKILL.md)
- [wps-report-workflow](skills/wps-report-workflow/SKILL.md)

## 下载与安装

使用本页上方的 Git 源码 ZIP，解压并核对预览后，在项目根执行下列命令。

```powershell
pwsh -File .\install.ps1 -All
```

安装器只复制本仓库的 2 个 Skill，可通过 `-Skill` 选装或 `-Destination` 指定目录。
相同内容重复安装不变，已有不同版本拒绝覆盖；`-WhatIf` 仅预览。不启动应用、不登录、不修改其他 Skill，不自动安装软件、后端或大模型。

## 使用条件与边界

随包提供 wps-cli 后端与 MIT 许可证。安装器仅复制 Skill；自行创建隔离 Python 环境、安装后端，并为两个 Skill 设置 WPS_LOCAL_AI_HOME。真实软件连接需接收方另行验收。

保留原 Skill 里的实测版本和失败边界；迁移包安装通过不等于接收方电脑已完成真实应用连接或业务验收。仅在当前用户授权范围内操作，保护已有文件与窗口。

## 来源、许可与贡献

见 [分项许可与来源](LICENSES.md)，以及各 Skill 保留的第三方说明。本包不含账号、密码、API 密钥、Cookie、生产图纸、私人日志和本机缓存。

EagleRanger 提出需求和验收；OpenAI Codex 协助整理、包装与校审。控制逻辑沿用已审查版本，本次只拆分发布结构。
