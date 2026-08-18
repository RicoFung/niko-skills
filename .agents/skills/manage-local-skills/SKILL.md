---
name: manage-local-skills
description: 管理本地用户自定义的 Skills（/niko-skills/skills/*），包括：安装、卸载、状态检查及错误链接修复，并兼容 Windows 与 macOS。当用户要求管理本地 Skill、安装自定义 Skill、卸载 Skill、检查 Skill 链接状态或修复 Skill 链接时使用。
---

# 本地用户自定义 Skills 管理

使用 `scripts/skills.py` 管理仓库中的 Skill。必须先完成 Python 环境检查，再执行任何管理命令。始终先执行 `status`，确认目标和现有状态后再执行会改变文件系统的操作。

## Python 环境检查

在调用 `scripts/skills.py` 前，按当前操作系统依次尝试以下命令，并以首个退出码为 `0` 的命令作为后续命令中的 `<python>`：

- Windows：`python --version`、`py -3 --version`。
- macOS：`python3 --version`、`python --version`。

如果所有检测均失败，必须暂停执行并只询问：

`未检测到 Python 环境，是否允许自动安装？请回复“是”继续，回复其他内容将终止本次操作。`

等待用户明确回复。去除回复首尾空白后，仅当内容完全等于 `是` 时继续；任何其他回复都立即终止此 Skill，不执行安装或 Skill 管理命令。

用户回复 `是` 后，根据操作系统执行：

- Windows：先确认 `winget` 可用，运行 `winget search --id Python.Python`，从结果中选择版本号最高的稳定版 `Python.Python.*` 精确包 ID，再运行 `winget install --exact --id <package-id> --accept-package-agreements --accept-source-agreements`。
- macOS：先确认 `brew` 可用，再运行 `brew install python`。

如果对应的包管理器不可用，说明无法自动安装并终止此 Skill，不要擅自安装包管理器或改用其他下载渠道。

安装完成后重新执行本节开头的 Python 检测。只有检测成功后才能继续；检测仍失败时报告错误并终止。

## 命令

在仓库根目录运行：

```bash
<python> .agents/skills/manage-local-skills/scripts/skills.py status
<python> .agents/skills/manage-local-skills/scripts/skills.py install
<python> .agents/skills/manage-local-skills/scripts/skills.py uninstall --skill my-skill
```

仅在确认现有目标是错误链接时使用 `--force` 替换。不要覆盖普通文件或真实目录。

脚本默认向上查找包含 `skills/` 的仓库根目录；无法自动定位时传入 `--repository-root`。

Windows 使用目录 Junction，macOS 使用目录符号链接。卸载只移除由当前源码管理且目标匹配的链接，不删除 Skill 源码。
