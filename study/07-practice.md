# 07　断点与增量编译实战

[返回学习路线](README.md)

**用时 90 分钟，再用 30 分钟结业自测。** 把前三段代码读法变成一次可以重复的开发流程。先保留现有构建，记录行为，再用一行源码改动验证你找对了位置。

## 练习一 同一断点触发两次

1. 在 Blender 工程窗口的 PowerShell 终端里，从仓库根目录运行下面的命令。它会打开工程里的 `editmesh_add.cc` 并定位到第 300 行。在 `geometry::create_cuboid_mesh()` 调用行按 `F9`，或点击行号左侧。 [调用行](../source/blender/editors/mesh/editmesh_add.cc#L300)

   ```powershell
   code --reuse-window --goto 'source/blender/editors/mesh/editmesh_add.cc:300'
   ```

   要核对文档跳转和资源管理器是否打开同一份源码，可以在两个标签页分别右键选择 **复制路径**，比较复制出来的完整路径。如果文档跳到网页预览或另一个检出目录，就用上面的命令重新打开本地文件。

2. 按 `Ctrl+Shift+D` 打开 **运行和调试**。选 `Blender: Launch Release` 后按 `F5`。如果 Blender 已启动，选 `Blender: Attach to Process`，再选择 `build_windows_x64_vc17_Release\bin\Release\blender.exe` 对应的进程。源码行号来自构建目录下的 `source\creator\Release\blender_private.pdb`。本机调试配置允许用现有构建调试行号未变的注释修改。改动逻辑后，先增量编译，再启动新产物调试。
3. 在 3D 视图中点一次 `Shift+A → Mesh → Cube`。断点命中后按 `F5` 继续，再去 Python Console 执行 `bpy.ops.mesh.primitive_cube_add(size=2, subdivisions=1)`，应当再次停在同一个回调里。
4. 对比调用栈，确认两次都通过 `op->type->exec(C, op)` 进入同一个回调。 [间接调用处](../source/blender/windowmanager/intern/wm_event_system.cc#L1713)
   - Python 参数为 1 时，确认传给 `create_cuboid_mesh()` 的轴采样点数是 3。 [计算并传入采样点数](../source/blender/editors/mesh/editmesh_add.cc#L297)
   - 单步执行到 `add_primitive_from_mesh()`，查看 `mode` 和最终使用的 `Object`。 [editmesh_add.cc:201](../source/blender/editors/mesh/editmesh_add.cc#L201)
5. 有余力可以在 `view3d_main_region_draw()` 停一次，从调用栈确认绘制来自区域回调，随后禁用此断点。 [view3d_draw.cc:1728](../source/blender/editors/space_view3d/view3d_draw.cc#L1728)

如果调试启动后断点仍是空心的，把鼠标悬停在断点上查看原因，并在 **调试控制台** 核对 `blender.exe` 的路径和符号加载消息。Release 优化可能会把断点移到附近的可执行行，也可能合并局部变量。此时可以用调用堆栈核对是否进入了 `add_primitive_cube_exec()`。

如果需要在启动阶段停在 `CreateWindowExW()` 的调用处，先下断点，再用 `Blender: Launch Release` 启动。附加到已显示的窗口更适合观察后续鼠标和 Operator 行为。 [GHOST_WindowWin32.cc:109](../intern/ghost/intern/GHOST_WindowWin32.cc#L109)

## 练习二 只改一个默认值

目标是让“添加立方体”在没有传入 `subdivisions` 时默认用 1。显式传 0 或 1 的行为仍应由参数值决定。这是练习性质的改动，结果用脚本验证。

1. 在仓库根目录运行基线实验，确认最后输出 `PASS`。

   ```powershell
   $blender = '..\build_windows_x64_vc17_Release\bin\Release\blender.exe'
   & $blender --background --factory-startup --python-exit-code 1 --python .\study\cube_lab.py
   ```

2. 打开 [editmesh_add.cc:322](../source/blender/editors/mesh/editmesh_add.cc#L322) 中注册函数 `MESH_OT_primitive_cube_add()` 对 `subdivisions` 的定义。把属性构建改成下面的形式。可参照同一文件里的 [editmesh_add.cc:370](../source/blender/editors/mesh/editmesh_add.cc#L370)。

   ```cpp
   srna.add_int("subdivisions")
       .label("Subdivisions")
       .range(0, 1000)
       .soft_range(0, 64)
       .default_value(1)
       .skip_save();
   ```

3. 关闭正在运行的构建产物，以便链接或安装阶段替换 EXE。复用现有构建目录做增量编译。编译期间可以先做下面的结业自测。

   ```powershell
   git diff -- source/blender/editors/mesh/editmesh_add.cc
   .\make.bat 2022 x64
   ```

4. 重新运行脚本，并传入预期默认值。默认输出应为 26 顶点、24 面，显式 `subdivisions=0` 应为 8 顶点、6 面。检查失败时，先确认 EXE 是刚从同一构建目录生成的，再查 [属性定义](../source/blender/editors/mesh/editmesh_add.cc#L322) 和 [读取属性的回调](../source/blender/editors/mesh/editmesh_add.cc#L291)。

   ```powershell
   $blender = '..\build_windows_x64_vc17_Release\bin\Release\blender.exe'
   & $blender --background --factory-startup --python-exit-code 1 --python .\study\cube_lab.py -- --expect-default 1
   ```

练习结束后如需回到原版本，在编辑器里撤销刚才那一处属性改动。如果想让 EXE 也恢复原行为，重新增量编译并用不带 `--expect-default` 的命令验证。

## 结业自测

闭卷用 25 分钟完成四题，最后用 5 分钟核对。做对前三题并能独立完成第四题的定位，就可以用这套方法继续读别的功能。

1. **Windows 入口。** 一个点击先进入哪一层，Blender 又在哪一层执行操作？画出两层之间的队列和 `WM_main()` 的四个步骤。
2. **数据。** 给立方体加一个修改器，为什么显示几何可以变复杂，但 `obj.data.vertices` 的数量仍然保持原值？再描述编辑模式下 `Add Cube` 更新的对象。
3. **视口。** 围绕立方体转动视角时，哪些矩阵可能变，原始 Mesh 的坐标如何？从区域绘制回调连到 `DRW_draw_view()`。
4. **陌生功能。** 在 15 分钟内找到 `Shift+A → Mesh → Plane` 的 Python 菜单行、Operator 注册、执行回调和创建网格的函数。能在运行时命中执行回调就再加一步。

<details>
<summary>做完后展开核对</summary>

1. Win32/GHOST 先处理系统输入，WM 构建并消费窗口事件。主循环依次取事件、调 handlers、处理 notifiers、重画。 [wm.cc:633](../source/blender/windowmanager/intern/wm.cc#L633)
2. 修改器通过依赖图产生求值网格。 [求值实验](cube_lab.py#L63)
   - 编辑模式下，新几何合入当前编辑对象的 BMesh，退出后可以读取更新后的原始 Mesh。 [编辑模式分支](../source/blender/editors/mesh/editmesh_add.cc#L245)
3. 视图矩阵会变，投影取决于本次操作，Mesh 的局部顶点坐标保持原值。 [矩阵更新](../source/blender/editors/space_view3d/view3d_draw.cc#L137)
   - `at->draw(C, region)` 调用 `view3d_main_region_draw()`，后者通过 `view3d_draw_view()` 进入 `DRW_draw_view()`。 [逐层定位绘制回调](06-viewport.md#从窗口找到实际的-3d-绘制回调)
4. [菜单](../scripts/startup/bl_ui/space_view3d.py#L2594) → [注册](../source/blender/editors/mesh/mesh_ops.cc#L48) → [回调](../source/blender/editors/mesh/editmesh_add.cc#L262) → [create_grid_mesh()](../source/blender/geometry/intern/mesh_primitive_grid.cc#L224)。

</details>
