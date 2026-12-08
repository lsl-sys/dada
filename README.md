# 哒哒（dada）— 键盘敲击统计桌面小工具

Windows x64 桌面小工具：后台统计键盘每个按键的敲击次数与鼠标点击
（左键 / 右键 / 中键），展示键盘热力图 + 鼠标热力、
7 天趋势、月度热力日历、热门按键排行；右下角像素风迷你浮窗 + 托盘常驻，
支持开机自启。只记**次数**，不记录输入内容与点击位置；滚轮滚动不计
（高分辨率滚轮事件量太大，计数会虚高）。数据全在本机、离线运行。

## 界面预览

| 热力图（默认奶白配色） | 趋势视图（多图表） |
|:---:|:---:|
| ![热力图](docs/screenshots/gui_tab0.png) | ![趋势视图](docs/screenshots/gui_tab1.png) |
| 月度热力日历 | 热门按键排行 |
| ![月历](docs/screenshots/gui_tab2.png) | ![排行](docs/screenshots/gui_tab3.png) |

樱花粉配色（4 套浅色系配色之一，支持自定义键帽/柱色）：

| 热力图 · 樱花粉 | 趋势 · 樱花粉 |
|:---:|:---:|
| ![樱花粉热力图](docs/screenshots/gui_theme_pink_heat.png) | ![樱花粉趋势](docs/screenshots/gui_theme_pink_trend.png) |

迷你浮窗（右下角常驻，像素风，今日敲击大数字 + 近 7 天迷你柱）：

![浮窗](docs/screenshots/floatbar.png)

## 运行

- 解压即用：双击 `dist\dada\dada.exe`（无需装 Python）。
- 开发模式：`D:\anaconda3\python.exe src\app\gui.py`（需先 `pip install PyQt6`；
  导入 PyQt6 前必须先 `import src.app.qt_env`，见文件头注释）。

## 界面说明

- 主窗口：热力图 / 趋势视图 / 月历 / 按键排行四页签；顶栏可切 6 种键盘布局、
  3 种统计范围、4 套浅色系配色，勾选开机自启。**键盘与鼠标计数全链路分开**：
  顶栏「今日：键盘 X · 鼠标 Y」，趋势卡键盘大数字 + 鼠标副行，近 7 天为
  键盘/鼠标双折线；热力图右侧有像素风小鼠标（L/R/M 分区热力着色）。
- 浮窗：今日键盘大数字（旁标鼠标数）+ 近 7 天迷你柱。**双击打开主窗，单击关闭主窗**，
  右键菜单：打开主界面 / 隐藏浮窗 / 开机自启动 / 退出。
- 托盘：显示主界面 / 浮窗（勾选显隐）/ 退出。

## 打包

`D:\anaconda3\python.exe 工具脚本\build_exe.py` → 产出 `dist\dada\`（onedir）。

## 测试

`D:\anaconda3\python.exe 测试脚本\test_m0_counter.py`
`D:\anaconda3\python.exe 测试脚本\test_m1_gui.py`（15 项，全绿）
