# 04. macOS 端执行细节、浏览器选型、独立建仓与验收测试

本指南面向 **macOS + WorkBuddy + `cua-driver` MCP（0 CDP）** 环境（适用于妻子 Mac 独立运行，以及后续他人独立建仓复刻）。

---

## 1. macOS 浏览器选型建议

| 浏览器 | 推荐度 | 原因与注意点 |
| :--- | :---: | :--- |
| **Google Chrome** | **首选** | 与 BOSS 直聘 / 智联招聘网页端兼容性最稳（附件简历、弹窗、表单渲染一致），且与 Windows 端 SOP 100% 对齐。若平时习惯用 Safari 上网，正好用 **Chrome 专号专用**做求职轻隔离。 |
| **Microsoft Edge** | **次选** | 同属 Chromium 内核，表现与 Chrome 一致，可作备用浏览器。 |
| **Safari** | **不优先** | 虽然原生 WebKit 对 macOS AX 无障碍树暴露天然较好，但国内招聘网站偶发弹窗/登录态兼容差异，不建议作为主力，仅作备选。 |

### macOS 端浏览器避坑铁律
1. **禁止点绿色按钮进入“全屏模式（Full Screen Space）”**：macOS 全屏会把浏览器移入独立桌面空间，导致 `cua-driver` 跨 Space 无法抓取或频繁切屏；应保持**普通桌面窗口铺满**（未最小化、与当前桌面同 Space）。
2. **应对 Chromium 后台 AX 树懒加载**：macOS 下 Chrome/Edge 长时间闲置在后台时，可能短暂出现 `ax_window_unresolved` 或元素不全。解法：① 保持窗口可见不最小化；② 必要时采用原生无障碍参数启动 Chrome（0 CDP）：
   ```bash
   open -a "Google Chrome" --args --force-renderer-accessibility
   ```
3. **防止休眠锁屏中断**：在黄金时段精投或 L2 巡检期间，Mac 合盖/锁屏会中断 ScreenCaptureKit 截图与交互，可临时在终端运行 `caffeinate -d` 防止亮屏休眠。
4. **平台按键与工具差异**：
   - 粘贴快捷键使用 `["cmd", "v"]`（非 Windows 的 `ctrl+v`）；
   - `bring_to_front` 仅支持 Windows，macOS 端禁止调用，直接依赖 `cua-driver` 原生 `delivery_mode: "foreground"` / `launch_app` 调度。

---

## 2. macOS `cua-driver` 安装与 WorkBuddy 接入细节

### 第一步：安装 `cua-driver` 并获取绝对路径
打开 macOS 终端运行：
```bash
/bin/bash -c "$(curl -fsSL https://cua.ai/driver/install.sh)"
which cua-driver
```
> **关键防坑**：记录 `which cua-driver` 输出的**完整绝对路径**（例如 `/usr/local/bin/cua-driver` 或 `/Users/<用户名>/.local/bin/cua-driver`）。macOS 通过图标启动的 GUI 应用（如 WorkBuddy）默认不继承终端完整 `PATH`，直接写绝对路径可彻底避免 `ENOENT` 找不到命令。

### 第二步：macOS TCC 系统权限授权（核心必做）
1. 在终端运行一次 `cua-driver permissions grant` 触发系统授权检查；
2. 打开 `系统设置 → 隐私与安全性`，在以下两项中**同时勾选授权 `CuaDriver.app` 与 `WorkBuddy.app`**（若在终端跑自检也一并勾选 `终端`）：
   - **辅助功能（Accessibility）**
   - **录屏与系统录音（Screen Recording）**
3. **完全退出并重启 WorkBuddy（`Cmd + Q`）**，TCC 权限才会真正生效。

### 第三步：写入 WorkBuddy MCP 配置
编辑 `~/.workbuddy/mcp.json`，在 `mcpServers` 中加入（把 `command` 替换为第一步查出的绝对路径）：
```json
{
  "mcpServers": {
    "cua-driver": {
      "command": "/替换为你本机的/cua-driver绝对路径",
      "args": ["mcp"]
    }
  }
}
```
保存后在 WorkBuddy 客户端刷新 MCP 或 `Cmd + Q` 重启，确认工具列表中出现 `cua-driver`。

---

## 3. 仓库接入：共用家庭私有库 vs 自己新建独立私有库

