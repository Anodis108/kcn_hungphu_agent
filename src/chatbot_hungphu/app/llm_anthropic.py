"""Backend Claude qua Anthropic SDK gốc — bật bằng LLM_PROVIDER=anthropic (LLM_MODEL vd claude-haiku-5-5).

Cùng tool, KB, guard với đường OpenAI trong agent.py; khác ở chỗ:
- thinking adaptive (model 5.5 không nhận temperature / budget_tokens), effort qua LLM_EFFORT;
- system prompt tĩnh được cache (dòng giờ hiện tại để block riêng, không làm vỡ cache);
- tool_use / tool_result theo Messages API, gửi lại nguyên response.content (giữ khối thinking);
- tool_choice luôn auto (model 5.5 từ chối any/tool) → câu số liệu mà model không gọi tool
  thì nhắc lại một lần thay cho tool_choice="required".
"""
import json
from typing import Iterator

import anthropic

from . import config
from .agent import (TOOLS, _CJK_CHECK, _LANG_DIRECTIVE, _clean, _clean_light, _dispatch_tool,
                    _flushable, _force_tool, _looks_chinese, _now_line)
from .prompts import SYSTEM_PROMPT
from .usage_log import log_usage

client = anthropic.Anthropic(api_key=config.LLM_API_KEY or None)

# Model có server-side fallback dạng "default" khi bị classifier từ chối (Haiku 5.5 thì không).
_FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5", "claude-opus-5", "claude-fable-5-1"}
_MAX_TOKENS = 16000

_REFUSAL_MSG = ("Xin lỗi, em không thể hỗ trợ yêu cầu này. Sếp hỏi về số liệu giám sát của "
                "Khu Công Nghiệp Hưng Phú giúp em nhé.")
_TRUNCATED_MSG = "Xin lỗi, câu trả lời bị cắt ngắn giữa chừng, sếp hỏi lại giúp em nhé."
_NUDGE = ("Hãy dùng công cụ run_sql để truy vấn số liệu thật trong cơ sở dữ liệu rồi mới trả lời; "
          "không được đoán hay tự nghĩ ra con số.")
_REDO_VI = ("Viết lại câu trả lời vừa rồi HOÀN TOÀN bằng tiếng Việt, tuyệt đối không dùng "
            "tiếng Trung hay tiếng Anh.")


def _tools(eager: bool) -> list:
    out = []
    for t in TOOLS:
        f = t["function"]
        tool = {"name": f["name"], "description": f["description"], "input_schema": f["parameters"]}
        if eager:  # stream: input tool về ngay khi sinh; tự kiểm tra input trước khi chạy
            tool["eager_input_streaming"] = True
        out.append(tool)
    return out


def _system(lang: str | None) -> list:
    dynamic = _now_line()
    directive = _LANG_DIRECTIVE.get((lang or "vi").lower())
    if directive:
        dynamic += "\n\n" + directive
    return [
        {"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}},
        {"type": "text", "text": dynamic},
    ]


def _messages(question: str, history: list | None) -> list:
    msgs = [
        {"role": m["role"], "content": m["content"]}
        for m in history or []
        if m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str) and m["content"].strip()
    ]
    while msgs and msgs[0]["role"] == "assistant":  # lượt đầu phải là user
        msgs.pop(0)
    msgs.append({"role": "user", "content": question})
    return msgs


def _params(system: list, msgs: list, *, stream: bool, final: bool) -> dict:
    p = dict(model=config.LLM_MODEL, max_tokens=_MAX_TOKENS, system=system, messages=msgs,
             tools=_tools(stream), thinking={"type": "adaptive"})
    if final:  # hết lượt tool → buộc trả lời bằng chữ
        p["tool_choice"] = {"type": "none"}
    if config.LLM_EFFORT:
        p["output_config"] = {"effort": config.LLM_EFFORT}
    if config.LLM_MODEL in _FALLBACK_MODELS:
        p["extra_headers"] = {"anthropic-beta": "server-side-fallback-2026-07-01"}
        p["extra_body"] = {"fallbacks": "default"}
    return p


def _text(resp) -> str:
    return "".join(b.text for b in resp.content if b.type == "text")


def _valid_input(name: str, args) -> bool:
    if not isinstance(args, dict):
        return False
    if name == "run_sql":
        return isinstance(args.get("database"), str) and isinstance(args.get("query"), str)
    return True  # make_chart: build_chart tự kiểm tra và trả lỗi


def _run_tools(resp) -> tuple[list, list]:
    """Chạy mọi tool_use trong lượt; trả (tool_result blocks, client events)."""
    results, events = [], []
    for b in resp.content:
        if b.type != "tool_use":
            continue
        if not _valid_input(b.name, b.input):
            results.append({"type": "tool_result", "tool_use_id": b.id, "is_error": True,
                            "content": json.dumps({"INVALID_JSON": json.dumps(b.input, default=str)})})
            continue
        result, event = _dispatch_tool(b.name, b.input)
        if event:
            events.append(event)
        results.append({"type": "tool_result", "tool_use_id": b.id,
                        "content": json.dumps(result, default=str, ensure_ascii=False)[:8000]})
    return results, events


