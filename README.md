# 715-sticker-forge

一个开源 AI 表情包生成工具：输入一句话和可选素材图片，生成符合微信表情常用规格的 `240x240` 透明 PNG，并同步输出 `120x120` 缩略图。

核心流程：

1. 调用本地 FLUX/Forge/SD WebUI 兼容 API 生成图片。
2. 使用 `rembg` 去背景。
3. 使用 Pillow 裁切、缩放到 `240x240`。
4. 可选在下方叠加描边文字。
5. 输出主图和缩略图到 `output/`。

如果本地生图 API 暂时不可用，脚本会用本地占位图跑通后处理链路，方便开发调试。

## 环境要求

- Python 3.11+
- 本地 FLUX/Forge/SD WebUI API（可选，但推荐）

## 安装

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## 配置本地生图 API

默认会尝试调用 SD WebUI/Forge 兼容接口：

```bash
export SD_WEBUI_URL=http://127.0.0.1:7860
```

如果你有自己的 FLUX HTTP 接口，可以直接指定：

```bash
export FLUX_API_URL=http://127.0.0.1:8000/generate
```

`FLUX_API_URL` 接收 JSON 请求，脚本会发送 `prompt`、`width`、`height`、`steps`、`guidance_scale`，并支持返回 `image`、`image_base64`、`output`、`result` 等 base64 图片字段。

## 使用示例

一句话生成表情包：

```bash
python generate.py --text "一只戴墨镜的猫"
```

用素材生成：

```bash
python generate.py --text "熊猫人震惊" --image input.jpg
```

批量生成一套：

```bash
python generate.py --batch prompts.txt
```

`prompts.txt` 支持一行一个提示词，也支持 `提示词|素材路径`：

```text
一只戴墨镜的猫
熊猫人震惊|examples/panda.jpg
今天不想上班
```

关闭文字叠加：

```bash
python generate.py --text "测试表情" --no-caption
```

输出示例：

```text
output/20260717-084500-测试表情.png
output/20260717-084500-测试表情-thumb.png
```

## 项目结构

```text
715-sticker-forge/
├── generate.py
├── config.py
├── requirements.txt
├── utils/
│   ├── image.py
│   └── sticker.py
├── examples/
│   └── demo.py
└── output/
```
