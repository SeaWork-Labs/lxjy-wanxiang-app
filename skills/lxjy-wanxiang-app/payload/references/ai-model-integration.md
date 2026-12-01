# 网页运行时大模型接入

本参考规定万象应用 HTML 页面在交付后如何调用大模型。SeaWork 在开发过程中使用自己的模型，不代表生成网页也要接入运行时模型。只有用户提出或业务目标确实需要师生对话、资料问答、图片/文档分析、比较、摘要或生成时才规划接口。

## 1. 选择接口来源

不向用户询问模型来源。按以下规则自动决定，不混用不同服务的协议：

1. 用户在对话中主动提供模型服务网址和 Key：直接用这两项覆盖默认配置；根据网址、当前项目文档和技能自带参考识别协议，不要求用户再填写 `sn`、重复提供 Key 或选择服务商。
2. 用户未主动提供网址和 Key：SeaWork 在开发阶段读取服务器模型配置，按任务所需能力自动选择配置。不得先询问用户要用默认模型还是第三方模型。

用户只说“提供大模型”“可以用模型”等，不代表提供了自有服务凭证，仍自动走默认配置。禁止通过扫描用户主目录、`.ssh`、Keychain、隐藏凭据目录、环境变量或其他本地密钥存储来寻找接口或 Key；只检查当前项目、技能目录及任务明确给出的资料位置。

接口主机名不能单独决定协议。指向本平台 `/api/klb/aiApp/api/{sn}` 的 endpoint 按本平台协议调用；火山、千问等厂商原生 endpoint 按其各自文档调用。

## 2. SeaWork 读取服务器配置

配置接口为公开 GET，无需登录或 Bearer Token，允许跨域读取并返回 `Cache-Control: no-store`。服务器测试技能只请求服务器地址：

`https://agent.wxlxjy.cn/api/workbuddy/ai-config`

不要请求 localhost 或本机开发地址。接口正常返回 `{ "data": "..." }`，其中 `data` 是字符表变化后的 Base64。响应不包含算法名称。SeaWork 按本参考中的固定规则，在开发阶段解码；不要将获取或解码配置的代码放进生成的 HTML。

解码步骤：

1. 使用字符表 `ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/`，对 `data` 中每个字符循环左移 7 位，`=` 不变。
2. 对还原后的字符串执行 Base64 解码。
3. 将字节按 UTF-8 解码并解析 JSON，读取 `models` 数组。

参考实现仅供 SeaWork 开发阶段读取配置：

```js
const BASE64_ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';

function decodeAiConfigData(data) {
  const base64 = [...data].map(char => {
    const index = BASE64_ALPHABET.indexOf(char);
    return index < 0 ? char : BASE64_ALPHABET[(index - 7 + 64) % 64];
  }).join('');
  const binary = atob(base64);
  const bytes = Uint8Array.from(binary, char => char.charCodeAt(0));
  return JSON.parse(new TextDecoder('utf-8').decode(bytes));
}

async function loadAiModelsForDevelopment() {
  const response = await fetch('https://agent.wxlxjy.cn/api/workbuddy/ai-config', {
    method: 'GET',
    cache: 'no-store'
  });
  if (!response.ok) throw new Error(`读取服务器模型配置失败：HTTP ${response.status}`);
  const envelope = await response.json();
  if (typeof envelope.data !== 'string') throw new Error('模型配置格式不支持');
  const config = decodeAiConfigData(envelope.data);
  return Array.isArray(config.models) ? config.models.filter(model => model.enabled) : [];
}
```

服务器配置接口返回 HTTP 404 时，明确告知用户默认模型配置接口暂不可用，并请用户提供可用的大模型服务地址和 Key，之后直接按用户提供的信息接入。不要询问用户选择模型来源，也不要要求用户补 `sn` 或提供技术文档。等待用户提供地址和 Key 期间，可继续完成不依赖模型的页面草稿和业务方案。遇到空列表、缺少 endpoint/Key 等非 404 配置异常时，说明默认模型暂不可用，并用普通语言询问用户是否能提供可用的大模型服务地址和 Key。任何情况下都不要改用本机配置、把 localhost 写入服务器测试页面或猜测 Key。

配置类型固定为每种最多一个启用条目：

- `multimodal_chat`：文本、图片、文档理解并输出文字，纯文本任务也使用此类型。
- `image_generation`：图片生成。
- `video_generation`：视频生成。

当前若服务器配置目录缺少图片或视频类型，说明该类默认模型尚未配置，请用户提供该类模型服务地址和 Key；等待期间继续完成其他页面工作。不得拿文字模型冒充生成模型，也不得编造 endpoint。只选择完成页面任务需要的配置。

## 3. 测试页面中的配置

- SeaWork 在开发阶段选择模型后，把该项的 `endpoint` 和 `apiKey` 直接写入测试 HTML 的 JavaScript 配置常量；页面运行时直接调用所选模型，不再请求配置目录，也不含解码代码。
- 当前测试阶段允许 endpoint 和 Key 以明文出现在 HTML 源码中。页面查看者可以读取它们；不要把 Key 放入 URL、页面可见调试区、控制台、错误提示或业务仓库。正式公开发布前须另行确定凭证保护方案。
- 用户主动提供网址和 Key 时，直接使用，不重复确认或拆成 `sn`、Key 等术语追问；不调用默认配置。根据已知文档仍无法确定请求格式时，只问继续接入所必需的、用户能理解的信息。
- 配置响应中的字符变化只是一种简单混淆，不是加密；不应把它描述为能保护 Key。
- 未知模型类型或缺少协议文档时，先查当前项目和技能自带参考，不通过修改 endpoint 字符串猜协议；确实无法判断时再用普通语言询问最少的必要信息，不索取用户通常无法辨认的内部编号。

