# pi-coc-kp-host

中文 Call of Cthulhu 风格跑团的 Pi 包：开团/备团/车卡三个守秘人（KP）工作流技能，加上掷骰、检定与场景配乐脚本。

## 包含什么

| 类型 | 资源 | 说明 |
| --- | --- | --- |
| Skill | `skills/coc-prepare/` | 备团工作流：模组导入与提取、守秘人索引、玩家可见材料、音乐提示表、持久战役文件夹 |
| Skill | `skills/coc-investigator/` | 车卡工作流：按 CoC 7e 掷骰生成完整中文调查员卡或 NPC 队友卡并落盘 |
| Skill | `skills/coc-start/` | 开团/续团工作流：单拍叙事、检定、氛围循环，内联战斗与理智规则 |
| Skill | `skills/coc-game-system/` | 核心系统：技能检定与难度等级、奖励/惩罚骰、对抗检定、幕间成长 |
| Skill | `skills/coc-melee-rules/` | 近战：战斗轮流程、反击与闪避、战技、护甲数值表 |
| Skill | `skills/coc-firearm-rules/` | 射击：射击难度与调整、全自动与点射、伤害类型表 |
| Skill | `skills/coc-chase-rules/` | 追逐：建立追逐、险境与障碍、载具速度表、交通事故表 |
| Skill | `skills/coc-sanity-rules/` | 理智：疯狂发作与总结症状、治疗检定、习惯恐惧 |
| Skill | `skills/coc-magic-rules/` | 魔法：神话典籍、学习与释放法术、魔法值、POW 增长 |
| Extension | `extensions/system-prompt.ts` | 覆写系统提示词 |

## 安装

本地安装：

```bash
pi install ./pi-coc-kp-host -l     # -l 写入项目级 .pi/settings.json
pi install ./pi-coc-kp-host        # 不加 -l 写入用户级 ~/.pi/agent/settings.json
```

发布后可走 npm 或 git：

```bash
pi install npm:pi-coc-kp-host
pi install git:github.com/you/pi-coc-kp-host@v0.1.0
```

安装后在会话里运行 `/reload` 让资源生效。
