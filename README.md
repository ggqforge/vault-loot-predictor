# VaultLootPredictor

Minecraft Java **1.21.1 / 26.1.2** 试炼密室 **普通宝库 / 不祥宝库** 掉落序列预测工具。

GitHub 仓库：<https://github.com/ggqforge/vault-loot-predictor>  
发布包（exe）：<https://github.com/ggqforge/vault-loot-predictor/releases>  
许可证：[MIT](LICENSE)

![界面截图](assets/screenshot.png)

- 输入世界种子，从第 1 次开锁开始，输出前 N 条宝库的完整物品栈（物品、数量、附魔/组件）。
- 普通宝库与不祥宝库是两条**独立**随机序列，可分别选择生成。
- 纯离线、纯计算；不联网、不依赖服务端、不读取存档。
- 交付形态：Windows 单文件 GUI 程序 `dist/VaultLootPredictor.exe`（无需安装 Python）。
- 界面中的**物品名/附魔名/药水名**使用对应版本 Minecraft 官方 `zh_cn` 语言文件（如“钻石胸甲”“荆棘 I”“剧毒之箭”），JSON 仍保留原始物品/附魔 ID。

## 使用

双击运行 `dist/VaultLootPredictor.exe`，然后：

1. 选择**目标版本**：`1.21.1` 或 `26.1.2`。
2. 选择**宝库类型**：不祥宝库或普通宝库。
3. 输入**世界种子**：
   - 64 位整数（游戏内 `/seed` 显示的值），例如 `1234567890123456789`、`-2913569254889641681`；
   - 也可输入文本种子，按 Java `String.hashCode()` 转成数值（与 Minecraft 世界创建界面的文本种子行为一致）。
4. 输入**生成条数**（1~1000，默认 20）。
5. 可选输入**查找物品**（如 `heavy_core`、`minecraft:emerald`），生成后提示首次出现在第几条、共多少个。
6. 点击**生成**，结果按宝库序号分组显示：
   - `#1 不祥宝库（3 件）`
     - `minecraft:diamond_chestplate` ×1，附魔 `thorns 1, unbreaking 2`
     - `minecraft:emerald` ×9
     - …
7. **复制文本**：复制可读文本到剪贴板；**导出 JSON**：保存结构化结果。

### 重要范围说明

- 预测从**各序列第 1 条**开始，等价于“新世界 / 尚未开启过该类宝库”。
  - 如果存档中已经开过宝库，游戏内的“下一条”不会与这里第 1 条一致。
  - 普通宝库的开启次数只推进普通序列，不推进不祥序列；反之亦然。
- 不读取 `random_sequences.dat`，不读取老存档，不处理已开次数。
- 仅支持 `1.21.1` 与 `26.1.2` 的原版数据；不支持 26.3/26.4.1 的新 schema、基岩版、模组或修改过战利品表的数据包。
- 同一宝库内，列表顺序是掉落表抽取顺序；游戏内弹出动画顺序可能不同，但物品栈内容一致。**“按开锁顺序”指第 1、2、3…次宝库开启的先后。**
- 结果与官方服务端 `/loot` 调用路径完全一致；真实宝库方块在开锁时调用同一张随机序列表。最终建议在真实存档里至少抽检一次实际开锁。

## 输出格式

### 文本/界面

- 版本、宝库类型、种子、共多少条；
- 每条宝库展开显示物品：**物品中文名**、数量、附魔/组件的中文描述（附魔等级按原版规则显示罗马数字，单级附魔不显示等级）；
- 界面中不显示 `!` 开头的“移除组件”标记（见下）；
- “复制文本”会在中文名后附上原始 ID，例如 `绿宝石 (minecraft:emerald) x9`；JSON 只保留 ID。

### JSON

```json
{
  "tool": "VaultLootPredictor",
  "tool_version": "1.0.0",
  "version": "26.1.2",
  "seed": 1234567890123456789,
  "vault": "ominous",
  "vault_label": "不祥宝库",
  "count": 8,
  "entries": [
    {
      "index": 1,
      "items": [
        {
          "id": "minecraft:diamond_chestplate",
          "count": 1,
          "components": {
            "minecraft:enchantments": {
              "minecraft:thorns": 1,
              "minecraft:unbreaking": 2
            }
          }
        }
      ]
    }
  ],
  "find": {
    "query": "emerald",
    "item": "minecraft:emerald",
    "found": true,
    "first_index": 1,
    "total_count": 49,
    "entries": [1, 2]
  }
}
```

