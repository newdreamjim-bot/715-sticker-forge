你在 `/Users/jimiro/715-sticker-forge/` 项目目录，修复cc代码审查发现的问题。

## 修复清单

### P0 - 必须修

1. **加LICENSE文件**
   - 用 MIT 协议（适合开源项目）
   - 创建 LICENSE 文件，内容为 MIT 标准文本
   - 年份用 2026，作者用 newdreamjim-bot

2. **批量模式fail-fast bug**
   - 在 `generate.py` 里，批量处理时如果一张图失败，不应该中止整个批量
   - 改成：捕获异常，打印错误，继续处理下一张

3. **删除死代码**
   - `config.py` 里的 `COMFYUI_URL` 定义了但没被引用，删除或注释

### P1 - 建议修

4. **choose_font 循环内重复创建 Image 对象**
   - 在 `utils/image.py` 里，`choose_font` 每次循环都 new 一个 Image 对象来测字体
   - 改成只用 `ImageDraw.Draw.textbbox` 或 `ImageFont.getbbox` 来测尺寸，避免创建临时图片

5. **字体路径加Windows支持**
   - 当前只有 macOS 和 Linux 路径
   - 加 Windows 路径：`C:/Windows/Fonts/msyh.ttc`（微软雅黑）

6. **加最简单CI**
   - 创建 `.github/workflows/ci.yml`
   - 就跑 `python -m compileall .` 检查语法
   - 再跑 `pip install -r requirements.txt` 看依赖能否安装

全部修完后 commit + push 到 GitHub。
