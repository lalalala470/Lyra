# Lyra · 随课讲解

**老师说「所以」的时候，你还在想上一步吗？**

Lyra 跟着你选择的课程走。左边继续看课，右边补上推理、反例和相关的讲义原文。你可以先看简短解释，再切换到专题深讲。

[下载 Windows 版](https://github.com/lalalala470/Lyra/releases/download/v0.5.7-beta/Lyra-0.5.7-win-x64-Setup.exe)　·　[下载浏览器版](https://github.com/lalalala470/Lyra/releases/download/v0.5.7-beta/Lyra-0.5.7-Browser.zip)　·　[版本说明与校验值](https://github.com/lalalala470/Lyra/releases/tag/v0.5.7-beta)　·　[提交反馈](https://github.com/lalalala470/Lyra/issues/new)

![Lyra 内置 Python 演示。修改列表 b 后，右侧解释为什么 a 也会变化。](docs/lyra-demo.png)

*图为预设离线示例。点「体验示例」即可复现，无需密钥，也不会调用模型。*

## 第一次用，选哪个版本？

| | Windows 桌面版 | 浏览器版 |
| --- | --- | --- |
| 打开方式 | Windows 10 / 11 x64，运行安装包并选择新文件夹 | 解压 ZIP，用新版 Chrome 或 Edge 打开 Lyra.html |
| 适合 | 长期看课、本机转写、使用 PDF 讲义 | 先体验操作，或带着视频和字幕试用 |
| 导入讲义 | 带文字层的 PDF、PPTX、TXT、Markdown、粘贴 | TXT、Markdown、粘贴 |
| 讲解 | 可选下载本机模型或连接自己的接口 | 内置示例和部分离线知识卡，其他内容需连接模型 |
| 字幕 | 双语字幕、可选本机转写和英译中 | 双语字幕、经授权的模型翻译 |

Windows 安装包自带 Python，未做代码签名，需 WebView2 运行时。已有同名目录时请另选新位置。模型不在安装包内。浏览器版未在 macOS 和旧版 Windows 真机验证。请勿为运行软件关闭系统防护。

## 跟着一节课试试

1. 打开 Lyra，点「体验示例」。等代码执行到 `b.append(3)`，看看右侧如何解释 `a` 为什么也变了。接着观察换成 `b = a.copy()` 后的结果。
2. 载入自己的本地视频和 SRT 或 VTT 字幕。在模型设置里选服务商或自定义接口。没有模型时只有部分离线知识卡。浏览器直接调用外部接口需要服务商允许跨域访问。
3. 点「添加讲义或教材」，导入 TXT、Markdown 或粘贴文本。在自动讲解授权页，决定是否允许将匹配的摘录交给选定模型。没有勾选时，按普通模式分析。没有教材也可以直接使用字幕。
4. 选择「随课精讲」或「专题深讲」。若有可读取的字幕轨，可选择提前备课和二次复核。复核每篇多一次模型请求，耗时与费用取决于服务商。只有备课稿经过这项可选复核。
5. 在「导入题库」添加自己有权使用的官方题目和出处。公开源码不附带第三方试题，题目出处由导入者核对。

## 从源码运行

在项目根目录运行 `python tools/build_browser.py` 可生成 `dist/Lyra.html` 和浏览器 ZIP，使用 Python 3.11 或以上版本的标准库。

### 编译 Windows 桌面端

使用 Windows 10/11 x64、Edge WebView2 Runtime、Python 3.14 x64。请从项目根目录运行。若使用虚拟环境，请直接用该环境的 Python 运行 app/app.py。

```powershell
py -3.14 -m pip install -r requirements.txt
powershell -NoProfile -File tools/build_windows.ps1
py -3.14 -B app/app.py --check
py -3.14 -B app/app.py --desktop
```

构建脚本从 NuGet 下载指定版本 WebView2 SDK 并核对 SHA-256。只需本机服务可跳过桌面编译，使用 `py -3.14 -B app/app.py --browser`。内置本地推理与转写组件按需下载，详细来源见 `app/setup_local.py`。网页课程受播放器字幕、权限和设备支持限制。

本机服务可提取带文字层的 PDF、PPTX，也可按需从 [MIT OCW](https://ocw.mit.edu/courses/18-s096-topics-in-mathematics-with-applications-in-finance-fall-2013/pages/lecture-notes/) 读取第 18.S096 课程的部分公开讲义。该入口只是示例来源。所有学科均可导入自己的资料。独立 HTML 版不含 PDF 解析、本机语音识别或本机翻译。

## 怎样判断它有没有讲对

- 推荐先用有字幕的课程试。讲义按文本重合度在本地检索，按页或段显示原文。匹配不证明推导正确，跨语言、扫描件、手写板书和公式可能漏识别。
- 开启讲义对照时，没找到符合条件的资料就跳过。复核不通过时不显示该讲解。复核模型和生成模型可能犯同样的错。
- 例子、数字、适用条件是优先核对的三项。[提交问题](https://github.com/lalalala470/Lyra/issues/new) 时，说明时间点和错误步骤即可。请勿上传原始课件、聊天记录、密钥或可识别个人的信息。

## 数据流与测试

- 模型设置仅本次有效。画面、字幕、学习记录和讲义的实际发送范围以授权页为准。远程接口可能保存请求并计费。讲义全文只在本地解析，每次最多附加一段 520 个字符的匹配文字。自行共享的窗口画面或粘贴的正文也可能包含资料。
- 可随时停止。讲义索引在关闭课程时清空。桌面版选择持久化的记录与题库另存于本机 data 目录。反馈不会自动提交。只打开可信模型端点，检查发出的内容。
- `python tests/test_handouts.py` 测试课件顺序与拒绝无效文件。`node tests/test_retrieval.mjs` 直接运行界面中的检索逻辑，不调用外部模型。
- `app/ui.js` 管理课堂证据与复核，`app/grounding.py` 提取讲义，`app/providers.py` 负责服务商适配，`tools/build_browser.py` 生成独立网页。

## English

Lyra follows a lesson and explains missing steps in Chinese. Try the [browser ZIP](https://github.com/lalalala470/Lyra/releases/download/v0.5.7-beta/Lyra-0.5.7-Browser.zip) without installing Python. Extract it, open `Lyra.html` in a recent desktop browser, and select **体验示例** for the scripted offline demo. Live AI explanations require a model. Check the original lesson before relying on a generated explanation.

## 使用范围

源码公开，非商业用途免费。商用须事先获得单独的书面许可并按协议付费。请阅读 [非商业使用许可](LICENSE.md) 和 [第三方说明](THIRD_PARTY.md)。如需商用，可在 [Issues](https://github.com/lalalala470/Lyra/issues/new) 留下简短的合作意向，请勿公开个人联系方式、合同或密钥。

Source available for non-commercial use. Commercial use requires a separate paid license.
