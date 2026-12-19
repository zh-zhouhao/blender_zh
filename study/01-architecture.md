# 01　工程地图与模块结构

[返回学习路线](README.md)

在 VS Code 里从仓库根目录看 Blender，可以先回答三个问题。入口文件在哪，某项职责由哪个模块负责，以及这些模块怎样组装成当前调试的 `blender.exe`。

## 仓库根目录

以下是当前仓库的主要目录。树中的缩进就是文件在工程里的实际层次。

```text
blender/
├── CMakeLists.txt        # 顶层构建入口
├── make.bat              # Windows 下配置和启动构建的入口
├── build_files/          # CMake 辅助函数、构建配置和平台脚本
├── source/               # 应用主体
│   ├── creator/          # main()、启动参数、blender 可执行目标
│   └── blender/          # 窗口管理、编辑器、数据、求值与绘制
├── intern/               # 随工程构建的内部库和集成代码
│   ├── ghost/            # 原生窗口、输入设备和平台事件
│   └── cycles/           # Cycles 渲染器
├── extern/               # 随源码提供的第三方库
├── lib/                  # 按平台组织的预编译依赖，如 windows_x64
├── scripts/              # 随 Blender 发布的 Python 脚本
│   ├── startup/          # 启动时注册的界面、菜单和 Python 操作
│   ├── modules/          # Python 模块，包括 bpy 的脚本部分
│   └── presets/          # 键位等预设
├── assets/               # 随 Blender 分发的资产
├── release/              # 发布资源与平台集成文件
├── tests/                # C++ 和 Python 测试
└── study/                # 当前工作区的学习文档与实验脚本
```