### 模式 A：共用家庭私有库（妻子直接复用 `Resume-submission`）
1. 在 Mac 上配置好 GitHub SSH Key 或 Personal Access Token（确保有私有库读写权限）；
2. 克隆仓库并切到 `candidates` 分支：
   ```bash
   git clone https://github.com/<你的用户名>/Resume-submission.git
   cd Resume-submission
   git checkout candidates
   ```
3. 复制模板目录为自己的姓名：`cp -r candidates/_template candidates/<姓名>`，填写 `profile.md`、放入简历，提交并推送 `candidates` 与合并后的 `main`。

### 模式 B：自己新建独立私有仓库（独立测试 / 他人自助复刻）
> **隐私红线**：个人求职仓库**必须设为 Private（私有）**，严禁建 Public 公开库，防止真实简历与联系方式泄露。

1. **GitHub 建仓**：在自己 GitHub 账号下新建一个空 **Private** 仓库（如 `My-Resume-Submission`）。
2. **拷贝纯净底座（严禁带入他人真实档案）**：
   只复制通用骨架文件到新目录：
   - `AGENTS.md`、`README.md`、`.gitignore`、`docs/STATUS.md`、`docs/TROUBLESHOOTING.md`
   - `delivery-method/` 整个目录
   - `candidates/README.md` 与 `candidates/_template/`（**不要复制其他人的 `candidates/<他人姓名>/`**）
3. **本地初始化三分支并推云**：
   ```bash
   cd ~/My-Resume-Submission
   git init -b main
   git remote add origin https://github.com/<你的GitHub账号>/My-Resume-Submission.git

   # 1. 初始化 main 骨架
   git add .gitignore README.md AGENTS.md docs/
   git commit -m "chore: initialize private resume-submission skeleton"

   # 2. 建立 delivery-method 分支
   git checkout -b delivery-method
   git add delivery-method/
   git commit -m "docs: add 0-CDP delivery-method SOPs"

   # 3. 建立 candidates 分支并创建本人目录
   git checkout main
   git checkout -b candidates
   cp -r candidates/_template candidates/<你的姓名>
   git add candidates/
   git commit -m "feat: add candidates template and personal profile folder"

   # 4. 合并至 main 并全量推云
   git checkout main
   git merge --no-ff delivery-method -m "merge: integrate delivery-method"
   git merge --no-ff candidates -m "merge: integrate candidates"
   git push -u origin main delivery-method candidates
   ```
4. **在 WorkBuddy 中打开该本地目录**，即可直接按 `AGENTS.md` 契约运行。

---

## 4. macOS 端独立 5 步验收测试清单（零投递、零发消息）

配置完毕后，让 WorkBuddy 按以下 5 步依次验收（全程 **0 CDP、严禁点击投递/发送**）：

1. **驱动与权限自检**：调用 `cua-driver:health_report`，确认 macOS 关键检查项全部 `pass`：
   - `tcc_accessibility: pass`
   - `tcc_screen_recording: pass`
   - `ax_capability: pass`
   - `screen_capture_capability: pass`
2. **窗口识别自检**：在 Chrome 登录 BOSS 直聘 / 智联招聘并保持普通桌面窗口可见，调用 `list_windows(app="Google Chrome")` 确认能识别窗口且不在隐藏 Space。
3. **双通道感知 + 字体反爬验证**：在 BOSS 搜索结果页调用 `get_window_state(include_accessibility_tree=true, include_screenshot=true)`，验证视觉截图可准确解码 BOSS 薪资乱码、完整提取右侧 JD 并定位 `立即沟通`（绝不点击）。
4. **无损刷新置顶验证**：进入 BOSS 在线简历页 `/web/geek/resume`，打开 `个人优势` 编辑态、不改正文点击 `完成` 并验证编辑态关闭。
5. **未读巡检 + L2 预演 + 联网背调**：进入 BOSS `/web/geek/chat` 读出未读消息并按 L2 白/灰/红规则输出预演草稿（绝不发送），并对列表中 1 家真实公司完成联网背调（核查经营异常与业务口碑）。

全部 5 项通过且 **0 调试横幅、0 滑块、0 风控弹窗**，即代表 macOS 端彻底跑通，可正式填入个人简历与 `profile.md` 上线精投。
