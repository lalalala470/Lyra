# Lyra

一边看课，一边弄懂刚才那一步。

Lyra follows the lesson you choose. It can match subtitles to a handout, explain the reasoning, and surface the original passage for comparison. This is a private preview. Commercial use requires separate permission.

## 先试一次

1. 用 Python 3.11 或更高版本运行 `python tools/build_browser.py`。这一步只用标准库。用新版 Edge 或 Chrome 打开 `dist/Lyra.html`，点「体验示例」。
2. 载入自己的本地视频和 SRT 或 VTT 字幕。在模型设置里选服务商或自定义接口。没有模型时只有部分离线知识卡。浏览器直接调用外部接口需要服务商允许跨域访问。
3. 点「添加讲义或教材」，导入 TXT、Markdown 或粘贴文本。在自动讲解授权页，决定是否允许将匹配的摘录交给选定模型。没有勾选时，按普通模式分析。没有教材也可以直接使用字幕。
4. 选择「随课精讲」或「专题深讲」。若有可读取的字幕轨，可选择提前备课和二次复核。复核每篇多一次模型请求，耗时与费用取决于服务商。只有备课稿经过这项可选复核。
5. 在「导入题库」添加自己有权使用的官方题目和出处。公开源码不附带第三方试题，题目出处由导入者核对。

## Windows 桌面版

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

## 使用范围

[许可草案](LICENSE.md) 拟允许非商业免费，商用须另签付费协议。草案尚未生效。源码可见和商业授权是两件事。请查看 [第三方说明](THIRD_PARTY.md)。
