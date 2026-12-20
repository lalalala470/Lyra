# 外部依赖与材料

此代码树不包含第三方二进制文件、模型权重、课程 PDF、教材、内测版背景图片或改编试题。获取和再分发这些材料时请逐项核对其独立条款。

- [WebView2 SDK](https://www.nuget.org/packages/Microsoft.Web.WebView2/1.0.3537.50) 用于 Windows 桌面外壳。构建时提取 DLL，自行分发时请检查其许可与通知要求。
- Python 可选导入依赖列于 requirements.txt，各项目许可见其 PyPI 发布页与安装包。PDFium、Pillow 等二进制包可能另有第三方通知。
- [llama.cpp](https://github.com/ggml-org/llama.cpp)、[whisper.cpp](https://github.com/ggml-org/whisper.cpp)、[Qwen3-VL](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF) 和翻译资源均需单独获取。具体版本、下载地址和校验值见 app/setup_local.py、app/mt_files.json。
- [MIT OpenCourseWare 18.S096](https://ocw.mit.edu/courses/18-s096-topics-in-mathematics-with-applications-in-finance-fall-2013/pages/lecture-notes/) 的讲义仅提供来源链接与校验信息。使用前请阅读 [OCW 条款](https://ocw.mit.edu/pages/privacy-and-terms-of-use/)。本项目与 MIT 无隶属或背书关系。
- 用户自行添加的题目、课件、笔记、视频及模型 API 权利由相应权利人保留。
