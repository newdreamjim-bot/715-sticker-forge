你在 `/Users/jimiro/715-sticker-forge/` 项目目录。

## 任务：搭建 715-sticker-forge 核心逻辑

这是一个开源的表情包生成工具。用户输入一句话+可选素材，就能生成符合微信表情标准的240x240 PNG表情包。

### 项目结构要求

```
715-sticker-forge/
├── README.md           # 项目说明（已建）
├── requirements.txt    # Python依赖
├── .gitignore          # 已建
├── generate.py         # 🎯 核心脚本：输入→生图→后处理→输出
├── config.py           # 配置（FLUX地址、默认参数等）
├── utils/
│   ├── __init__.py
│   ├── image.py        # 图像处理工具（去背景、调尺寸、文字叠加）
│   └── sticker.py      # 表情包格式封装
├── examples/
│   └── demo.py         # 使用示例
└── output/             # 输出目录（已gitignore）
```

### generate.py 核心逻辑

```python
# 输入：用户输入的一句话（text），可选素材图片路径（image_path）
# 流程：
# 1. 如果没传素材，调用FLUX文生图（你本地的FLUX API）
# 2. 如果传了素材，调用FLUX图生图/风格化
# 3. rembg去背景 → 透明图
# 4. Pillow裁切/缩放为 240x240px（微信表情标准尺寸）
# 5. 可选：在图片下方叠加白色描边文字
# 6. 输出到 output/ 目录：一张主图 + 一张120x120缩略图
# 7. 同时生成缩略图（120x120）
```

### 本地FLUX调用方式

你已经有本地FLUX部署。通过API调用：
```bash
# FLUX生图API（你本地已装，查一下具体端口和地址）
```

或者通过你已有的 `image-generate` skill 调用也可以。

### requirements.txt

至少要包含：
- rembg（去背景）
- Pillow（图像处理）
- requests（调FLUX API）

### README.md 要更新

写清楚：
- 这是什么项目
- 环境要求（Python 3.11+）
- 安装步骤（pip install -r requirements.txt）
- 使用示例

```
# 一句话生成表情包
python generate.py --text "一只戴墨镜的猫"

# 用素材生成
python generate.py --text "熊猫人震惊" --image input.jpg

# 批量生成一套（8个）
python generate.py --batch prompts.txt
```

### 完成标准

1. `python generate.py --text "测试表情"` 能跑通
2. 输出目录有 240x240 PNG + 120x120 PNG
3. README写清楚怎么用
4. commit到仓库

开始干吧，每完成一步告诉我。
