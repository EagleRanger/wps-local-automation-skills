# WPS 本地自动化与报告排版

用于 WPS Writer、Calc 和 Impress 的两个 Skill，提供本地操作、报告排版和并发会话管理。随包提供可迁移的 wps-cli 后端。

[下载最新正式安装包](https://github.com/EagleRanger/wps-local-automation-skills/releases/latest) · [查看所有版本](https://github.com/EagleRanger/wps-local-automation-skills/releases) · [下载 2026-12-12 固定实现源码](https://github.com/EagleRanger/wps-local-automation-skills/archive/8f5afd6df90908a815a9109ef26e5d385538027c.zip)

请选择发布页 **Assets** 中以 `wps-local-automation-skills-v` 开头的 ZIP，按该版本说明核对 SHA-256。GitHub 自动生成的 Source code 用于查看源码。上方固定源码对应 [8f5afd6](https://github.com/EagleRanger/wps-local-automation-skills/commit/8f5afd6df90908a815a9109ef26e5d385538027c)，与本次更新的安装器和两个 Skill 文件一致。

## 2026-12-12 更新

- 安装前统一检查所有选中的 Skill。任一目录有冲突，整批停止，已有文件保持原样。
- 截图、OCR 和模拟输入需要本次任务明确授权。
- 单独安装同步工具时可参考[后端接入指引](skills/wps-local-sync/references/bridge-setup.md)。两份调用脚本使用 PowerShell 7。报告工作流清单已核对 58 个文件。

<!-- project-support:start -->
> 如果本项目对你或你的 AI 开发有帮助，下载使用或借鉴后，欢迎点个 [Star](https://github.com/EagleRanger/wps-local-automation-skills) 支持，也让更多有同类需求的人找到它。
<!-- project-support:end -->

这是独立的软件自动化项目，源文件、安装包和版本在本仓库分别维护。总合集只提供[项目分类索引](https://github.com/EagleRanger/windows-app-automation-skills)，不替代本仓库。

## 包含内容

- [wps-local-sync](skills/wps-local-sync/SKILL.md)
- [wps-report-workflow](skills/wps-report-workflow/SKILL.md)

## 安装与验证

以 v1.0.1 为例，在 PowerShell 7 中用 `Get-FileHash -Algorithm SHA256 -LiteralPath '.\wps-local-automation-skills-v1.0.1-20261212.zip'` 核对下载文件。解压到新目录，进入包含 `install.ps1` 的目录。v1.0.1 安装包可在解压后核对清单，再预览安装。

```powershell
python -B .\verify_distribution.py
pwsh -File .\install.ps1 -All -WhatIf
```

确认清单返回 `"verified": true` 且预览没有冲突后，执行 `pwsh -File .\install.ps1 -All`。安装器默认复制到用户目录下的 `.codex\skills`。可用 `-Skill wps-local-sync` 或 `-Skill wps-report-workflow` 替换 `-All` 单独安装。相同版本重复安装会跳过内容一致的目录。

### 从 v1.0.0 升级与回滚

1. 暂停使用这两个 Skill。在全新的目录试装，例如 `pwsh -File .\install.ps1 -All -Destination "$HOME\wps-check-1.0.1"`。确认两个目录和各自的 `SKILL.md` 完整。
2. 保留原有配置、资料与后端。将原安装目录中的 `wps-local-sync` 和 `wps-report-workflow` 分别备份到技能搜索路径之外，核对备份后再移出旧目录。若只安装了一个组件，只操作该组件。不要强制覆盖，也不要移动整个 skills 目录。
3. 再次预览并安装到原目标位置。若中途失败或需要回滚，保留新版目录并将其移到其他位置，确认目标路径空闲后把原备份放回。核对文件摘要，重新加载 Skill。

## 使用条件与边界

需要 PowerShell 7、Python 3.10 或更高版本及 WPS。安装器只复制所选 Skill。请在独立 Python 环境中部署随附的 wps-cli 后端，并按[环境说明](skills/wps-report-workflow/references/wps-runtime.md)设置 `WPS_LOCAL_AI_HOME`。离线安装验收不包括接收方的 WPS 连接、实际写入或重开验证。操作时请保护已有文件与窗口。

## 来源、许可与贡献

见 [分项许可与来源](LICENSES.md)，以及各 Skill 保留的第三方说明。本包不含账号、密码、API 密钥、Cookie、生产图纸、私人日志和本机缓存。

EagleRanger 提出需求和验收；OpenAI Codex 协助整理、包装与校审。此次更新保留原有 WPS 控制逻辑。
