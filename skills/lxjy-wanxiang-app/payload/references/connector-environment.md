# SeaWork 开放平台连接器环境

- 客户端显示名称：`梁溪教育万象应用连接器`
- MCP 地址：`https://agent.wxlxjy.cn/api/workbuddy/mcp`
- MCP Server key：`lxjy-wanxiang-app`（与 Connector 的 `source` 一致）
- 开放平台唯一 source：`lxjy-wanxiang-app`（平台要求的小写英文标识，非用户显示名称）
- 启动顺序：先检查 SeaWork 技能市场中的本技能、专家市场中的“梁溪教育万象应用开发专家”，发现新版先更新并重新加载；再查连接器市场，有新版先更新。市场查询成功且找到连接器时使用它；只有成功查询后确认未收录时才回退本地自定义连接器。市场查询、检查或更新失败时停止，不能当作未收录处理。
- 本地回退时将下列 `mcpServers` 项合并进现有配置，保留其他服务器配置。不得覆盖整个文件。找不到或无法编辑配置文件时，提示用户手动合并：

```json
{
  "mcpServers": {
    "lxjy-wanxiang-app": {
      "type": "streamableHttp",
      "url": "https://agent.wxlxjy.cn/api/workbuddy/mcp",
      "timeout": 30000
    }
  }
}
```

- 写入配置后提醒用户重启 SeaWork，并暂停业务流程。重启后在“连接器 → 自定义连接器”授权登录；检查所需工具并调用 `who_am_i`。全部通过后才可开始需求分析和本地预览。市场连接器已存在但未连接或验证失败时，不回退到本地配置；引导修复市场连接器，未就绪则停止。
- SeaWork 的连接器机制负责 OAuth 登录、Token 保管与刷新，并在 MCP 工具调用时自动携带；技能与上传脚本均不读取登录令牌。
- 本技能只调用客户端提供的 MCP 工具，不接收账号密码、Token，也不直接请求该 URL。
- 唯一例外是文件直传：已登录连接器调用 `prepare_application_upload` 签发单文件短时上传票据后，由技能脚本携带该票据向 `https://agent.wxlxjy.cn/api/workbuddy/upload` 提交本地文件，不进行第二次 OAuth 登录。