def _create(system: list, msgs: list, *, final: bool):
    resp = client.messages.create(**_params(system, msgs, stream=False, final=final))
    log_usage("anthropic", config.LLM_MODEL, resp.usage)
    return resp


def _redo_vi(system: list, msgs: list, bad: str) -> str:
    resp = _create(system, msgs + [{"role": "assistant", "content": bad},
                                   {"role": "user", "content": _REDO_VI}], final=True)
    out = _text(resp)
    return out if out and not _looks_chinese(out) else bad


def _finish(system: list, msgs: list, text: str) -> str:
    if _looks_chinese(text):
        text = _redo_vi(system, msgs, text)
    return _clean(text)


def run_agent(question: str, history: list | None = None, lang: str | None = None) -> str:
    """Non-streaming (/ask)."""
    system, msgs = _system(lang), _messages(question, history)
    force, used_tool, nudged = _force_tool(question), False, False
    for rnd in range(config.MAX_TOOL_ROUNDS + 1):
        final = rnd == config.MAX_TOOL_ROUNDS
        resp = _create(system, msgs, final=final)
        if resp.stop_reason == "refusal":
            return _REFUSAL_MSG
        tool_uses = [b for b in resp.content if b.type == "tool_use"]
        if not tool_uses or final:
            if force and not used_tool and not nudged and not final:
                nudged = True
                msgs += [{"role": "assistant", "content": resp.content}, {"role": "user", "content": _NUDGE}]
                continue
            return _finish(system, msgs, _text(resp))
        if resp.stop_reason == "max_tokens":  # input tool có thể bị cắt → không chạy
            return _TRUNCATED_MSG
        results, _events = _run_tools(resp)
        used_tool = True
        msgs += [{"role": "assistant", "content": resp.content}, {"role": "user", "content": results}]
    return _TRUNCATED_MSG


def stream_agent(question: str, history: list | None = None, lang: str | None = None) -> Iterator[dict]:
    """Streaming (/chat): nhả {"delta"} của lượt trả lời, {"chart"} khi make_chart chạy."""
    system, msgs = _system(lang), _messages(question, history)
    force, used_tool, nudged = _force_tool(question), False, False
    rnd, json_retries = 0, 0
    while rnd <= config.MAX_TOOL_ROUNDS:
        final = rnd == config.MAX_TOOL_ROUNDS
        # Câu số liệu chưa gọi tool: giữ lại, không stream (có thể phải nhắc model gọi tool).
        hold = force and not used_tool and not final
        buf, sent, streaming, saw_tool = "", 0, False, False
        try:
            with client.messages.stream(**_params(system, msgs, stream=True, final=final)) as stream:
                for ev in stream:
                    if ev.type == "content_block_start" and ev.content_block.type == "tool_use":
                        saw_tool = True
                    elif ev.type == "text":
                        buf += ev.text
                        if hold or saw_tool:
                            continue
                        vis = _clean_light(buf)
                        if not streaming and len(vis) >= _CJK_CHECK:
                            streaming = not _looks_chinese(vis)
                            hold = not streaming  # CJK → gom lại, viết lại tiếng Việt ở cuối
                        if streaming:
                            flush = _flushable(vis, sent)
                            if flush:
                                yield {"delta": flush}
                                sent += len(flush)
                resp = stream.get_final_message()
        except ValueError:
            # JSON input tool không parse nổi (eager streaming) → gửi lại lượt này, có giới hạn.
            json_retries += 1
            if json_retries > 2:
                raise
            continue
        json_retries = 0
        log_usage("anthropic", config.LLM_MODEL, resp.usage)

        if resp.stop_reason == "refusal":
            if not sent:
                yield {"delta": _REFUSAL_MSG}
            return
        tool_uses = [b for b in resp.content if b.type == "tool_use"]
        if not tool_uses or final:
            if force and not used_tool and not nudged and not final and not sent:
                nudged = True
                msgs += [{"role": "assistant", "content": resp.content}, {"role": "user", "content": _NUDGE}]
                rnd += 1
                continue
            if streaming:
                tail = _clean_light(buf)[sent:].rstrip()
                if tail:
                    yield {"delta": tail}
            else:
                content = _finish(system, msgs, buf or _text(resp))
                if content:
                    yield {"delta": content}
            return
        if resp.stop_reason == "max_tokens":
            yield {"delta": _TRUNCATED_MSG}
            return
        results, events = _run_tools(resp)
        for ev in events:
            yield ev
        used_tool = True
        msgs += [{"role": "assistant", "content": resp.content}, {"role": "user", "content": results}]
        rnd += 1
    yield {"delta": _TRUNCATED_MSG}
