# 08　调试 Blender 内嵌 Python

[返回学习路线](README.md) · [C++ 断点练习](07-practice.md#练习一-同一断点触发两次)

在 VS Code 给工程里的 Python 源码下断点，再从 Blender 执行 `bpy` 命令。这里以 `bpy.ops.mesh.primitive_cube_add()` 为例，可以依次停在 Python 入口和 C++ 网格创建处。

## 自动开启 Python 调试

使用当前的 Windows Release 构建，并在 VS Code 安装 **Python Debugger**（`ms-python.debugpy`）。

1. 在 VS Code 按 `Ctrl+Shift+D`，选 **Blender: Launch Release + Python**，按 `F5`。启动配置会通过 `--python` 执行 [`.vscode/blender_debugpy.py`](../.vscode/blender_debugpy.py)。收到 `Blender Python debugger listening on 127.0.0.1:15678` 后，VS Code 自动启动 **Blender: Attach Python**。看到「调用堆栈」里有两个调试会话时，就可以调试 Python 和 C++。
2. 从仓库根目录打开工程源码，在第 23 行 `return _op_create_function(module, func)` 按 `F9`。

   ```powershell
   code --reuse-window --goto 'scripts/modules/bpy/ops.py:23'
   ```

3. 鼠标移到 Blender 的 3D 视口内，按 `Shift+F4` 打开 **Python Console**，执行下面的命令。命中后，在 VS Code 的「变量」里看 `module` 和 `func`，在「调用堆栈」里看 Python 函数，按 `F5` 继续。

   ```python
   bpy.ops.mesh.primitive_cube_add(size=2, location=(3, 0, 0))
   ```

Blender 从构建目录的 `5.4/scripts/` 加载 Python 模块。[调试配置](../.vscode/launch.json) 的 `pathMappings` 把这个目录映射到仓库的 `scripts/`，所以可以直接在工程源码下断点。`remoteRoot` 写成 `./5.4/scripts`，其中 `./` 以 Blender 进程的工作目录为基准。两个 Launch 配置都把 `cwd` 设为构建目录的 `bin/Release`。切换构建时核对 `cwd`，版本目录变化时再更新 `remoteRoot`。修改仓库里的 Python 脚本后，更新构建目录对应的副本并重新启动 Blender，才能执行修改后的代码。

## Python 断点和 C++ 断点

```text
Blender GUI 主线程 → Python Console 执行输入行
└─ bpy.ops.mesh.primitive_cube_add()
   ├─ ops.py::__getattr__("mesh")                  # 找到 mesh 操作子模块
   ├─ _bpy_ops_submodule__getattr__()              # 解析操作名并取得可调用对象
   │  └─ return _op_create_function(module, func)  # Python 断点
   └─ 调用该对象 → bpy_op_fn_call()                # 通过 _bpy 绑定进入 C++
      └─ … → WM_operator_call_py()
         └─ … → add_primitive_cube_exec()
            └─ geometry::create_cuboid_mesh()     # C++ 断点
```

两段代码在同一个 `blender.exe` 进程、同一条 GUI 主线程执行。`debugpy` 的本机连接负责传递调试消息。要接着看 C++，提前在 `editmesh_add.cc:300` 下断点，在 Python 断点处按 `F5`，让 C++ 调试会话捕获后半段。 [Python 入口](../scripts/modules/bpy/ops.py#L18) · [C++ 绑定](../source/blender/python/intern/bpy_operator_function.cc#L387) · [创建网格](../source/blender/editors/mesh/editmesh_add.cc#L300)

调试自己的脚本时，在 VS Code 打开同一份 `.py` 文件并下断点，再从 Blender 的 Python Console 运行它。

```python
import runpy
runpy.run_path(r"D:\你的目录\脚本.py", run_name="__main__")
```

## 已经打开的 Blender

如果 Blender 已经用普通方式启动，可以在 Python Console 运行一次同一个启动脚本，再选 **Blender: Attach Python**。把下方路径替换成当前仓库内脚本的实际路径。手动附加时，可以用 `import os; print(os.getcwd())` 查看 `./` 的基准，再用 `print(bpy.ops.__file__)` 核对实际加载位置。如果工作目录与启动配置的 `cwd` 不同，就按实际位置调整 `remoteRoot`。

```python
import runpy
runpy.run_path(r"D:\10IT\41code\44blender\blender\.vscode\blender_debugpy.py", run_name="__main__")
```

## 连接与断点排查

| 现象 | 检查方法 |
| --- | --- |
| `ECONNREFUSED 127.0.0.1:15678` | 确认选了 **Blender: Launch Release + Python**，并检查调试控制台是否显示监听成功。如果是手动附加，先在 Blender 里启动监听。 |
| `WinError 10013` | 在 PowerShell 执行 `netsh interface ipv4 show excludedportrange protocol=tcp`。这台机器的 `5678` 曾落在 Windows 的排除范围内，所以工程改用 `15678`。需要换端口时，为启动配置设置环境变量 `BLENDER_DEBUGPY_PORT`，同时修改附加配置的 `connect.port`。 |
| `frozen modules` 警告 | Python 调试器仍可连接。当前构建的 `ops.py` 第 23 行可以命中。 |
| Python 断点没命中 | 在 Blender 控制台运行 `import debugpy; print(debugpy.is_client_connected())`。看到 `True` 后重新执行 `bpy.ops.mesh.primitive_cube_add()`。断点仍是空心时，用 `print(bpy.ops.__file__)` 核对 `remoteRoot`。 |
