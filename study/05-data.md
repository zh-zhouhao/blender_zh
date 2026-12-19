# 05　Object、Mesh、BMesh 和依赖图

[返回学习路线](README.md)

在物体模式按 `Shift+A → Mesh → Cube`，场景多出一个对象。在已有立方体的编辑模式下执行同一命令，原对象里多出一块几何。这两种结果都来自上一章的 `add_primitive_cube_exec()`。本章从数据关系出发，追到函数分支，再看视口怎样显示修改后的结果。

## 场景怎样组织一个立方体

```text
Scene（场景）
└─ master_collection → Collection（场景的根集合）
   └─ children → Collection（子集合）
      └─ gobject → Object「Cube」（保存对象的位置、旋转和缩放）
         └─ data → Mesh（保存立方体的局部空间几何）
            └─ runtime->edit_mesh->bm → BMesh（进入网格编辑模式后使用）
```

这是默认场景里 `Cube` 的一条引用路径。`Main` 集中管理当前文件的 ID 数据块，`Scene` 通过集合组织哪些对象属于这个场景。`Collection` 可以引用对象和子集合，`Object::data` 则引用对象的数据块。两个 `Object` 可以引用同一个 `Mesh`，同时各自保存自己的变换。 [Main](../source/blender/blenkernel/BKE_main.hh#L244) · [Scene](../source/blender/makesdna/DNA_scene_types.h#L3016) · [Collection](../source/blender/makesdna/DNA_collection_types.h#L188) · [Object](../source/blender/makesdna/DNA_object_types.h#L466)

| 类型 | 怎么表示一个面 | 在立方体上怎么看 |
| --- | --- | --- |
| `Mesh`（网格） | 顶点位置放在数组里。每个面占一段连续的角点，每个角点记录一个顶点索引。 | 一个四边形面有四个角点。相邻的面可以引用同一个顶点。 [顶点位置](../source/blender/makesdna/DNA_mesh_types.h#L347) · [面的角点范围](../source/blender/makesdna/DNA_mesh_types.h#L364) · [角点的顶点索引](../source/blender/makesdna/DNA_mesh_types.h#L383) |
| `BMesh`（可编辑网格） | `BMVert`、`BMEdge`、`BMFace` 等结构通过指针相连。面的每个角点用 `BMLoop` 表示，能沿着它找到所属的面、顶点、边和相邻角点。 | 挤出顶面时，可以沿现有边界查找元素，再把新顶点、边、面接进去。 [BMLoop](../source/blender/bmesh/bmesh_class.hh#L158) · [BMesh](../source/blender/bmesh/bmesh_class.hh#L320) |

按 `Tab` 进入网格编辑模式，`EDBM_mesh_make_from_mesh()` 从 `Mesh` 构建 `BMesh`，放进网格运行时的 `EditMesh`。编辑中的顶点、边、面以这份 `BMesh` 为准。退出编辑模式时，`EDBM_mesh_load_ex()` 通过 `BM_mesh_bm_to_me()` 把结果写回 `Mesh`。 [构建 BMesh](../source/blender/editors/mesh/editmesh_utils.cc#L299) · [运行时字段](../source/blender/blenkernel/BKE_mesh_types.hh#L176) · [写回 Mesh](../source/blender/editors/mesh/editmesh_utils.cc#L357)

在物体模式移动整个立方体时，改的是 `Object` 的变换。`Mesh` 里的局部顶点坐标保持原值，乘上对象的世界矩阵后才得到移动后的世界坐标。 [坐标实验](cube_lab.py#L77)

## 同一个命令，两种数据结果

`primitive_mesh` 是本次生成的立方体网格。`mode` 记录调用时的操作模式，`ob` 指向接收这块几何的 `Object`。第一次分支选择目标对象，第二次分支决定如何写入几何。 [生成立方体网格](../source/blender/editors/mesh/editmesh_add.cc#L291) · [选择目标和写入分支](../source/blender/editors/mesh/editmesh_add.cc#L218)

```text
add_primitive_cube_exec()
├─ geometry::create_cuboid_mesh()      # 生成临时 Mesh，即 primitive_mesh
└─ add_primitive_from_mesh()
   ├─ CTX_data_mode_enum()              # 读出 mode
   ├─ 选择目标 ob
   │  ├─ 物体模式 → ed::object::add_type()  # 创建新的网格对象
   │  └─ 网格编辑模式 → CTX_data_edit_object()  # 取正在编辑的对象
   ├─ ed::object::new_primitive_matrix() # 计算放置网格用的变换矩阵
   ├─ bke::mesh_transform()             # 将临时网格转到目标对象的局部空间
   ├─ switch (mode)
   │  ├─ 物体模式 → mesh_assign()
   │  │  └─ BKE_mesh_nomain_to_mesh()    # 写入新对象的 Mesh
   │  └─ 网格编辑模式 → mesh_join_editmesh()
   │     └─ BM_mesh_bm_from_me()         # 合入现有对象的 BMesh
   └─ 标记几何更新、发布通知，返回 OPERATOR_FINISHED
```

**物体模式**走源码的默认分支。重复添加一次，场景会多一个 `Object`。**网格编辑模式**把新几何加进当前对象。给一个普通立方体再加一块普通立方体，退出编辑模式后，原对象的网格从 8 个顶点变成 16 个，场景对象数保持不变。源码还处理雕刻模式，目标是活动对象，写入走 `mesh_join_sculpt()`。 [写入 Mesh](../source/blender/editors/mesh/editmesh_add.cc#L155) · [合入 BMesh](../source/blender/editors/mesh/editmesh_add.cc#L121) · [雕刻分支](../source/blender/editors/mesh/editmesh_add.cc#L239)

**断点观察。** 在 Blender 工程窗口的 PowerShell 终端里，从仓库根目录打开 `switch (mode)`，按 `F9`。分别在物体模式和网格编辑模式添加立方体，比较 `mode` 和 `ob->id.name`，再单步看进入哪个写入函数。

```powershell
code --reuse-window --goto 'source/blender/editors/mesh/editmesh_add.cc:238'
```

## 几何改完以后，视口怎样更新

网格写入完成后，`DEG_id_tag_update()` 用 `ID_RECALC_GEOMETRY` 标记对象几何需要重新求值。`WM_event_add_notifier()` 把 `NC_GEOM | ND_DATA` 和 `NC_OBJECT | ND_DRAW` 两条通知放入 WM 队列，供界面监听器决定哪些区域需要刷新。 [标记与通知](../source/blender/editors/mesh/editmesh_add.cc#L255) · [依赖图标记实现](../source/blender/depsgraph/intern/depsgraph_tag.cc#L853)

```text
WM_main()                               # 主循环的一轮
├─ wm_event_do_handlers()              # 处理界面事件，菜单回调路径见第 04 章
│  └─ … → add_primitive_cube_exec()
│     └─ add_primitive_from_mesh()     # 先写入 Mesh 或合入 BMesh
│        ├─ DEG_id_tag_update()        # 标记 ob 的 ID_RECALC_GEOMETRY
│        └─ WM_event_add_notifier()    # 将几何和对象通知入队
│           └─ WM_event_add_notifier_ex()
│              └─ wm_event_add_notifier_intern()
├─ wm_event_do_notifiers()              # 回调返回后，分发已排队的通知
│  ├─ ED_region_do_listen()
│  │  └─ view3d_main_region_listener() # 通过区域类型的 listener 指针调用
│  │     └─ ED_region_tag_redraw()     # 在区域的 do_draw 中设置 RGN_DRAW
│  └─ wm_event_do_refresh_wm_and_depsgraph()
│     └─ wm_event_do_depsgraph()       # 更新可见视图层的依赖图
│        └─ BKE_scene_graph_update_tagged()
│           └─ scene_graph_update_tagged()
│              └─ DEG_evaluate_on_refresh()  # 对待更新的数据执行求值
└─ wm_draw_update()
   ├─ wm_draw_update_test_window()      # 检查窗口是否需要绘制
   └─ wm_draw_window()                  # 需要绘制时才调用
      └─ wm_draw_window_offscreen()
         └─ wm_draw_area_offscreen()    # 处理可见、已标记重画的区域
            └─ ED_region_do_draw()
               └─ view3d_main_region_draw()  # 通过区域类型的 draw 指针调用
                  └─ view3d_draw_view()
                     └─ DRW_draw_view()
                        ├─ CTX_data_expect_evaluated_depsgraph()  # 取得视图层的依赖图
                        └─ drw_draw_render_loop_3d()             # 用求值数据绘制
```

`ID_RECALC_GEOMETRY` 标在对象上，供依赖图决定该重算什么。`RGN_DRAW` 标在视口区域上，供 WM 判断该重画哪里。两处区域回调分别绑定在 `ARegionType` 的 `listener` 和 `draw` 字段。 [主循环](../source/blender/windowmanager/intern/wm.cc#L645) · [区域回调绑定](../source/blender/editors/space_view3d/space_view3d.cc#L1710) · [几何求值](../source/blender/blenkernel/intern/scene.cc#L2912) · [窗口重画检查](../source/blender/windowmanager/intern/wm_draw.cc#L1790) · [区域绘制回调](../source/blender/editors/screen/area.cc#L545)

```mermaid
sequenceDiagram
    participant WM as WM 主循环
    participant OP as 添加立方体 Operator
    participant DEG as 依赖图
    participant VIEW as 3D 视口
    WM->>OP: wm_event_do_handlers() 调用执行回调
    OP->>OP: 写入 Mesh 或合入 BMesh
    OP->>DEG: DEG_id_tag_update() 标记几何更新
    OP->>WM: WM_event_add_notifier() 将通知入队
    OP-->>WM: 返回 OPERATOR_FINISHED
    WM->>VIEW: ED_region_do_listen() 调用区域监听器
    VIEW->>VIEW: ED_region_tag_redraw() 标记区域重画
    WM->>WM: wm_event_do_refresh_wm_and_depsgraph()
    WM->>DEG: BKE_scene_graph_update_tagged() 更新需要求值的数据
    DEG-->>WM: 求值完成
    WM->>VIEW: wm_draw_update() 调度区域绘制
    VIEW->>DEG: DRW_draw_view() 使用依赖图中的求值数据
```

[区域通知分发](../source/blender/windowmanager/intern/wm_event_system.cc#L814) · [3D 区域监听器](../source/blender/editors/space_view3d/space_view3d.cc#L740) · [通知阶段触发刷新](../source/blender/windowmanager/intern/wm_event_system.cc#L833) · [WM 更新依赖图](../source/blender/windowmanager/intern/wm_event_system.cc#L542) · [绘制入口](../source/blender/draw/intern/draw_context.cc#L1967)

用 Bevel 修改器看原始数据和求值结果的区别。`obj.data` 是原始网格，普通立方体有 8 个顶点。`obj.evaluated_get(depsgraph).data` 是这个对象在该依赖图中的求值网格，包含 Bevel 生成的几何。视口可以画出倒角，原始网格仍保持 8 个顶点。 [Bevel 实验](cube_lab.py#L63) · [绘制时遍历依赖图对象](../source/blender/draw/intern/draw_context.cc#L1009)

## 用脚本核对顶点、对象和坐标

前面沿 C++ 看了立方体怎样写入 `Mesh`，以及依赖图怎样求值。下面的 Python 脚本用 `len(mesh.vertices)` 读取生成的顶点数，并用 `get_rna_type()` 查询 `subdivisions` 的默认值。 [读取顶点和面数](cube_lab.py#L18) · [核对默认值](cube_lab.py#L39)

在仓库根目录执行。`--python-exit-code 1` 让脚本断言失败时返回非零退出码，全部通过时脚本输出 `PASS`。

```powershell
$blender = '..\build_windows_x64_vc17_Release\bin\Release\blender.exe'
& $blender --background --factory-startup --python-exit-code 1 --python .\study\cube_lab.py
```

| 实验 | 当前 Release 构建的结果 |
| --- | --- |
| [生成网格](cube_lab.py#L32) | `subdivisions=0` 得到 8 个顶点、6 个面。传 `1` 得到 26 个顶点、24 个面。省略参数时，使用注册的默认值 `0`。 |
| [编辑模式添加](cube_lab.py#L47) | 在相距 3 个单位的位置加入第二块立方体几何。退出编辑模式后，同一对象有 16 个顶点、12 个面，场景对象数不变。 |
| [Bevel 求值](cube_lab.py#L63) | 原始网格有 8 个顶点、6 个面。按脚本设置 Bevel 后，求值网格有 56 个顶点、54 个面。 |
| [移动对象](cube_lab.py#L77) | 对象沿 X 轴移动 3 个单位，顶点的局部坐标保持原值，世界坐标的 X 增加 3。 |

### 把脚本里的网格和参数对回 C++

沿着 `len(mesh.vertices)` 找源码会碰到两个名字。Python 看到的 `vertices` 集合由 **RNA** 定义，集合的长度回调读取 C++ 的 `Mesh::verts_num`。这个字段属于 **DNA** 定义的 `Mesh` 结构。 [vertices 的 RNA 定义](../source/blender/makesrna/intern/rna_mesh.cc#L2895) · [长度回调](../source/blender/makesrna/intern/rna_mesh.cc#L1514) · [Mesh::verts_num](../source/blender/makesdna/DNA_mesh_types.h#L165)

| 你在追什么 | 去哪里找 |
| --- | --- |
| 保存立方体时，Blender 怎样描述 `Mesh` 的字段？ | 从 `makesdna` 里的结构定义开始。构建时生成的布局描述叫 **SDNA**，保存 `.blend` 时写入 `DNA1` 数据块，读档时用来识别文件中的结构。 [生成 SDNA](../source/blender/makesdna/DNA_documentation.h#L11) · [写入 DNA1](../source/blender/blenloader/intern/writefile.cc#L1886) · [读取 DNA1](../source/blender/blenloader/intern/readfile.cc#L1052) |
| `subdivisions` 的类型和默认值在哪里定义？ | 看 Add Cube 的 **RNA 参数注册**。`get_rna_type()` 从这里对应的定义读取默认值，`F9` 面板也用这份定义生成控件。脚本接着省略参数创建立方体，再用实际顶点数和面数核对结果。 [参数注册](../source/blender/editors/mesh/editmesh_add.cc#L322) · [F9 使用 Operator RNA](../source/blender/windowmanager/intern/wm_operators.cc#L1982) · [默认值实验](cube_lab.py#L40) |

<details>
<summary>为什么叫 DNA 和 RNA？</summary>

| 名称 | 在细胞里 | 在 Blender 里的对应角色 |
| --- | --- | --- |
| DNA（脱氧核糖核酸） | 碱基的排列编码遗传信息。 [NHGRI 的 DNA 释义](https://www.genome.gov/genetics-glossary/Deoxyribonucleic-Acid-DNA) | 定义数据的存储结构，例如 `Mesh` 的字段。 |
| RNA（核糖核酸） | 以信使 RNA 为例，它携带从 DNA 转录的信息，供核糖体合成蛋白质。 [NHGRI 的 mRNA 释义](https://www.genome.gov/genetics-glossary/Messenger-RNA-mRNA) | 定义程序怎样访问数据，例如 Python 通过 `mesh.vertices` 访问网格。 |

类比对应的是信息的存储与使用。Blender 的 RNA 还能独立声明操作参数，例如 `subdivisions`。 [DNA 和 RNA 模块说明](../doc/doxygen/doxygen.source.h#L96)

</details>

继续 [06　从网格到屏幕](06-viewport.md)。
