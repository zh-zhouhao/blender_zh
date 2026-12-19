# 06　从网格到屏幕

[返回学习路线](README.md)

上一章追到依赖图完成求值，WM 开始重画。这里用默认立方体的 **Solid（实体）** 视图继续追踪，先看一个顶点怎样算出屏幕位置，再看 Blender 怎样把 3D 区域画到窗口里。

## 顶点怎么从局部坐标到屏幕

```mermaid
flowchart LR
    LOCAL["局部坐标<br/>网格顶点"] -->|"对象矩阵 M"| WORLD["世界坐标"]
    WORLD -->|"视图矩阵 V"| VIEW["视图坐标"]
    VIEW -->|"投影矩阵 P"| CLIP["裁剪坐标"]
    CLIP -->|"裁剪、除以 w、视口变换"| PIXEL["区域像素位置和深度"]
```

一个顶点从局部空间到裁剪空间的计算是 `p_clip = P × V × M × p_local`。透视除法把裁剪坐标变成归一化设备坐标，再由视口变换映射到区域内的像素位置和深度。

| 矩阵 | Blender 里的值 | 在默认场景中怎样观察 |
| --- | --- | --- |
| `M` 对象矩阵 | 求值对象的 `object_to_world()` | 在物体模式下移动立方体，局部顶点坐标保持原值，世界位置随 `M` 改变。 [对象矩阵求值](../source/blender/blenkernel/intern/object_update.cc#L54) · [坐标实验](cube_lab.py#L77) |
| `V` 视图矩阵 | `RegionView3D::viewmat` | 按住中键旋转视图，观察方向随 `V` 改变。进入相机视图时，视图矩阵取自求值后的相机。 [视图矩阵设置](../source/blender/editors/space_view3d/view3d_view.cc#L407) |
| `P` 投影矩阵 | `RegionView3D::winmat` | 按 `NumPad 5` 切换透视和正交，观察投影方式随 `P` 改变。 [投影矩阵设置](../source/blender/editors/space_view3d/view3d_view.cc#L320) |

普通 3D 视口由 `ED_view3d_draw_setup_view()` 进入 `view3d_main_region_setup_view()`。其中 `ED_view3d_update_viewmat()` 准备 `winmat` 和 `viewmat`，并将 `P × V` 写入 `persmat`。对象矩阵 `M` 随各自对象提供。 [普通视口分支](../source/blender/editors/space_view3d/view3d_draw.cc#L354) · [设置 GPU 矩阵](../source/blender/editors/space_view3d/view3d_draw.cc#L199) · [计算 persmat](../source/blender/editors/space_view3d/view3d_draw.cc#L137)

## 从窗口找到实际的 3D 绘制回调

`wm_draw_update()` 检查窗口是否需要重画。普通窗口绘制中，WM 先更新需要重画的区域缓冲，再把各区域的结果合成到窗口。区域缓存让 WM 可以复用其余区域此前画好的内容。 [窗口重画检查](../source/blender/windowmanager/intern/wm_draw.cc#L1790) · [区域绘制与窗口合成](../source/blender/windowmanager/intern/wm_draw.cc#L1327)

```text
wm_draw_update()
├─ wm_draw_update_test_window()             # 检查窗口是否需要绘制
├─ wm_window_swap_buffer_acquire()          # 取得窗口的绘制缓冲
├─ wm_draw_window()
│  ├─ wm_draw_window_offscreen()            # 先更新各区域自己的缓冲
│  │  └─ wm_draw_area_offscreen()           # 处理可见且需要重画的区域
│  │     ├─ wm_draw_region_buffer_create()  # 准备区域缓冲
│  │     ├─ wm_draw_region_bind()           # 绑定区域的绘制目标
│  │     ├─ ED_region_do_draw()
│  │     │  ├─ wmOrtho2_region_pixelspace() # 设置区域像素坐标的正交投影
│  │     │  ├─ at->draw(C, region) → view3d_main_region_draw()
│  │     │  │  └─ view3d_draw_view()
│  │     │  │     ├─ ED_view3d_draw_setup_view()  # 准备 3D 视图和投影
│  │     │  │     └─ DRW_draw_view()             # 使用求值数据绘制 3D 内容
│  │     │  └─ ED_region_pixelspace()       # 回到像素坐标，继续画边框和叠加内容
│  │     └─ wm_draw_region_unbind()
│  └─ wm_draw_window_onscreen()
│     └─ wm_draw_region_blit()              # 将区域缓冲合成到窗口
└─ wm_window_swap_buffer_release()         # 交回窗口缓冲以呈现
```

`at` 是当前区域的 `ARegionType`。3D 视口的主区域把 `draw` 指针绑定到 `view3d_main_region_draw()`，所以能从通用的 `ED_region_do_draw()` 跳到 3D 实现。菜单和界面元素可以直接用区域像素坐标绘制。 [区域调度](../source/blender/windowmanager/intern/wm_draw.cc#L1103) · [间接调用](../source/blender/editors/screen/area.cc#L545) · [回调绑定](../source/blender/editors/space_view3d/space_view3d.cc#L1710) · [恢复像素坐标](../source/blender/editors/screen/area.cc#L569)

```mermaid
sequenceDiagram
    participant WM as 窗口管理器
    participant REGION as 3D 主区域
    participant DRW as 绘制管理器
    participant WINDOW as 窗口缓冲
    WM->>REGION: 绑定区域缓冲，调用 ED_region_do_draw()
    REGION->>REGION: 设置视图矩阵和投影矩阵
    REGION->>DRW: DRW_draw_view() 读取依赖图求值结果并绘制
    DRW-->>REGION: 3D 内容已绘制到区域缓冲
    REGION-->>WM: 区域绘制返回
    WM->>WINDOW: wm_draw_window_onscreen() 合成各区域缓冲
    WM->>WINDOW: wm_window_swap_buffer_release() 交回窗口缓冲
```

[3D 区域回调](../source/blender/editors/space_view3d/view3d_draw.cc#L1728) · [窗口合成](../source/blender/windowmanager/intern/wm_draw.cc#L1213) · [窗口缓冲呈现入口](../source/blender/windowmanager/intern/wm_window.cc#L2960)

## 求值后的网格怎样交给 GPU

`DRW_draw_view()` 取得当前视图层的依赖图。普通视口的 Solid 和 Wireframe 以 Workbench 为基础引擎，叠加内容由 Overlay 引擎处理。以 Solid 视图为例，绘制管理器遍历求值对象，同步绘制所需的数据，然后调用各个启用引擎的 `draw()`。 [绘制入口](../source/blender/draw/intern/draw_context.cc#L1967) · [选择基础引擎](../source/blender/draw/intern/draw_context.cc#L1522) · [遍历求值对象](../source/blender/draw/intern/draw_context.cc#L1017)

```text
DRW_draw_view()
├─ CTX_data_expect_evaluated_depsgraph()
└─ drw_draw_render_loop_3d()
   ├─ DRWContext::enable_engines()          # 依据视口模式启用绘制引擎
   ├─ DRWContext::engines_init_and_sync()
   │  └─ 同步回调 → foreach_obref_in_scene()   # 遍历当前依赖图中的对象
   │     └─ 对象回调 → drw_engines_cache_populate()  # 将对象数据交给引擎同步
   └─ DRWContext::engines_draw_scene()
      └─ instance.draw()                   # 逐个调用已启用引擎的绘制方法
```

[引擎同步与绘制](../source/blender/draw/intern/draw_context.cc#L1877) · [调用引擎 draw()](../source/blender/draw/intern/draw_context.cc#L1429)

| 阶段 | 立方体如何通过这一阶段 |
| --- | --- |
| 装配图元 | `Mesh` 的四边形面可用角点三角化表示。绘制批次 `gpu::Batch` 关联顶点缓冲和索引缓冲，供 GPU 装配三角形。 [角点三角化](../source/blender/makesdna/DNA_mesh_types.h#L433) · [GPU Batch 定义](../source/blender/gpu/GPU_batch.hh#L75) |
| 着色与遮挡 | 顶点着色器计算顶点的裁剪坐标。光栅化生成片元，片元着色器计算颜色等输出，深度测试决定哪些片元通过。在 Solid 下按 `Alt+Z` 切换 X-Ray，可以观察遮挡效果的变化。 [X-Ray 快捷键](../scripts/presets/keyconfig/keymap_data/blender_default.py#L1887) |

绘制引擎通过 GPU 接口创建资源、提交绘制。OpenGL、Vulkan 等后端实现同一套接口。 [GPUBackend 接口](../source/blender/gpu/intern/gpu_backend.hh#L44) · [创建 GPU 后端](../source/blender/gpu/intern/gpu_context.cc#L564)

## 用三个操作对照谁变了

| 在 3D 视口操作 | 看哪里 |
| --- | --- |
| 物体模式下选中立方体，按 `G → X → 2 → Enter` | 对象整体移动，`M` 改变。对照 `Mesh` 的局部顶点坐标。 [坐标实验](cube_lab.py#L77) |
| 按住中键旋转视图，再按 `NumPad 5` | 旋转时观察 `viewmat`，切换透视和正交时观察 `winmat`。场景对象保留自己的位置。 |
| 按 `Z`，从 Solid 切到 Wireframe | 同一个立方体改用线框显示。对照 `View3D::shading.type` 的 `OB_SOLID` 和 `OB_WIRE` 分支。 [绘制模式分支](../source/blender/draw/intern/draw_context.cc#L1522) |

**断点观察。** 在 Blender 工程窗口的终端里，从仓库根目录运行下面的命令。按 `F9`，用 `Blender: Launch Release` 启动。断点可能在启动时就命中，也可以用中键转动视图触发重画。暂停时核对调用栈中的 `view3d_main_region_draw()` 和 `ED_region_do_draw()`，再单步查看 `depsgraph` 和 `v3d`。命中一次后禁用断点，方便继续操作。 [调试启动和空心断点排查](07-practice.md#练习一-同一断点触发两次)

```powershell
code --reuse-window --goto 'source/blender/draw/intern/draw_context.cc:1969'
```

**检查点。** 添加立方体的 Operator 返回后，在哪个阶段读取求值对象？3D 区域的绘制结果又在哪个函数里合成到窗口？对照 [第 05 章的更新流程](05-data.md#几何改完以后视口怎样更新) 和本章的调用树。

继续 [07　断点与增量编译实战](07-practice.md)。
