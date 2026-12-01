#!/usr/bin/env python3
"""Inspect a local file or send it directly to the WorkBuddy multipart upload bridge."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid

EXPECTED_UPLOAD_ORIGIN = "https://agent.wxlxjy.cn"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def format_upload_failure(status: int, detail: str, retry_after: str | None = None) -> str:
    """把上传桥接接口的 JSON 错误转换为 WorkBuddy 可执行的处理提示。"""
    message = detail.strip()
    error_code = ""
    cause_type = ""
    try:
        payload = json.loads(detail)
        if isinstance(payload, dict):
            message = str(payload.get("error") or payload.get("msg") or payload.get("message") or detail).strip()
            error_code = str(payload.get("errorCode") or "").strip()
            cause_type = str(payload.get("causeType") or "").strip()
    except json.JSONDecodeError:
        pass
    diagnostics = []
    if error_code:
        diagnostics.append(error_code)
    if cause_type:
        diagnostics.append(f"causeType={cause_type}")
    code_hint = f" [{'; '.join(diagnostics)}]" if diagnostics else ""
    if status == 401 and any(token in message for token in ("上传票据无效", "上传票据不能为空", "票据用途不符")):
        return (
            f"上传票据校验失败 HTTP {status}{code_hint}：{message}。请确认目标文件未变化，重新 inspect 并为该文件申请新票据，"
            "然后立即重新上传；不要再次使用旧票据。"
        )
    if status == 401 and error_code.startswith("TICKET_"):
        return (
            f"上传票据校验失败 HTTP {status}{code_hint}：{message}。请保留完整错误码和原因；"
            "重新 inspect 并为该文件申请新票据后立即上传。若新票据仍报相同错误，请停止连续重试并反馈日志。"
        )
    if status == 429:
        wait_hint = f"服务端 Retry-After={retry_after}。" if retry_after else "请先查看服务端是否提供 Retry-After 等待时间。"
        return (
            f"上传请求被限流 HTTP {status}：{message}。{wait_hint}不要立即重复提交；"
            "等待后先核对该文件是否已上传，确认未成功后再为该文件申请新票据并重试。"
        )
    if "安全检查未通过" in message:
        return (
            f"上传被服务端安全规则拦截 HTTP {status}：{message}。"
            "请根据具体特征修改页面或 CSS/JS 源码，重新 inspect、重新申请上传票据后再上传；"
            "不要原样重试，也不要用混淆、Base64 或拆分字符串绕过规则。"
        )
    if any(token in message for token in ("文件类型", "HTML文件", "资源仅支持", "PNG文件签名", "JPG文件签名", "不能超过20MB")):
        return (
            f"上传文件校验未通过 HTTP {status}：{message}。"
            "请修正文件扩展名、大小或图片内容后，重新 inspect 并申请新的上传票据。"
        )
    if any(token in message for token in ("项目绑定", "无权上传", "应用不存在", "绑定")):
        return f"上传项目或权限校验未通过 HTTP {status}：{message}。请重新读取项目绑定和应用上下文后再决定下一步。"
    return f"上传失败 HTTP {status}{code_hint}：{message}"


def inspect_file(path: Path) -> dict:
    if not path.is_file():
        raise ValueError("文件不存在")
    size = path.stat().st_size
    if size <= 0 or size > 20 * 1024 * 1024:
        raise ValueError("文件应为非空且不超过20MB")
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return {"fileName": path.name, "fileSize": size, "sha256": digest.hexdigest()}


def upload(path: Path, url: str, ticket: str) -> dict:
    parsed = urllib.parse.urlsplit(url)
    expected = urllib.parse.urlsplit(EXPECTED_UPLOAD_ORIGIN)
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    expected_port = expected.port or (443 if expected.scheme == "https" else 80)
    if (parsed.scheme != expected.scheme or parsed.hostname != expected.hostname or port != expected_port
            or parsed.username or parsed.password or parsed.path != "/api/workbuddy/upload"
            or parsed.query or parsed.fragment):
        raise ValueError("uploadUrl 不是连接器声明的上传端点")
    if not ticket:
        raise ValueError("缺少短时上传票据")
    metadata = inspect_file(path)
    boundary = "workbuddy-" + uuid.uuid4().hex
    preamble = (
        f"--{boundary}\r\n"
        'Content-Disposition: form-data; name="file"; filename="upload.bin"\r\n'
        "Content-Type: application/octet-stream\r\n\r\n"
    ).encode("utf-8")
    body = preamble + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode("ascii")
    request = urllib.request.Request(
        url, data=body, method="POST",
        headers={"X-Upload-Ticket": ticket, "Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    opener = urllib.request.build_opener(NoRedirect())
    try:
        with opener.open(request, timeout=60) as response:
            result = json.load(response)
    except urllib.error.HTTPError as error:
        detail = error.read(4096).decode("utf-8", "replace")
        retry_after = error.headers.get("Retry-After") if error.headers else None
        raise ValueError(format_upload_failure(error.code, detail, retry_after)) from error
    if result.get("fileSha256") != metadata["sha256"]:
        raise ValueError("服务端返回的文件摘要不匹配，请核对上传结果")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    check = subcommands.add_parser("inspect", help="输出文件名、大小和SHA256，供MCP签发上传票据")
    check.add_argument("file", type=Path)
    send = subcommands.add_parser("upload", help="使用短时上传票据直接提交文件，不经模型文本传输")
    send.add_argument("file", type=Path)
    send.add_argument("--url", required=True)
    send.add_argument("--ticket", required=True)
    args = parser.parse_args()
    try:
        result = inspect_file(args.file) if args.command == "inspect" else upload(args.file, args.url, args.ticket)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