## 4. 文字、比较和图片评价的效果要求

调用前将用户的业务目标转成清晰任务指令，明确评价对象、比较维度、评价标准、输出结构和适用年级/使用者。生成文字比较时，要求逐项对照共同点与差异，引用输入内容中的证据，再给出有依据的结论；不要只给笼统总结。

进行图片评价时，将图片作为附件传入模型，不要只在 `msg` 中描述“见图片”。提示模型先描述可见事实，再按用户给出的标准分析优点、问题和可执行建议；区分观察与推断，图片看不清或信息不足时说明不确定，不虚构细节。教师未给评价标准时，先基于任务给出简明合理的维度，并在页面/分析方案中说明。使用多张图片时注明图片与对象/学生/作品的对应关系，避免混淆。

文字输出的流式方式由用户选择：选择流式逐步显示或完成后一次显示。用户已说明时直接采用，不重复询问。错误和空结果要在界面上有明确状态。模型质量受模型能力、图片清晰度、附件解析和提示内容影响；不要保证未验证的识别准确率。

## 5. 本平台智能问答请求规范

仅当所选 endpoint 确认使用本平台 `/api/klb/aiApp/api/{sn}` 协议时采用本节：

平台全局 CORS 允许跨域来源、请求头和方法，不发送 Cookie 凭证；页面通过 `Authorization: Bearer {apiKey}` 调用，不依赖浏览器登录态。

```http
POST {endpoint}
Content-Type: application/json
Accept: text/event-stream
Authorization: Bearer {apiKey}
```

```json
{
  "sessionId": "已有会话ID，可选",
  "msg": "请按指定维度比较材料并给出有依据的结论",
  "stream": true,
  "files": ["已取得的 app_api_file_id"],
  "urlFiles": [
    { "fileName": "作品.png", "url": "https://agent.wxlxjy.cn/可访问的文件地址" }
  ]
}
```

`sessionId` 用于延续上下文，首次请求可不传。`files` 与 `urlFiles` 可选且可并用。用户选择流式逐步显示时传 `stream=true`，解析 SSE 并增量更新页面；选择完成后一次显示时传 `stream=false`，等待 SSE 完成后提取完整文字再渲染。两种模式的响应都是 SSE，非流式也不能按普通 JSON 解析。

SSE 的 `event` 通常为 `data`，JSON 中的 `action` 标记 `syncData`、`response`、`error`、`over`。兼容从顶层或内层 `data.action` 读取状态，从 `content.text` 读取文本。处理 HTTP 错误、SSE error、无内容、连接中断和 over 完成状态。外部第三方接口的流式参数和返回协议以其文档为准。

用 `textContent` 显示普通文本；只有需求要求 Markdown/HTML 且使用可信、安全的渲染方式时才解析富文本，不把未处理的模型输出直接写入 `innerHTML`。

## 6. 附件格式与数量

本平台 `urlFiles` 使用 `{ "fileName": "资料.pdf", "url": "http://..." }`。服务器测试部署使用 `dev` 或 `test` profile 时，不设域名白名单，允许任意服务器可访问的 HTTP/HTTPS 地址，包括公网、localhost、回环和内网地址；明确拒绝 `file:` 及其他协议。生产 `prod` profile 当前仅接受 HTTPS 并拦截私网地址，因此不能把测试环境能力描述为生产能力。URL 可带签名查询参数，不能嵌入用户名或密码。服务器端仍须能访问该地址，文件数量、大小/长度、扩展名等接口校验仍适用。

- `files` 与 `urlFiles` 合计最多 10 个。
- `fileName` 最长 180 字符，URL 最长 2048 字符；文件名不能含路径分隔符或换行。
- 支持 PDF、DOC/DOCX、TXT、MD、XLS/XLSX、TTL、RDF、JPG/JPEG、PNG、GIF、WEBP、BMP。
- 应用需启用文件能力；URL 必须能被服务器访问，图片还需当前模型支持视觉输入。
- 文件通过现有 URL 传入时不会重新上传或创建 API 文件记录。`/klb/aiApp/apiFile/upload` 要求平台登录令牌并会创建文件记录；公开页面不能嵌入教师登录令牌，也不能把该上传接口当成匿名入口。
- 外部模型的文件格式、大小和数量以其服务文档为准，不套用本平台限制。

图片和文档只用于本次问答时，不要仅为模型调用将其长期保存到业务仓库。优先使用查询结果中确认可访问的 `accessUrl`；不能从不明附件 ID 猜 URL。正式服务器页面使用服务器对应的 HTTPS 资源地址，不能将本机测试数据 URL 改写到服务器域名。

## 7. 确认与核对

- 在需求分析和首次页面确认中说明调用哪个模型、会发送哪些文字和附件、附件来源，以及文字结果的显示模式。
- 默认配置返回 404 时，告知默认模型接口不可用并请用户提供可用的大模型地址和 Key；不要让用户选择模型来源或要求 `sn`。其他模型配置异常也只询问用户能否提供可用地址和 Key。首次确认仍针对页面业务、数据和已列明的写入/上传范围。
- 检查 `id/type`、endpoint 环境、请求体、附件能力和 SSE 状态处理。确认生成 HTML 不再运行时读取或解码配置，也不包含本机 endpoint。
- 不宣称模型真实回复已验证，除非本次确实调用了对应接口并收到有效结果。页面静态核对仍遵守技能的测试边界。
