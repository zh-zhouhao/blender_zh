# 04　用“添加立方体”串起 Python 和 C++

[返回学习路线](README.md)

**用时 90 分钟。** 先花 20 分钟复现，再花 40 分钟对照调用链，最后用 30 分钟查看两种入口在同一个 C++ 断点上的调用栈。当天最重要的技能是从屏幕上的命令找到可执行代码。

## 先让功能跑一次

1. 打开 Blender，鼠标位于 3D 视图且处于物体模式时，按 `Shift+A`，选择 `Mesh → Cube`。按 `F9` 找到 `Subdivisions`，试着调到 1。
2. 按 `Shift+F4` 切到 Python Console，依次执行下面三行。当前新增的是第二个立方体，统计的是当前活动对象自己的网格。

```python
bpy.ops.mesh.primitive_cube_add(size=2, subdivisions=1)
mesh = bpy.context.object.data
print(len(mesh.vertices), len(mesh.polygons))  # 26 24
```

改用 `subdivisions=0`，得到 `8 6`。`add_primitive_cube_exec()` 读取 `subdivisions` 后，把每个轴的采样点数设置为 `subdivisions + 2`。 [editmesh_add.cc:291](../source/blender/editors/mesh/editmesh_add.cc#L291)

`create_cuboid_mesh()` 根据采样点生成网格。参数为 1 时，每条边有 3 个采样点，每个面分成 `2×2` 个四边形，共 24 个面。 [mesh_primitive_cuboid.cc:372](../source/blender/geometry/intern/mesh_primitive_cuboid.cc#L372)

## 两个入口，同一个 Operator

### 启动时注册 Cube

```text
WM_init()
└── ED_spacetypes_init()
    └── ED_operatortypes_mesh()     # 集中注册网格编辑器的操作
        └── WM_operatortype_append(MESH_OT_primitive_cube_add)
            ├── wm_operatortype_append__begin()    # 创建 wmOperatorType
            ├── MESH_OT_primitive_cube_add(ot)      # 填写共用的类型定义
            │   ├── ot->idname = "MESH_OT_primitive_cube_add"
            │   ├── ot->poll   = ED_operator_scene_editable  # 检查场景可编辑
            │   ├── ot->exec   = add_primitive_cube_exec     # 绑定执行回调
            │   ├── ot->flag   = OPTYPE_REGISTER | OPTYPE_UNDO
            │   └── 定义 RNA 属性：subdivisions、size 等
            └── wm_operatortype_append__end(ot)    # 按 ID 写入注册表
```

[网格 Operator 注册](../source/blender/editors/mesh/mesh_ops.cc#L49) · [创建并登记类型](../source/blender/windowmanager/intern/wm_operator_type.cc#L154) · [Cube 的回调与属性](../source/blender/editors/mesh/editmesh_add.cc#L306)

### 入口一　菜单

**打开菜单，生成 Cube 按钮**

```text
Shift+A（物体模式）
└── wm.call_menu(name="VIEW3D_MT_add")   # Shift+A 触发打开菜单的 Operator
    └── wm_call_menu_exec()             # 读取 name，查找并弹出对应菜单
        └── ui::popup_menu_invoke()
            └── menutype_draw()
                └── menu_draw() → VIEW3D_MT_add.draw()
                    └── layout.menu("VIEW3D_MT_mesh_add")

打开 Mesh 子菜单
└── VIEW3D_MT_mesh_add.draw()       # operator_context = INVOKE_REGION_WIN
    └── layout.operator("mesh.primitive_cube_add", ...)    # 构建 Cube 按钮
        └── rna_uiItemO()                # 从 Python 布局方法进入 C++
            ├── WM_operatortype_find()          # 将点号 ID 转成内部 ID 再查表
            └── Layout::op()            # 传入类型、文本、图标和调用模式
                └── uiItemFullO_ptr_ex()
                    ├── uiDefIconTextButO_ptr()
                    │   └── def_but_operator_ptr()
                    │       └── button_operator_set()        # 绑定类型和调用模式
                    └── button_operator_ptr_ensure()         # 建立按钮的 RNA 属性指针
```

[Shift+A 键位](../scripts/presets/keyconfig/keymap_data/blender_default.py#L4631) · [打开 Add 菜单](../source/blender/windowmanager/intern/wm_operators.cc#L2276) · [转调 Python 的 draw](../source/blender/makesrna/intern/rna_ui.cc#L968) · [Mesh 子菜单](../scripts/startup/bl_ui/space_view3d.py#L2589) · [RNA 绑定](../source/blender/makesrna/intern/rna_ui_api.cc#L1864) · [创建按钮及属性](../source/blender/editors/interface/interface_layout.cc#L1440)

**点击 Cube，提交操作**

```text
popup_handler()
├── handle_menus_recursive()       # 处理本次点击
│   └── … → button_activate_exit()
│       └── apply_but()
│           └── apply_but_BUT()
│               └── apply_but_func()  # 暂存操作，按钮关闭后仍可执行
│                   └── AfterFunc 接管 optype、opcontext、opptr
│                       # 分别是类型、调用模式和属性指针
└── apply_but_funcs_after()        # 取回记录，实际提交 Operator
    └── WM_operator_name_call_ptr_with_depends_on_cursor()
        ├── WM_operator_depends_on_cursor()    # Cube 无需再选光标位置，返回 false
        └── WM_operator_name_call_ptr()
            └── WM_operator_type_call_ptr_with_reports()
                └── wm_operator_call_internal()    # INVOKE_REGION_WIN，进入共用路径
```

[按钮确认](../source/blender/editors/interface/interface_handlers.cc#L9917) · [保存操作到 AfterFunc](../source/blender/editors/interface/interface_handlers.cc#L996) · [执行延迟操作](../source/blender/editors/interface/interface_handlers.cc#L1190) · [进入 WM](../source/blender/windowmanager/intern/wm_event_system.cc#L2155)

### 入口二　Python

在 Blender 的 Python Console 按回车，`ConsoleExec.execute()` 会调用 `_console_python.execute()`，由 `console.push(line_exec)` 把当前输入行交给 Python 解释器。 [控制台入口](../scripts/startup/bl_operators/console.py#L38) · [执行输入行](../scripts/modules/_console_python.py#L176)

解释器先为 `bpy.ops.mesh.primitive_cube_add` 取得一个可调用对象。执行括号 `(...)` 时，Python 通过该对象的 `tp_call` 进入 C++ 的 `bpy_op_fn_call()`。想看 `size` 和 `subdivisions` 如何传给 WM，可以从这里下断点。WM 随后调用 `add_primitive_cube_exec()` 创建立方体。 [Python 属性查找](../scripts/modules/bpy/ops.py#L18) · [绑定 tp_call](../source/blender/python/intern/bpy_operator_function.cc#L765) · [C++ 调用入口](../source/blender/python/intern/bpy_operator_function.cc#L387) · [立方体实现](../source/blender/editors/mesh/editmesh_add.cc#L291)

```text
bpy.ops.mesh.primitive_cube_add(size=2, subdivisions=1)
├── 取得可调用对象
│   ├── bpy.ops.__getattr__("mesh") → _bpy_ops_submodule("mesh")
│   └── _bpy_ops_submodule__getattr__("mesh", "primitive_cube_add")
│       └── _bpy.ops.create_function() → pyop_create_function()
│           └── 返回 BPyOpFunction，idname = "MESH_OT_primitive_cube_add"
└── 调用 BPyOpFunction：tp_call → bpy_op_fn_call()
    ├── bpy_op_parse_args()             # 位置参数可指定调用模式，本例默认 EXEC_DEFAULT
    ├── bpy_op_fn_call_impl()
    │   ├── BPY_context_get()            # 取得当前 bContext
    │   ├── WM_operatortype_find()       # 按内部 ID 查类型
    │   ├── WM_operator_poll_context()  # 写入属性前先验证上下文
    │   │   └── wm_operator_call_internal(poll_only=true)
    │   │       └── wm_operator_invoke()
    │   │           └── WM_operator_poll()    # 只检查，返回检查结果
    │   ├── 预检查失败 → RuntimeError，结束本次调用
    │   ├── WM_operator_properties_create_ptr()   # 通过后按类型建立临时属性
    │   ├── pyrna_pydict_to_props()      # 将 size=2、subdivisions=1 写入 RNA
    │   └── WM_operator_call_py()        # 带 RNA 属性和报告列表正式执行
    │       └── wm_operator_call_internal(poll_only=false)    # 进入共用路径
    └── pyrna_enum_bitfield_as_set()     # 成功时返回 {'FINISHED'}
```

[Python 属性查找](../scripts/modules/bpy/ops.py#L18) · [构造可调用对象](../source/blender/python/intern/bpy_operator_function.cc#L816) · [Python 调用入口](../source/blender/python/intern/bpy_operator_function.cc#L387) · [执行前预检查](../source/blender/python/intern/bpy_operator_function.cc#L288) · [写入参数并调用 WM](../source/blender/python/intern/bpy_operator_function.cc#L302)

### 共用路径　从 WM 调度到创建网格

```mermaid
---
config:
  sequence:
    width: 100
    actorMargin: 24
    mirrorActors: false
---
sequenceDiagram
    participant UI as 菜单按钮
    participant PY as bpy.ops 绑定
    participant WM as WM 调度
    participant C as Cube Operator

    alt 点击 Cube
        UI->>WM: apply_but_funcs_after()<br/>按 INVOKE_REGION_WIN 调用
    else 调用 bpy.ops
        PY->>WM: WM_operator_poll_context()<br/>poll_only=true
        WM-->>PY: 预检查通过
        PY->>PY: 写入 RNA 参数
        PY->>WM: WM_operator_call_py()<br/>按 EXEC_DEFAULT 调用
    end

    Note over WM,C: 正式调用汇合<br/>wm_operator_call_internal()<br/>poll_only=false
    WM->>WM: 再检查 poll，通过后创建实例
    WM->>+C: op->type->exec(C, op)
    C-->>-WM: OPERATOR_FINISHED
```

```text
wm_operator_call_internal(..., poll_only=false)
├── 按调用模式准备上下文
│   ├── INVOKE_REGION_WIN（菜单）：从窗口事件状态补出 event
│   │   └── 按需将上下文切到编辑器内容区，调用后恢复原区域
│   └── EXEC_DEFAULT（Python 示例）：沿用调用处的区域，event 为空
└── wm_operator_invoke()
    ├── WM_operator_poll()              # 正式执行前检查当前上下文
    │   └── ot->poll(C) → ED_operator_scene_editable()    # 场景可编辑才继续
    ├── wm_operator_create()            # 建立一次执行的实例，op->type 指向共用类型
    │   └── 复制传入的属性，供回调通过 op->ptr 读取
    ├── event 存在时设置 OP_IS_INVOKE   # 菜单调用会设置此标志
    ├── op->type->exec(C, op)            # Cube 只注册了 exec 回调
    │   └── add_primitive_cube_exec()
    │       ├── WM_operator_view3d_unit_defaults()    # 检查 OP_IS_INVOKE
    │       │   └── 按网格比例初始化未显式设置的距离属性，例如 size
    │       ├── RNA_float_get("size")              # 读取立方体的边长
    │       ├── RNA_int_get("subdivisions") + 2    # 每轴采样点数
    │       ├── geometry::create_cuboid_mesh()       # 生成顶点和面，返回 Mesh
    │       └── add_primitive_from_mesh()
    │           ├── 按模式选择目标对象
    │           │   ├── 物体模式：add_type()          # 创建网格对象
    │           │   ├── 网格编辑模式：CTX_data_edit_object()
    │           │   └── 雕刻模式：CTX_data_active_object()
    │           ├── new_primitive_matrix() → mesh_transform()  # 转到目标局部空间
    │           ├── 按模式写入几何
    │           │   ├── 物体模式：mesh_assign()         # 设置新对象的网格
    │           │   ├── 网格编辑模式：mesh_join_editmesh()  # 合并到编辑网格
    │           │   └── 雕刻模式：mesh_join_sculpt()        # 合并到活动对象
    │           └── 标记几何重算和界面通知，返回 OPERATOR_FINISHED
    └── wm_operator_finished()          # 成功后按调用条件处理撤销与登记
```

[调用模式与事件](../source/blender/windowmanager/intern/wm_event_system.cc#L1826) · [切换并恢复区域](../source/blender/windowmanager/intern/wm_event_system.cc#L1896) · [创建操作实例](../source/blender/windowmanager/intern/wm_event_system.cc#L1511) · [选择并调用回调](../source/blender/windowmanager/intern/wm_event_system.cc#L1692) · [初始化距离属性](../source/blender/windowmanager/intern/wm_operators.cc#L1125) · [Cube 实现](../source/blender/editors/mesh/editmesh_add.cc#L291) · [按模式处理网格](../source/blender/editors/mesh/editmesh_add.cc#L218)

**断点对照。** 在 Blender 工程窗口的终端里，从仓库根目录运行下面的命令打开本地源码，在 `create_cuboid_mesh()` 调用行按 `F9`。菜单和 Python 各触发一次。往上翻调用栈，菜单找 `apply_but_funcs_after()`，Python 找 `WM_operator_call_py()`。 [共用断点](../source/blender/editors/mesh/editmesh_add.cc#L300) · [Python 预检查断点](../source/blender/python/intern/bpy_operator_function.cc#L288) · [VS Code 断点操作](07-practice.md#练习一-同一断点触发两次)

```powershell
code --reuse-window --goto 'source/blender/editors/mesh/editmesh_add.cc:300'
```

继续 [05　数据和依赖图](05-data.md)。