[顶层构建入口](../CMakeLists.txt#L2498) · [应用入口](../source/creator/creator.cc#L330) · [平台库清单](../intern/CMakeLists.txt#L5) · [预编译依赖位置](../.gitmodules) · [资源安装规则](../source/creator/CMakeLists.txt#L2060)

## source/blender 里面有哪些模块

```text
source/blender/
├── windowmanager/        # WM 主循环、窗口队列、键位与 Operator 调度
├── editors/              # 用户操作和各类编辑器
│   ├── interface/        # 按钮、菜单、布局等界面组件
│   ├── screen/           # 编辑器布局与区域级回调
│   ├── space_view3d/     # 3D 视口、导航与区域绘制入口
│   ├── mesh/             # 添加立方体、网格编辑等操作
│   └── object/           # 对象创建、父子关系与模式切换等操作
├── python/               # bpy 等模块的 C/C++ 绑定
├── makesdna/             # .blend 数据用到的结构定义
├── makesrna/             # 属性、函数与 Operator 参数的描述
├── blenkernel/            # 场景、集合、对象、网格等数据的核心操作
├── blenloader/           # .blend 读取与写入
├── blenlib/              # 可复用的容器、数学等基础工具
├── bmesh/                # 可编辑网格的顶点、边、面和连接关系
├── geometry/             # 网格、曲线等几何算法
├── nodes/                # 节点系统和节点实现
├── modifiers/            # Bevel 等修改器的实现
├── depsgraph/            # 数据依赖关系和求值
├── draw/                 # 视口绘制管理、引擎与绘制缓存
│   └── engines/          # Workbench、EEVEE、Overlay 等视口引擎
├── gpu/                  # GPU 资源、着色器及 OpenGL/Vulkan 等后端
├── render/               # 渲染流程和引擎接口
└── compositor/           # 合成器
```

先按职责找目录，再看模块里的 `CMakeLists.txt` 确认有哪些源码和依赖。以添加立方体为例，菜单在 `scripts/startup/bl_ui/`，Operator 回调在 `editors/mesh/`，生成网格的算法在 `geometry/intern/`。从菜单里的 `mesh.primitive_cube_add` 也可以反查 C++ 注册名 `MESH_OT_primitive_cube_add`。 [应用模块清单](../source/blender/CMakeLists.txt#L115) · [编辑器子目录](../source/blender/editors/CMakeLists.txt#L5) · [菜单](../scripts/startup/bl_ui/space_view3d.py#L2595) · [Operator 注册](../source/blender/editors/mesh/editmesh_add.cc#L306) · [生成长方体网格](../source/blender/geometry/intern/mesh_primitive_cuboid.cc)

## 运行时模块怎样配合

```mermaid
flowchart TB
    OS["Win32 / Cocoa / Wayland / X11"] --> GHOST["GHOST<br/>原生窗口与平台事件"]
    GHOST -->|"窗口输入"| WM["WM<br/>事件、Operator、重画调度"]
    UI["Python 菜单 / bpy.ops"] -->|"Operator ID"| WM
    WM -->|"执行回调"| ED["Editors<br/>用户操作"]
    ED -->|"修改"| DATA["原始场景数据<br/>Object / Mesh / 编辑中的 BMesh"]
    DATA -->|"提供输入"| DEG["Depsgraph<br/>依赖关系与求值"]
    WM -->|"调度区域重画"| DRAW["Draw<br/>视口绘制"]
    DEG -->|"求值对象与网格"| DRAW
    DRAW --> GPU["GPU<br/>资源与后端"]
```

菜单里的 `mesh.primitive_cube_add` 和 Python 的 `bpy.ops.mesh.primitive_cube_add()` 都能找到同一个 Operator 类型。WM 调用注册的回调，编辑器根据当前模式更新数据。随后求值阶段更新受影响的数据，视口绘制使用这些结果。 [Operator 类型](../source/blender/windowmanager/WM_types.hh#L1104) · [用立方体追两个入口](04-operator.md) · [数据更新与求值](05-data.md) · [视口绘制](06-viewport.md)

### 程序入口与主循环

```text
source/creator/creator.cc → main()
├── WM_init()                   # 初始化 WM、GHOST 并读入启动布局
└── WM_main()                   # 进入图形界面的主循环
    └── 每轮循环
        ├── wm_window_events_process()  # 向平台取输入，转成窗口事件
        ├── wm_event_do_handlers()      # 处理窗口事件，调度操作
        ├── wm_event_do_notifiers()     # 分发变化通知并更新依赖图
        └── wm_draw_update()            # 重画需要更新的区域
```

[进入 WM_init](../source/creator/creator.cc#L609) · [进入 WM_main](../source/creator/creator.cc#L669) · [主循环实现](../source/blender/windowmanager/intern/wm.cc#L633)

### 从原生窗口到编辑器区域

```text
wmWindow                            # 一个 Blender 窗口及其事件队列
└── 活动工作区的 bScreen           # 窗口当前使用的布局
    ├── ScrArea（3D 视口）         # 一个编辑器位置
    │   ├── ARegion（3D 内容区）
    │   └── ARegion（标题栏等）
    └── ScrArea（Outliner 等）
```

一个原生窗口可以显示多个编辑器。WM 处理输入时根据鼠标坐标找到对应的 `ScrArea` 和 `ARegion`，Operator 则通过 `bContext` 取得当前窗口、区域及场景数据。 [活动布局](../source/blender/windowmanager/intern/wm_window.cc#L3460) · [ScrArea](../source/blender/makesdna/DNA_screen_types.h#L635) · [ARegion](../source/blender/makesdna/DNA_screen_types.h#L836) · [bContext](../source/blender/blenkernel/intern/context.cc#L66)

| 熟悉的 Qt 或 Win32 概念 | 在 Blender 里先找哪里 |
| --- | --- |
| Qt 的 QPA 平台适配层或 Win32 窗口过程 | GHOST 和具体平台后端。 [平台接口](../intern/ghost/GHOST_ISystem.hh#L24) · [Win32 窗口过程](../intern/ghost/intern/GHOST_SystemWin32.cc#L1635) |
| `QApplication::exec()` 和事件分发 | `WM_main()` 主循环及 `wm_event_do_handlers()`。 [事件处理](../source/blender/windowmanager/intern/wm_event_system.cc#L4247) |
| `QAction` 表达用户命令 | Operator 类型定义参数、可执行条件和回调，`wmOperator` 保存一次操作的实例数据。 [操作实例](../source/blender/makesdna/DNA_windowmanager_types.h#L487) |
| 窗口布局和界面组件 | 布局用 `bScreen`、`ScrArea`、`ARegion` 表示，按钮和菜单的通用实现位于 `editors/interface/`。 [布局定义](../source/blender/makesdna/DNA_screen_types.h#L95) · [界面组件](../source/blender/editors/interface/interface.cc#L2467) |

## 从源码目录找到构建目标

顶层 `CMakeLists.txt` 加入 `intern/`、`extern/` 和 `source/`，再配置 `source/creator/` 的 `blender` 可执行目标。模块的 `CMakeLists.txt` 列出源码和链接依赖。比如 WM 的目标名是 `bf_windowmanager`，网格编辑器是 `bf_editor_mesh`，GHOST 是 `bf_intern_ghost`。 [顶层目录设置](../CMakeLists.txt#L2498) · [WM 目标](../source/blender/windowmanager/CMakeLists.txt#L209) · [网格编辑目标](../source/blender/editors/mesh/CMakeLists.txt#L91) · [GHOST 目标](../intern/ghost/CMakeLists.txt#L678) · [blender 可执行目标](../source/creator/CMakeLists.txt#L344) · [链接入口](../source/creator/CMakeLists.txt#L2071)

```text
本机工程与生成目录
├── blender/                                 # VS Code 打开的源码仓库
│   └── .vscode/launch.json                  # 指定调试的 EXE 和符号搜索目录
└── build_windows_x64_vc17_Release/          # 仓库旁边的构建目录
    ├── Blender.sln                         # CMake 生成的 Visual Studio 解决方案
    ├── CMakeCache.txt                      # 构建选项与源码目录
    ├── bin/Release/blender.exe              # 实际运行的程序
    └── source/creator/Release/blender_private.pdb  # C++ 调试符号
```

断点跟着本地源码走，运行哪个版本则由 `launch.json` 的 `program` 决定。源代码改动编进对应的 EXE 后，调试器用 PDB 将运行地址对应到源码行。 [本机调试配置](../.vscode/launch.json) · [断点与增量编译实战](07-practice.md)

## 接下来沿哪条路径读

| 要追的问题 | 打开 |
| --- | --- |
| 程序启动后，Windows 窗口怎样创建，`HWND` 怎样关联到 `wmWindow`？ | [02　Windows 窗口怎样创建](02-window-creation.md) |
| 一次鼠标中键按下，怎样经过三条队列并启动视口旋转？ | [03　从 Win32 消息到 Blender 操作](03-event-dispatch.md) |
| 菜单和 Python 怎样找到同一个 C++ 操作？ | [04　用「添加立方体」串起 Python 和 C++](04-operator.md) |
| 什么数据发生变化，怎么求值并显示？ | [05　Object、Mesh、BMesh 和依赖图](05-data.md) · [06　从网格到屏幕](06-viewport.md) |
