# 02　Windows 窗口怎样创建

[返回工程地图](01-architecture.md) · [返回学习路线](README.md)

Blender 启动时先注册 Win32 窗口类，再为启动布局中的 `wmWindow` 创建原生窗口。创建过程中，Windows 会用注册的窗口过程发送 `WM_NCCREATE`。等创建调用返回，Blender 再把 `HWND`、GHOST 窗口与 `wmWindow` 关联起来。

## 启动时注册窗口类，创建并关联窗口

```text
main()
└── WM_init()
    ├── wm_ghost_init()                    # 建立平台系统和 WM 的事件入口
    │   ├── new GHOST_CallbackEventConsumer(ghost_event_proc, C)
    │   │   └── 保存回调与 bContext，供派发时使用
    │   ├── GHOST_ISystem::createSystem()
    │   │   ├── new GHOST_SystemWin32()    # 选用 Windows 平台后端
    │   │   └── GHOST_SystemWin32::init()
    │   │       ├── wc.lpfnWndProc = s_wndProc  # 指定此窗口类的消息入口
    │   │       └── RegisterClassW(&wc)         # 注册 GHOST_WindowClass
    │   └── g_system->addEventConsumer()  # 把消费者加入 GHOST 派发列表
    └── wm_homefile_read_ex()             # 读取启动文件及其窗口配置
        └── WM_check()
            └── wm_window_ghostwindows_ensure()  # 逐个检查 wmWindow
                └── wm_window_ghostwindow_ensure()
                    └── wm_window_ghostwindow_add()  # 缺少原生窗口时才创建
```

[main 进入 WM_init](../source/creator/creator.cc#L609) · [注册 GHOST 回调](../source/blender/windowmanager/intern/wm_window.cc#L2323) · [选择 Win32 后端](../intern/ghost/intern/GHOST_ISystem.cc#L158) · [注册窗口类](../intern/ghost/intern/GHOST_SystemWin32.cc#L630) · [读取启动文件](../source/blender/windowmanager/intern/wm_init_exit.cc#L302) · [读取后检查窗口](../source/blender/windowmanager/intern/wm_files.cc#L1575) · [逐窗检查](../source/blender/windowmanager/intern/wm_window.cc#L1243)

```text
wm_window_ghostwindow_add()  # 为现有的 wmWindow 建立原生窗口
├── g_system->createWindow() → GHOST_SystemWin32::createWindow()
│   └── GHOST_WindowWin32::GHOST_WindowWin32()
│       ├── CreateWindowExW(extended_style, s_windowClassName, ...)
│       │   # 按已注册的 GHOST_WindowClass 创建 HWND
│       │   ├── s_wndProc(..., WM_NCCREATE, ...)   # Windows 在返回前同步调用
│       │   │   ├── 尝试 EnableNonClientDpiScaling()，例如缩放标题栏
│       │   │   ├── GetWindowLongPtr(hwnd, GWLP_USERDATA)  # 此时取不到 GHOST 窗口
│       │   │   └── DefWindowProcW()                # 交给 Windows 默认处理
│       │   └── 返回 HWND，构造函数将其存入 h_wnd_
│       └── SetWindowLongPtr(h_wnd_, GWLP_USERDATA, this)   # HWND → GHOST_WindowWin32*
├── win->runtime->ghostwin = ghost_window         # wmWindow → GHOST 窗口
└── ghost_window->setUserData(win)                 # GHOST 窗口 → wmWindow*
```

[WM 创建窗口](../source/blender/windowmanager/intern/wm_window.cc#L1042) · [Win32 窗口构造](../intern/ghost/intern/GHOST_SystemWin32.cc#L275) · [创建 HWND](../intern/ghost/intern/GHOST_WindowWin32.cc#L109) · [处理 WM_NCCREATE](../intern/ghost/intern/GHOST_SystemWin32.cc#L1649) · [窗口对象尚未关联](../intern/ghost/intern/GHOST_SystemWin32.cc#L2394) · [存入 GHOST 窗口指针](../intern/ghost/intern/GHOST_WindowWin32.cc#L176) · [存入 wmWindow 指针](../source/blender/windowmanager/intern/wm_window.cc#L1066)

## 从窗口句柄找到 Blender 窗口

- `HWND` 是 Windows 窗口句柄。`GWLP_USERDATA` 保存 `GHOST_WindowWin32 *`，让窗口过程能从句柄找到 GHOST 窗口。
- `wmWindow` 在 `runtime->ghostwin` 中保存 GHOST 窗口。GHOST 窗口通过自己的 `UserData` 保存对应的 `wmWindow *`，供后续事件派发查找目标窗口。

[写入 HWND 的用户数据](../intern/ghost/intern/GHOST_WindowWin32.cc#L176) · [关联 wmWindow 与 GHOST 窗口](../source/blender/windowmanager/intern/wm_window.cc#L1066) · [派发时查找 wmWindow](../source/blender/windowmanager/intern/wm_window.cc#L1850)

```mermaid
sequenceDiagram
    participant WM as Blender WM
    participant G as GHOST Win32
    participant W as Windows
    WM->>G: wm_ghost_init() 创建 GHOST 系统
    G->>W: RegisterClassW() 注册 s_wndProc
    WM->>G: createWindow() 为 wmWindow 创建窗口
    G->>W: CreateWindowExW()
    W->>G: 同步调用 s_wndProc(WM_NCCREATE)
    G->>W: 此时 HWND 的用户数据为空，调用 DefWindowProcW()
    W-->>G: 返回默认处理结果
    G-->>W: s_wndProc() 返回
    W-->>G: CreateWindowExW() 返回 HWND
    G->>W: SetWindowLongPtr() 存入 GHOST 窗口指针
    G-->>WM: 返回 GHOST 窗口
    WM->>G: setUserData(win) 存入 wmWindow 指针
```

## 在 VS Code 核对窗口创建

从仓库根目录运行下面两条命令，在对应行分别按 `F9`，再选 `Blender: Launch Release` 按 `F5`。启动阶段的断点需要在窗口创建前设好。 [调试配置与断点排查](07-practice.md#练习一-同一断点触发两次)

```powershell
code --reuse-window --goto 'intern/ghost/intern/GHOST_WindowWin32.cc:109'
code --reuse-window --goto 'intern/ghost/intern/GHOST_SystemWin32.cc:1652'
```

| 停在这里 | 看调用栈里的什么 |
| --- | --- |
| [调用 CreateWindowExW()](../intern/ghost/intern/GHOST_WindowWin32.cc#L109) | 向上找 `GHOST_SystemWin32::createWindow()` 和 `WM_init()`，确认创建发生在启动流程中。 |
| [WM_NCCREATE 分支](../intern/ghost/intern/GHOST_SystemWin32.cc#L1652) | 继续到第二个断点，向上找仍在调用栈里的 `CreateWindowExW()`。此时原生创建调用尚未返回，窗口指针关联会在返回后完成。 |

继续 [03　从 Win32 消息到 Blender 操作](03-event-dispatch.md)。