未提供 `--find` / 界面查找时，`find` 字段不存在。

### 组件格式的版本差异（与 `/data get` 一致）

- **1.21.1**
  - `minecraft:enchantments` / `minecraft:stored_enchantments`：`{"levels": {"minecraft:thorns": 1, ...}}`
  - `set_enchantments` 把普通书变成附魔书时，会额外带有 `"!minecraft:enchantments": {}` 这个**移除组件标记**；JSON 中保留，界面显示时隐藏。
- **26.1.2**
  - 附魔组件直接是 `{ "minecraft:thorns": 1, ... }`，没有 `levels` 包装；也没有上述移除标记。
- 其他组件：
  - `minecraft:damage`：整数（损伤值）；普通宝库的盾会用到。
  - `minecraft:potion_contents`：`{"potion": "minecraft:poison"}` 等。
  - `minecraft:ominous_bottle_amplifier`：整数（0 时不写入组件，与官方服务端一致）；界面显示为 I~V 等级（amplifier+1）。
- 物品栈的 `components` 只列出显式设置/移除的组件；默认组件不展开，和 `/data get` 的物品 patch 表示一致。

## 已完成的验证

验证数据存放在 `tests/`：

- `tests/golden/parity-1.21.1.json`、`tests/golden/parity-26.1.2.json`
  - 官方服务端生成，3 个种子：`1234567890123456789`、`-2913569254889641681`、`7901234567890123456`
  - 每个版本 × 2 种宝库 × 3 个种子 × 50 条
- `tests/acceptance-report.json`：**2 版本 × 2 宝库 × 3 种子 × 50 条 = 600 条，全部通过**
- 比较内容：每条宝库的物品堆叠（id、count、完整 components，包含附魔等级、盾损伤、药水、不祥之瓶 amplifier、书的存储附魔、1.21.1 的移除组件标记等）
- 比较方式：宝库之间严格按索引顺序；同一宝库内的物品作为多重集合比较（实体迭代顺序无意义），因此覆盖的是物品栈内容与数量，不依赖游戏实体顺序
- 对拍路径：官方服务端启动 → `random reset <sequence>` → `/loot spawn` 调用对应战利品表 → `data get entity @s Item` 读取每个掉落物实体
- 官方服务端：
  - 1.21.1（jar SHA-256 `e3bc55693e93cda0188f2e60aea28113fc647c5e85a15fa3d1b347349231b4bb`）
  - 26.1.2（jar SHA-256 `cd47e7c38328f64768fd17af8fcd8b22496b40b63d4ffee81e71ae059fedcb42`）
- PRNG 还单独验证了：
  - 初值状态公式 / MD5 两半顺序 / Xoroshiro128++；
  - `nextInt(bound)` 的 Lemire 拒绝采样（30 次抽取触发 6 次拒绝，全部一致）；
  - `nextFloat()` 24 位取位与 `random_chance` 阈值行为；
  - 1.21.1 与 26.1.2 服务端相同的随机数流。

> 说明：对拍传入的是官方服务端的战利品表调用路径（`/loot spawn` + 实体 NBT），不是让真人进游戏手动开真实宝库。宝库相关这些战利品表不依赖玩家/位置/手持物参数；但如需要最高级别的端到端确认，建议再做一次真实存档开锁抽检。

### 复跑

```bash
# 1) 核心随机数单测（不需要服务端）
python tests/test_core.py

# 2) 用已保存的 golden 数据做 600 条验收对比（不需要服务端）
python tools/run_acceptance.py

# 3) 重新用官方服务端生成 golden（需要 Java 21/25 与官方 server.jar）
#    路径在 tools/parity_server.py 顶部的 VERSION_CONFIG 中配置
python tools/parity_server.py --count 50

# 4) exe 自检（不弹窗，写出 JSON）
dist/VaultLootPredictor.exe --selftest tests/exe-selftest.json
```

## 项目结构

