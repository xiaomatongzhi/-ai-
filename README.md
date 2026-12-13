[README.md](https://github.com/user-attachments/files/36278631/README.md)
# 戏法酒吧 · 桌宠

把素材里那只恶魔女 **FEMME SOULE** 和戴手套的手 **DARLING** 做成了常驻桌面的宠物。

## 怎么开

**方式一（推荐，免装 Python）**：双击 `dist\戏法桌宠.exe`。单文件绿色版，双击即用，首次启动会解包几秒。

**方式二（源码，需要 Python）**：双击 `启动桌宠.bat`，首次运行会自动装 PyQt6；或直接 `pythonw desktop_pet.py`。

> `.bat` 只是源码方式的启动口。**换电脑只要拷 `戏法桌宠.exe` 一个文件**，Python、Qt、GIF 素材全在 exe 里，不用带 .bat、也不用带 assets 文件夹。

## 怎么玩

| 操作 | 效果 |
| --- | --- |
| 左键单击 | 她随机说一句话 + 做一个反应动作 |
| 左键双击 | 举杯敬酒 |
| 左键拖动 | 把她搬到你想要的位置（会自动记住） |
| 滚轮 | 放大 / 缩小 |
| 右键 | 菜单：说话、换动作、换角色、大小、置顶、散步、开机自启、隐藏、退出 |
| 托盘图标 | 被隐藏后从这里叫回来 |

她会自己眨眼、换姿势、偶尔嘀咕两句，默认还会在桌面上慢慢散步（右键可关）。

## 结构

```
desktop-pet/
├── dist/戏法桌宠.exe     ★ 打包好的单文件程序（45 MB，免 Python）
├── 启动桌宠.bat          源码方式启动
├── desktop_pet.py       主程序（单文件，纯 PyQt6）
├── pet.ico              图标
└── assets/              32 个去白底、带透明通道的 GIF + manifest.json
```

## 做了什么处理

原素材是 1280×720、白底、大量重复帧的 GIF。处理流程：按连通域去掉与画面边缘相连的白色背景（保留角色内部的白色高光）→ 统一裁切框（角色大小不跳）→ 按目标分辨率缩放 → 重新编码为带透明通道的 GIF。成品 11.9 MB，2x 屏幕下按设备像素 1:1 渲染，边缘不发虚。

## 常见问题

- **换电脑怎么弄**：只拷 `戏法桌宠.exe`。目标机需要 64 位 Windows（Win10/11），无需 Python。
- **首次打开弹「已保护你的电脑」**：exe 未做数字签名，点「更多信息 → 仍要运行」即可，之后不再提示。
- **人和位置记不住**：配置在 `%APPDATA%\TrickBarPet\config.json`，删掉就恢复默认。这是按机器存的，不会跟着 exe 走。
- **不想它开机自启**：右键菜单里再点一次「开机自动启动」即可取消（写的是 HKCU 的 Run 键，不需要管理员）。exe 换位置后建议重新点一次，让注册的路径对上。
- **怎么彻底卸载**：删掉 exe，再删 `%APPDATA%\TrickBarPet` 文件夹。
- **想改台词/加动作**：改 `desktop_pet.py` 里的 `CHARS` 和 `LINES`；加新角色只要放一组 `角色名_动作.gif` 到 `assets/` 再登记一下，然后重新打包：
  `pyinstaller --noconfirm --clean --onefile --windowed --icon pet.ico --name 戏法桌宠 --add-data "assets;assets" desktop_pet.py`
