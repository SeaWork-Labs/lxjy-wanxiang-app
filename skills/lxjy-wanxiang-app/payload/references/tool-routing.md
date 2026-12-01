# MCP 工具路由与契约

## 前置检查

在任何需求分析或页面预览前，按[连接器环境](connector-environment.md)检查版本、选择连接器并完成授权。确认所需工具由正确环境的连接器暴露后，调用 `who_am_i`。任何检查失败都停止全部业务流程；不要让用户提供 Access Token。

授权生命周期：

1. 连接器市场中存在该连接器：使用市场连接器；未连接时引导用户在客户端完成连接和授权。
2. 市场中找不到：仅按[连接器环境](connector-environment.md)回退本地自定义连接器；提示重启 SeaWork，再到“连接器 → 自定义连接器”完成首次授权。授权后调用 `who_am_i`。
3. 已授权：`who_am_i` 成功即继续，不重复要求登录。
4. OAuth Token 过期：优先由 SeaWork 的连接器机制刷新；刷新失败或授权被撤销时才要求重新登录授权。
5. 身份变化：重新读取项目绑定和上下文，禁止沿用前一用户的 `appCode` 或资源标识。

Skill 不直接调用登录页面，不收集账号、密码、验证码、Token 或客户端密钥。

`prepare_application_upload` 是已登录后的单文件上传票据签发，不是第二次 OAuth 登录；它返回约 5 分钟有效的 `ticket` 和 `uploadUrl`。SeaWork 客户端如另行要求工具执行确认，应按客户端交互处理，不把它当作平台 OAuth 授权。

| 意图 | 工具 | 关键输入 | 结果用途 | 确认要求 |
|---|---|---|---|---|
| 解析项目绑定 | `resolve_project_binding` | `externalProjectKey` | 判断新建或修改 | 无 |
| 查找当前用户项目 | `list_project_context` | 无 | 本地项目文件缺失时恢复已有项目键，避免重复建应用 | 无 |
| 查找已有应用 | `list_available_applications` | 可选的应用名称关键词 | 返回当前授权用户应用的名称、用途、创建时间及内部编码，供按名称选择 | 无 |
| 读取完整项目上下文 | `get_project_context` | `externalProjectKey` | 获取应用、仓库、页面、版本和权限 | 无 |
| 创建并绑定应用 | `create_project_application` | 项目键、名称、说明 | 返回 `appCode` | 第一步整体确认后 |
| 绑定已有应用 | `bind_project_application` | 项目键、`appCode` | 建立唯一绑定 | 第一步明确选择并整体确认后 |
| 准备应用仓库 | `ensure_application_repository` | `appCode`、`roleCode`、名称、用途 | 创建或复用仓库 | 第一步整体确认后 |
| 获取最新开发指导 | `get_application_development_guide` | 项目键、`appCode`、格式 | 真实接口与 Markdown 指导 | 无 |
| 签发单文件上传票据 | `prepare_application_upload` | 项目键、`appCode`、类型、文件名、字节数、SHA256 | 返回短时 `ticket` 和 multipart 地址；不重新登录 | 第一步整体确认后连续执行 |
| 提交本地文件 | `scripts/upload_file.py upload` | 本地文件、连接器返回的地址和上传票据 | 成功返回 `contentId`、访问地址、页面二维码图片地址；失败返回具体文件校验、安全拦截或权限原因 | 第一步整体确认后连续执行 |
| 查询已有页面 | `list_page_versions` | 项目键、`appCode` | 核对上传结果和恢复状态 | 无 |

项目根目录的 `.wanxiang-app-project.json` 仅记录 `externalProjectKey`、`appCode`、`mcpEndpoint`，不保存 OAuth Token、上传票据或仓库密钥。助手内部首次生成项目键时使用稳定的不透明标识（如 UUID），不要求用户起名或确认键值；首次创建或绑定后必须从连接器复查 `ACTIVE` 状态及应用编码，再写该文件。后续会话先读文件、再向连接器复核。文件缺失时先用 `list_project_context` 恢复已有绑定；复用尚未绑定的应用时用 `list_available_applications` 搜索当前用户应用。不能仅凭名称猜测编码或重新创建；服务端与本地记录冲突时，用应用名称和业务影响请用户选择目标，不让用户排查技术键值。

`validate_page_draft`、`upload_application_resource`、`publish_page`、`rollback_page` 为旧版兼容工具，不属于新文件交付流程。它们的 Base64 参数和版本状态不能替代直接上传后的真实 `accessUrl`。`contentId` 必须保留为字符串，不经 JavaScript 数值转换。

`query_records` 和 `submit_test_record` 不属于默认交付流程：只在用户实际使用后反馈故障、并明确要求排查时按当次授权范围使用。`submit_test_record` 直接写入仓库，并不验证页面所用公开 JSON 提交接口，也不会自动清理记录；不得把它的成功当作页面提交已验证。

## 必要返回信息

`get_project_context` 至少需要返回：

- 项目绑定状态和 `externalProjectKey`；
- 应用 ID、`appCode`、名称、说明和状态；
- 仓库 ID、`repoCode`、`roleCode`、名称、用途、状态和查询配置；
- 页面/资源概况以及已有访问地址；
- 当前授权用户允许的操作。

`get_application_development_guide` 至少需要返回：

- `structuredContext`：应用、仓库和实际接口的机器可读结构；
- `developmentGuideMarkdown`：完整 AI 开发指导；
- `guideVersion`、`generatedAt` 和环境标识；
- 上下文缺失或配置异常清单。

其中每个仓库的结构化接口至少应提供：接口用途、HTTP 方法、完整 URL、允许参数、请求体类型、成功响应路径、记录 ID 路径、附件限制和查询配置。URL 必须来自服务端当前环境，不允许 Skill 根据基址、Access Key 或 `repoCode` 自行拼接。

如果上下文或开发指导工具未实现、返回“尚未实现”或缺少关键字段，可以保留和继续检查本地静态页面，但停止真实接口接入和平台上传。不要使用旧对话、仓库名称或手工拼接地址替代。

## Scope 与异常

Scope 不足时报告缺少的权限并停止相关动作。绑定冲突、应用不属于当前用户、`appCode` 与项目绑定不一致、仓库候选不唯一、验证失败都不可通过改名或新建替代资源绕过。

网络超时后：读取类工具可以重试；创建应用或实际上传结果不明时先读取绑定或现有页面状态，再决定是否重试。`prepare_application_upload` 只签发票据、不上传文件，票据过期或签发结果不明时可重新申请。上传票据只提交给连接器返回的同环境地址，不放进页面、持久文件或报告；不把 OAuth Token 传给脚本。
