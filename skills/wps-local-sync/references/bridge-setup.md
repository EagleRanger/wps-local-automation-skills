# 单选同步工具时的后端
复用有效的 WPS_LOCAL_AI_HOME，先确认其 .venv/Scripts/wps.exe。若缺失，请从本发行包解压目录的 skills/wps-report-workflow/vendor/wps-cli 取得同版后端，按其上级 Skill 的 references/wps-runtime.md 用 Python 3.10+ 部署。无需安装报告 Skill。新会话须重新提供环境变量或沿用用户已有配置。
使用 pwsh 执行。先做命令帮助和一次只读测试，再对明确允许的副本执行写入与重开核验。