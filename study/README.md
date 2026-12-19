# 一天读懂 Blender 的核心架构

适用版本为本仓库的 Blender 5.4.0 Alpha，提交 `d34ae7860937`。课程假定你熟悉 C++、Python、Qt、Win32 和 CMake，只接触过少量 OpenGL。一天的目标是**能独立从一个界面操作找到 C++ 实现、追到数据变化，并解释新数据怎么出现在视口**。着色器优化、Cycles 积分器、几何节点调度和 `.blend` 兼容机制可以留到需要修改对应模块时再学。

## 阅读方式

从仓库根目录运行 `code .` 打开工程。在 VS Code 中打开本页，按 `Ctrl+Shift+V` 使用内置 Markdown 预览查看 Mermaid 图。说明旁的源码链接使用仓库相对路径和 `#L行号`，例如 [creator.cc:330](../source/creator/creator.cc#L330)。

要下断点，在 Blender 工程窗口的终端里从仓库根目录运行 `code --reuse-window --goto 'source/blender/editors/mesh/editmesh_add.cc:300'`，打开本地源码并定位到立方体创建处。按 `F9` 设置断点。比较标签页路径和排查空心断点的步骤见 [第 07 章](07-practice.md#练习一-同一断点触发两次)。

正文和图中的 `WM_main()` 表示函数，括号内可以省略参数。`WM_main(C)` 展示了一处实际调用。`bContext` 是类型，`C` 是参数，`op->type->exec` 是函数指针字段，`op->type->exec(C, op)` 表示通过这个字段调用回调。Operator 的字符串 ID 用引号表示，例如 `"MESH_OT_primitive_cube_add"`。

## 八小时安排

| 时间 | 打开哪一页 | 结束时应该能做到 |
| --- | --- | --- |
| 09:00–09:30 | 安装产物自检，见下方 | 打开 Blender，切换一次物体模式与编辑模式 |
| 09:30–09:50 | [01　工程地图与模块结构](01-architecture.md) | 按职责找到源码目录，区分运行时模块与构建目标，定位 EXE 和 PDB |
| 09:50–10:05 | [02　Windows 窗口怎样创建](02-window-creation.md) | 说清 `HWND`、GHOST 窗口和 `wmWindow` 怎样关联 |
| 10:05–10:30 | [03　从 Win32 消息到 Blender 操作](03-event-dispatch.md) | 沿三条队列追踪鼠标中键，找到启动视口旋转的回调 |
| 10:30–12:00 | [04　用“添加立方体”串起 Python 和 C++](04-operator.md) | 找到菜单、Operator 注册和 C++ 回调，从菜单和 Python 各触发一次 |
| 13:00–14:30 | [05　Object、Mesh、BMesh 和依赖图](05-data.md) | 解释物体模式与编辑模式的区别，实测原始和求值后网格的顶点数 |
| 14:30–16:00 | [06　从网格到屏幕](06-viewport.md) | 说清局部、世界、视图和屏幕坐标，找到 3D 区域的绘制入口 |
| 16:00–17:30 | [07　断点与增量编译实战](07-practice.md) | 看真实调用栈，改一个默认值并确认运行结果；编译期间继续做阅读题 |
| 17:30–18:00 | [07　结业自测](07-practice.md#结业自测) | 给另一个菜单命令定位到注册、回调和几何函数 |

调试 Blender 自带的 Python 模块或自己的脚本时，见 [08　调试 Blender 内嵌 Python](08-python-debug.md)。

想了解同进程调用的实现，或在自己的 C++ 工程中嵌入 Python，见 [09　C++ 怎样嵌入 Python](09-embed-python.md)。

每段先按图读一次，再关闭文档复述并做练习。断点卡住超过 15 分钟，就先用 Python 实验和源码链接完成本段，后面留一个检查点再回来。当天时间紧时，优先完成第 04、05、07 页。

## 用现有构建开始

从仓库根目录的 PowerShell 执行：

```powershell
$blender = '..\build_windows_x64_vc17_Release\bin\Release\blender.exe'
& $blender --version
& $blender --factory-startup
```

1. 第一行把 EXE 的路径存入 `$blender`。`..` 指仓库的上一级目录。
2. `&` 执行变量里指定的程序。`--version` 让 Blender 打印版本和构建信息后退出。
3. `--factory-startup` 打开 Blender 界面并使用内置的初始场景，跳过个人保存的 `startup.blend`。

打开后选中默认立方体，鼠标停在 3D 视图上，按 `Tab` 在两种模式间切换。

- **物体模式（Object Mode）**操作整个对象。按 `G` 移动时，整个立方体一起移动。
- **编辑模式（Edit Mode）**操作当前网格的顶点、边和面。选中一个顶点再按 `G`，只移动那个顶点，立方体的形状随之改变。源码中的模式分支见 [第 05 章](05-data.md#同一个命令两种数据结果)。

`Shift+F4` 切到 Python Console，`Shift+F5` 回到 3D 视图。后续的命令都从当前仓库根目录出发。命令行实验使用单独的后台进程，示例场景保存在该进程内存中，不会写入 `.blend` 文件。

**今天要反复回答的问题**是当前这段代码在处理输入、定义操作、生成或修改数据，还是绘制结果。确认这一步后，再决定下一跳去哪一个目录。
