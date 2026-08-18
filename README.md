# niko-skills

集中管理本地用户自定义 Agent Skills，并通过目录链接安装到用户全局目录。支持 Windows 和 macOS。

## 目录约定

```text
niko-skills/
├── .agents/skills/manage-local-skills/ # 本仓库专用的本地 Skill 管理工具
│   ├── SKILL.md
│   └── scripts/skills.py
├── skills/                         # 用户自定义 Skill 源码
│   └── <skill-name>/SKILL.md
├── shared/                         # 可复用的脚本、参考资料和资源
└── templates/example-skill/        # 新建 Skill 时复制的模板
```

仓库是唯一源码来源。不要在安装目录中另存一份副本；管理工具在 Windows 上创建 Junction，在 macOS 上创建目录符号链接，并直接指向本仓库。

## 快速开始

1. 从模板创建 Skill：

   ```bash
   cp -R templates/example-skill skills/my-skill
   # 编辑 skills/my-skill/SKILL.md 中的 name、description 和说明
   ```

   Windows PowerShell 也可以使用 `Copy-Item -Recurse`。

2. 检查将要安装的内容：

   ```bash
   python .agents/skills/manage-local-skills/scripts/skills.py status
   ```

3. 安装所有全局 Skill：

   ```bash
   python .agents/skills/manage-local-skills/scripts/skills.py install
   ```

   默认目标为 `~/.agents/skills`。如需改用其他扫描目录，可传入 `--global-root`。

安装后，在 Claude Code/Codex/Cursor/Trae 等工具中开启一个新任务即可加载新增 Skill。开发过程中直接编辑本仓库，链接目标会即时看到改动。

## 常用命令

```bash
# 查看全局链接状态
python .agents/skills/manage-local-skills/scripts/skills.py status

# 仅安装一个 Skill
python .agents/skills/manage-local-skills/scripts/skills.py install --skill my-skill

# 删除本工具创建的链接（不会删除 Skill 源码）
python .agents/skills/manage-local-skills/scripts/skills.py uninstall --skill my-skill

# 当同名链接指向旧位置时重新链接
python .agents/skills/manage-local-skills/scripts/skills.py install --skill my-skill --force
```

`--force` 只会替换 Junction/符号链接，不会覆盖普通文件或真实目录。

## Skill 源码

- `skills/`：存放用户自定义 Skill，例如代码审查、Git 工作流、SQL 优化。
- `shared/`：多个 Skill 共同维护的材料。Skill 若依赖这里的文件，应在自己的 `SKILL.md` 中写清路径解析规则；需要独立分发时，优先把依赖放回 Skill 自身目录。

每个 Skill 目录至少包含一个有效的 `SKILL.md`。脚本仅发现直接子目录，不会把 `shared/` 或模板误装为 Skill。

## Git 建议

正常提交 `.agents/skills/manage-local-skills/`、`skills/`、`shared/` 和 `templates/`。用户全局目录中的 `.agents/skills/<name>` 是机器相关的 Junction 或符号链接，不要把链接本身提交到仓库。
