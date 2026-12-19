# 03　从 Win32 消息到 Blender 操作

[返回工程地图](01-architecture.md) · [窗口创建](02-window-creation.md) · [返回学习路线](README.md)

窗口建立后，按一次鼠标中键，跟踪输入如何从 Win32 线程消息队列进入 GHOST，再进入目标 `wmWindow` 的队列。最后看 WM 怎样根据鼠标位置和键位启动 3D 视图旋转。

## WM_main 的一轮

以下调用都在同一个 GUI 主线程上。`processEvents(false)` 的取消息循环位于第 1 步内部。

```text
main()
└── WM_main()
    ├── wm_event_do_refresh_wm_and_depsgraph()   # 首次响应事件前先求值依赖图
    └── while (true)
        ├── 1. wm_window_events_process()
        │   ├── g_system->processEvents(false)  # 取 Win32 消息，写入 GHOST 队列
        │   ├── 若返回 true：g_system->dispatchEvents()  # 写入 wmWindow 队列
        │   ├── wm_jobs_handle_finished()      # 在主线程处理已完成的后台任务
        │   ├── wm_window_timers_process()     # 处理到期定时器，调整休眠时长
        │   └── 空闲时按计算出的时长休眠
        ├── 2. wm_event_do_handlers()    # 处理各 wmWindow 的队列
        ├── 3. wm_event_do_notifiers()   # 处理状态变化通知
        └── 4. wm_draw_update()         # 按需重画
```