```text
vault-loot-predictor/
├─ dist/VaultLootPredictor.exe      # 单文件 Windows GUI 程序（约 9.7 MiB）
├─ vault_loot.py                    # 入口：默认启动 GUI；--selftest 用于自动化
├─ vaultloot/
│  ├─ prng.py                       # Xoroshiro128++ / RandomSequence / nextInt / nextFloat
│  ├─ data.py                       # 版本数据加载、附魔定义、标签解析
│  ├─ enchant.py                    # 附魔台/战利品附魔算法
│  ├─ loot.py                       # 战利品表解释器（池、条件、权重、函数）
│  ├─ lang.py                       # 官方 zh_cn 翻译：物品/附魔/药水显示
│  ├─ seeds.py                      # 种子解析（64 位整数 / Java String.hashCode）
│  ├─ api.py                        # GUI/CLI 共用的预测入口
│  ├─ cli.py                        # 开发用命令行
│  └─ gui.py                        # Tkinter 界面
├─ data/1.21.1, data/26.1.2         # 从对应客户端 jar 解出的原版数据
├─ tests/                           # 单测、golden、服务端日志、验收报告
├─ tools/                           # 数据提取、对拍、验收、截图/布局检查脚本
├─ assets/                          # 图标与界面截图
├─ build_exe.py                     # PyInstaller 构建脚本
└─ VaultLootPredictor.spec          # 自动生成的打包配置
```

## 构建

环境：Windows，Python 3.9+（含 tkinter），PyInstaller。

```bash
python tools/extract_data.py     # 重新从本机客户端 jar 解出 data/（路径在脚本顶部）
python build_exe.py              # 生成 dist/VaultLootPredictor.exe
```

`tools/extract_data.py` 默认读取本机的 Minecraft 客户端 jar 与 assets 资源索引（含官方 `zh_cn.json`）；换机器时修改脚本顶部的 `JARS`、`ASSET_ROOT`、`ASSET_INDEXES` 即可。
`build_exe.py` 使用 `--onefile --windowed --icon assets/vaultloot.ico --add-data data;data --add-data assets;assets`。

## 数据来源与合规

- 数据来自本机已安装的 Minecraft Java 客户端 jar 与官方资源包：
  - 1.21.1：DataVersion 3955，jar 内 224 个数据文件（13 张试炼密室宝箱战利品表、42 个附魔定义、147 个物品标签、22 个附魔标签）
  - 26.1.2：DataVersion 4790，jar 内 285 个数据文件（13 张表、43 个附魔定义、207 个物品标签、22 个附魔标签）
  - 中文语言文件：`minecraft/lang/zh_cn.json`，分别来自资源索引 `17`（1.21.1）与 `30`（26.1.2），随程序打包在 `data/<version>/lang/zh_cn.json`
- 版本清单、jar SHA-256、语言文件来源 SHA-1 见 `data/<version>/manifest.json`。
- 数据与游戏机制归 Mojang / Microsoft 所有；本工具仅用于个人离线查询，请遵守 Minecraft EULA。程序不包含在线验证、不联网。

## 已知限制

1. 不读取老存档、`random_sequences.dat` 或已开次数；始终从第 1 条开始。
2. 仅支持 `1.21.1` 与 `26.1.2` 的原版宝库表；不包含 26.3+ 的战利品表新 schema。
3. 不支持基岩版（基岩版同种子掉落不稳定）。
4. 不支持模组、插件或数据包修改后的战利品表；这类世界的结果需要以实际数据包为准。
5. 官方对拍使用服务端 `/loot spawn` 调用路径；真实宝库动画/实体顺序不做逐帧模拟。
6. 中文名称严格取自目标版本的官方 `zh_cn.json`；部分原版物品本身只显示通用译名（例如锻造模板显示“锻造模板”、旗帜图案显示“旗帜图案”、音乐唱片显示“音乐唱片”），与游戏内文本一致。

## 许可证

本仓库的原创代码采用 [MIT License](LICENSE)。

`data/` 中从 Minecraft 客户端提取的战利品表、附魔定义、标签和官方语言文件等游戏数据，以及 `dist/` 与 Release 中打包了这些数据的 exe，其游戏数据部分归 Mojang / Microsoft 所有，**不属于 MIT 许可范围**，请按 Minecraft EULA 使用。