[进入 WM_main](../source/creator/creator.cc#L669) · [主循环](../source/blender/windowmanager/intern/wm.cc#L633) · [主线程与事件收集](../source/blender/windowmanager/intern/wm_window.cc#L2241) · [处理完成的任务](../source/blender/windowmanager/intern/wm_jobs.cc#L777) · [处理 WM 定时器](../source/blender/windowmanager/intern/wm_window.cc#L2158) · [通知](../source/blender/windowmanager/intern/wm_event_system.cc#L599) · [绘制](../source/blender/windowmanager/intern/wm_draw.cc#L1744)

## 一次中键按下经过的三条队列

鼠标停在主窗口的 3D 视图内容区时按下中键。Windows 把带有主窗口 `HWND` 的 `WM_MBUTTONDOWN` 投递到创建该窗口的线程。

| 队列 | 中键按下的表示 | 何时移除 |
| --- | --- | --- |
| Win32 线程消息队列 | `MSG`，`message = WM_MBUTTONDOWN` | 取消息时，`PeekMessageW(..., PM_REMOVE)` 移除。 |
| GHOST 事件队列 | `GHOST_EventButton`，关联 GHOST 窗口，携带 `GHOST_kEventButtonDown` 和 `GHOST_kButtonMaskMiddle` | 调用消费者之前，`events_.pop_back()` 移除。 |
| 当前 `wmWindow` 的事件队列 | `wmEvent`，`type = MIDDLEMOUSE`，`val = KM_PRESS` | 处理器返回后，`BLI_remlink()` 移除。 |

GHOST 的队列由平台系统的事件管理器维护，每条窗口输入携带目标窗口。WM 通过注册的消费者接收这些事件，转换成 `wmEvent` 后交给相应窗口。主窗口内的 3D 视图是一个编辑器区域，WM 处理窗口队列时再按坐标定位该区域。 [事件管理器的队列](../intern/ghost/intern/GHOST_EventManager.hh#L111) · [从事件定位 wmWindow](../source/blender/windowmanager/intern/wm_window.cc#L1850) · [按坐标匹配区域](../source/blender/windowmanager/intern/wm_event_system.cc#L4435)

### 中键事件时序

以这一轮只取到一次中键按下为例。图中各次调用和回调都在同一个 GUI 主线程上。

```mermaid
---
config:
  sequence:
    width: 85
    actorMargin: 18
    mirrorActors: false
---
sequenceDiagram
    participant W as Win32 API<br/>与消息队列
    participant G as GHOST Win32
    participant Q as GHOST 队列
    participant M as WM
    participant E as wmWindow 队列
    participant V as 3D 视图

    Note over W,M: WM_main() 第 1 步 · 收取并派发
    M->>+G: processEvents(false)
    G->>W: PeekMessageW()
    W-->>G: 取出并移除 MSG
    G->>+W: DispatchMessageW()
    W->>+G: s_wndProc()<br/>WM_MBUTTONDOWN
    G->>Q: 中键事件入队
    G-->>-W: 窗口过程返回
    W-->>-G: 回到取消息循环
    G->>W: 再次 PeekMessageW()
    W-->>G: 返回 0，本轮取完
    G-->>-M: 返回 true
    M->>+G: dispatchEvents()
    G->>Q: 取中键事件并出队
    G->>+M: ghost_event_proc()<br/>同步回调
    M->>E: wmEvent 入队
    M-->>-G: 回调返回
    G-->>-M: 派发返回

    Note over M,V: 检查任务和定时器后进入第 2 步<br/>wm_event_do_handlers()
    M->>E: first() 读队首
    E-->>M: MIDDLEMOUSE<br/>KM_PRESS
    M->>+V: viewrotate_invoke()
    V-->>-M: 旋转操作启动
    M->>E: BLI_remlink()<br/>移除事件
```

### 收取 Win32 消息，写入 GHOST 队列

```text
GHOST_SystemWin32::processEvents(false)
├── fireTimers()           # 触发到期的 GHOST 定时器，执行过就标记 hasEventHandled
├── driveTrackpad()        # 推进触控板输入处理
├── while (PeekMessageW(..., PM_REMOVE) != 0)  # 取出并移除 MSG，返回 0 时退出
│   ├── TranslateMessage()                    # 键盘消息可生成字符消息
│   ├── DispatchMessageW()                     # 按 MSG 中的 HWND 派给目标窗口
│   │   └── s_wndProc(hwnd, msg, ...)        # Windows 同步调用
│   │       ├── GetWindowLongPtr(GWLP_USERDATA)  # 找回 GHOST_WindowWin32*
│   │       ├── WM_MBUTTONDOWN → processButtonEvent()
│   │       │   └── 生成关联目标窗口的 GHOST_EventButton
│   │       ├── GHOST_System::pushEvent()      # 有已构造的 GHOST 事件时入队
│   │       │   └── GHOST_EventManager::pushEvent()
│   │       │       └── events_.push_front()  # 进入 GHOST 队列
│   │       ├── 未处理的消息 → DefWindowProcW()
│   │       └── 返回给 DispatchMessageW()
│   └── 标记 hasEventHandled，继续取下一条
├── processTrackpad()      # 取完 Win32 消息后处理触控板状态
├── getNumEvents() > 0     # 队列已有待派发事件也会令 hasEventHandled 为 true
└── 返回 hasEventHandled   # waitForEvent=false，外层 do...while 只走一轮
```

[非阻塞循环、计时器和触控板](../intern/ghost/intern/GHOST_SystemWin32.cc#L407) · [取消息和派发](../intern/ghost/intern/GHOST_SystemWin32.cc#L440) · [取回 GHOST 窗口](../intern/ghost/intern/GHOST_SystemWin32.cc#L1663) · [中键分支](../intern/ghost/intern/GHOST_SystemWin32.cc#L1957) · [生成中键事件](../intern/ghost/intern/GHOST_SystemWin32.cc#L919) · [窗口过程入队与返回](../intern/ghost/intern/GHOST_SystemWin32.cc#L2411) · [GHOST 入队](../intern/ghost/intern/GHOST_EventManager.cc#L48)

**为什么用 `PeekMessageW()` 和 `while`**

- **取不到就交回主循环。** `GetMessageW()` 在无消息时会等待。用 `PeekMessageW()`，WM 每轮仍可检查后台任务和到期定时器，空闲休眠放在这些检查之后。 [WM 检查任务、定时器和休眠](../source/blender/windowmanager/intern/wm_window.cc#L2253)
- **一轮能收多条消息。** 如果已有一次中键按下和两次鼠标移动，`while` 可以同一轮收完，WM 随后处理并按需重画。若改为 `if`，这里只取一条，剩余消息留到下轮。消息一直涌入时，这个循环也可能推迟后面的处理和重画。 [循环条件](../intern/ghost/intern/GHOST_SystemWin32.cc#L440)
- **返回 `0` 时仍可能有 GHOST 事件。** `PeekMessageW()` 内部也可能同步调用 `s_wndProc()` 并触发入队，即使这次没有取到 `MSG`。GHOST 因此额外检查自己的队列，`processEvents(false)` 仍可能返回 `true`。 [检查 GHOST 队列并返回](../intern/ghost/intern/GHOST_SystemWin32.cc#L448)

### 派发 GHOST 事件，写入 wmWindow 队列

```text
wm_window_events_process()   # processEvents(false) 已返回 true
└── GHOST_System::dispatchEvents()   # 先派发队列，再检查 GHOST 定时器
    ├── GHOST_EventManager::dispatchEvents()
    │   ├── while (events_ 非空)
    │   │   └── dispatchEvent()
    │   │       ├── events_.back() → pop_back()   # 先出队，按 FIFO 派发
    │   │       └── dispatchEvent(event)         # 同步调用已注册的消费者
    │   │           └── GHOST_CallbackEventConsumer::processEvent()
    │   │               └── ghost_event_proc(event, C)
    │   │                   ├── event->getWindow() → getUserData()  # 找到 wmWindow*
    │   │                   └── wm_event_add_ghostevent()  # 由 WM 转换平台事件
    │   │                       ├── 转换成 MIDDLEMOUSE / KM_PRESS
    │   │                       └── wm_event_add_intern()  # 创建独立的 wmEvent 副本
    │   │                           └── BLI_addtail()  # 写入 wmWindow 队尾
    │   └── disposeEvents()   # 派发结束后释放已处理的 GHOST 事件
    └── fireTimers()   # GHOST 定时器
```

`dispatchEvents()` 返回后，WM 检查后台任务和定时器，再返回 `WM_main()`，进入第 2 步。GHOST 的 `events_` 是 `std::deque<std::unique_ptr<const GHOST_IEvent>>`，从一端加入，从另一端取出。 [WM 发起派发](../source/blender/windowmanager/intern/wm_window.cc#L2250) · [GHOST 队列定义](../intern/ghost/intern/GHOST_EventManager.hh#L111) · [出队与派发](../intern/ghost/intern/GHOST_EventManager.cc#L71) · [消费者调用 WM 回调](../intern/ghost/intern/GHOST_CallbackEventConsumer.cc#L24) · [找回 wmWindow](../source/blender/windowmanager/intern/wm_window.cc#L1850) · [转交按键](../source/blender/windowmanager/intern/wm_window.cc#L2137) · [转换类型和状态](../source/blender/windowmanager/intern/wm_event_system.cc#L6251) · [写入窗口队尾](../source/blender/windowmanager/intern/wm_event_system.cc#L190) · [GHOST 定时器](../intern/ghost/intern/GHOST_System.cc#L181)

### 处理 wmWindow 队首，启动 3D 视图旋转

```text
wm_event_do_handlers()   # WM_main() 第 2 步
└── 逐个处理 wmWindow 队列
    ├── win.runtime->event_queue.first()   # 读队首，事件仍在队列
    ├── wm_event_inside_rect()             # 用窗口内的 event->xy 匹配 ScrArea
    ├── wm_event_do_handlers_area_regions()
    │   ├── ED_area_find_region_xy_visual()     # 找到鼠标下的 ARegion
    │   └── wm_event_do_region_handlers()
    │       ├── CTX_wm_region_set()    # 让键位和 Operator 读到当前区域
    │       └── wm_handlers_do() → wm_handlers_do_intern()
    │           └── wm_handlers_do_keymap_with_keymap_handler()
    │               ├── wm_eventmatch()   # 匹配事件类型、按下状态及修饰键
    │               └── wm_handler_operator_call()
    │                   ├── WM_operatortype_find()  # 用命中的 ID 查找 view3d.rotate
    │                   └── wm_operator_invoke()
    │                       └── op->type->invoke() → viewrotate_invoke()  # 启动交互旋转
    │                           └── view3d_navigate_invoke_impl()
    │                               └── WM_event_add_modal_handler()  # 接收后续移动
    ├── BLI_remlink()                  # 处理完才从窗口队列移除
    └── wm_event_free_last_handled()   # 释放上一条记录，保存本次事件
```

[读取队首](../source/blender/windowmanager/intern/wm_event_system.cc#L4281) · [匹配 ScrArea](../source/blender/windowmanager/intern/wm_event_system.cc#L4435) · [匹配 ARegion](../source/blender/windowmanager/intern/wm_event_system.cc#L4239) · [3D 视图绑定键位](../source/blender/editors/space_view3d/space_view3d.cc#L462) · [默认键位](../scripts/presets/keyconfig/keymap_data/blender_default.py#L1671) · [键位匹配与调用](../source/blender/windowmanager/intern/wm_event_system.cc#L3185) · [进入 Operator 调度](../source/blender/windowmanager/intern/wm_event_system.cc#L2816) · [旋转入口](../source/blender/editors/space_view3d/view3d_navigate_view_rotate.cc#L368) · [注册模态处理器](../source/blender/editors/space_view3d/view3d_navigate.cc#L610) · [出队与保存最近事件](../source/blender/windowmanager/intern/wm_event_system.cc#L4501)

### 坐标从哪里来，事件进入哪个窗口

```text
wm_event_add_ghostevent()
├── event = *event_state    # 先复制窗口状态，包括已经记录的鼠标坐标
├── GHOST_kEventCursorMove
│   ├── wm_cursor_position_from_ghost_screen_coords()  # 屏幕坐标转成窗口坐标
│   └── 更新 eventstate->xy   # 保存窗口内的坐标
└── GHOST_kEventButtonDown
    ├── wm_event_cursor_other_windows()  # 光标出界时尝试找另一窗口
    └── wm_event_add_intern()           # 只写入选中的窗口队列
```

- **同一主窗口的左右两个 3D 视图**共享一个 `HWND`、一个 `wmWindow` 和一条窗口队列。在右侧按中键时，WM 按事件坐标选右侧的 `ScrArea` 和 `ARegion`。 [按坐标匹配区域](../source/blender/windowmanager/intern/wm_event_system.cc#L4435)
- **独立 Blender 窗口**有自己的 `HWND` 和 `wmWindow`。平台支持查询窗口位置、坐标越过原窗口范围、原窗口无 UI 或 Operator 模态处理器且光标下有另一窗口时，WM 转换坐标并写入另一窗口的队列。 [跨窗口查找](../source/blender/windowmanager/intern/wm_event_system.cc#L5807) · [选择入队窗口](../source/blender/windowmanager/intern/wm_event_system.cc#L6264)

[按钮数据结构](../intern/ghost/GHOST_Types.hh#L648) · [复制窗口事件状态](../source/blender/windowmanager/intern/wm_event_system.cc#L6095) · [鼠标移动坐标转换](../source/blender/windowmanager/intern/wm_event_system.cc#L6148) · [更新窗口鼠标坐标](../source/blender/windowmanager/intern/wm_event_system.cc#L6157)

## 在 VS Code 核对中键派发

在 Blender 工程窗口的终端里，从仓库根目录运行下面的命令打开中键消息处理的本地源码，然后按 `F9`。要定位其他断点，把命令中的相对路径和行号改成表中对应的位置。调试配置和空心断点的排查方法见 [第 07 章](07-practice.md#练习一-同一断点触发两次)。

```powershell
code --reuse-window --goto 'intern/ghost/intern/GHOST_SystemWin32.cc:1958'
```

先打表中第 1、3 个断点，再按需加第 2、4 个。鼠标移到 3D 视图内容区按下中键，每次暂停后按 `F5` 继续。窗口已启动时可选 `Blender: Attach to Process`。

| 断点 | 暂停时看什么 |
| --- | --- |
| 1. [WM_MBUTTONDOWN 分支](../intern/ghost/intern/GHOST_SystemWin32.cc#L1958) | 调用栈有 `processEvents()` 和 `s_wndProc()`，正要构造 GHOST 按钮事件。 |
| 2. [ghost_event_proc 转交按键](../source/blender/windowmanager/intern/wm_window.cc#L2137) | 调用栈有 `dispatchEvents()`，已找到 `wmWindow`，即将转换为 `wmEvent`。 |
| 3. [viewrotate_invoke 的返回行](../source/blender/editors/space_view3d/view3d_navigate_view_rotate.cc#L370) | 调用栈有 `wm_event_do_handlers()`，中键事件仍留在窗口队列。 |
| 4. [BLI_remlink 移除事件](../source/blender/windowmanager/intern/wm_event_system.cc#L4501) | 用 `event->type == MIDDLEMOUSE && event->val == KM_PRESS` 作断点条件。暂停时旋转回调已返回。 |

对比这些暂停点的线程 ID，再对应到 `WM_main()` 的第一步和第二步。

继续 [04　用「添加立方体」串起 Python 和 C++](04-operator.md)。
