"""Optional AI helper shared by every module.

AI is never required. Every caller must check ``enabled()`` (or catch
``AINotAvailable``) and fall back to a screen where a person types or picks
the answer. Settings live in "SME AI Settings" (System Manager only).

Two providers, both called over plain HTTPS with ``requests`` so the apps keep
zero extra Python packages and install offline:

- "Local model": any OpenAI-compatible server in the office, such as Ollama
  serving qwen3-vl:8b. Photos never leave the building. No web search.
- "Claude API": Anthropic's Messages API. Can also search the web.
"""

from __future__ import annotations

import base64
import json
import re

import frappe
import requests

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"
# Server-side refusal fallback (beta) so one refused request does not fail the job.
ANTHROPIC_BETAS = "server-side-fallback-2026-07-01"
WEB_SEARCH_TOOL = {"type": "web_search_20260318", "name": "web_search", "max_uses": 5}


class AINotAvailable(Exception):
	"""AI is off, not set up, or did not answer. Callers fall back to manual entry."""


def settings():
	return frappe.get_cached_doc("SME AI Settings")


def enabled() -> bool:
	try:
		return (settings().provider or "Off") != "Off"
	except frappe.DoesNotExistError:
		return False


def can_search_web() -> bool:
	s = settings()
	return s.provider == "Claude API" and bool(s.allow_web_search)


def status() -> dict:
	"""What the screens may offer: {"enabled", "web", "provider"}."""
	if not enabled():
		return {"enabled": False, "web": False, "provider": "Off"}
	return {"enabled": True, "web": can_search_web(), "provider": settings().provider}


def ask(
	prompt: str,
	*,
	system: str = "",
	images: list[tuple[bytes, str]] | None = None,
	pdf: bytes | None = None,
	web: bool = False,
	max_tokens: int = 4000,
) -> str:
	"""Ask the configured model and return its text answer.

	images: list of (bytes, mime type). pdf: one PDF (Claude API only; for the
	local model pass extracted text in the prompt instead).
	Raises AINotAvailable on any problem, so callers have one thing to catch.
	"""
	if not enabled():
		raise AINotAvailable("AI is off")
	s = settings()
	try:
		if s.provider == "Local model":
			if web:
				raise AINotAvailable("The local model cannot search the web")
			return _ask_local(s, prompt, system, images or [], max_tokens)
		if s.provider == "Claude API":
			return _ask_claude(s, prompt, system, images or [], pdf, web and can_search_web(), max_tokens)
	except AINotAvailable:
		raise
	except Exception as e:  # network, timeouts, bad answers: all mean "do it by hand"
		frappe.log_error(title="AI helper failed", message=frappe.get_traceback())
		raise AINotAvailable(str(e)) from e
	raise AINotAvailable(f"Unknown AI provider {s.provider}")


def ask_json(prompt: str, **kw) -> dict:
	"""Like ask(), but the answer must be one JSON object (we find it in the text)."""
	text = ask(prompt + "\n\nAnswer with one JSON object only, no other text.", **kw)
	return parse_json(text)


def parse_json(text: str) -> dict:
	text = (text or "").strip()
	fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
	if fenced:
		text = fenced.group(1)
	start, end = text.find("{"), text.rfind("}")
	if start == -1 or end <= start:
		raise AINotAvailable("The AI did not give an answer we can read")
	try:
		data = json.loads(text[start : end + 1])
	except ValueError as e:
		raise AINotAvailable("The AI did not give an answer we can read") from e
	if not isinstance(data, dict):
		raise AINotAvailable("The AI did not give an answer we can read")
	return data


# ---------------------------------------------------------------- providers


def _timeout(s) -> int:
	return int(s.timeout_seconds or 120)


def _ask_local(s, prompt, system, images, max_tokens) -> str:
	url = (s.local_url or "").rstrip("/")
	if not url:
		raise AINotAvailable("No address set for the local AI PC")
	content = [{"type": "text", "text": prompt}]
	for data, mime in images:
		content.append(
			{
				"type": "image_url",
				"image_url": {"url": f"data:{mime};base64,{base64.b64encode(data).decode()}"},
			}
		)
	messages = ([{"role": "system", "content": system}] if system else []) + [
		{"role": "user", "content": content}
	]
	r = requests.post(
		f"{url}/chat/completions",
		json={"model": s.local_model, "messages": messages, "max_tokens": max_tokens, "stream": False},
		timeout=_timeout(s),
	)
	r.raise_for_status()
	return r.json()["choices"][0]["message"]["content"] or ""


def _ask_claude(s, prompt, system, images, pdf, web, max_tokens) -> str:
	key = s.get_password("claude_api_key", raise_exception=False)
	if not key:
		raise AINotAvailable("No Claude API key set")
	content = []
	for data, mime in images:
		content.append(
			{
				"type": "image",
				"source": {"type": "base64", "media_type": mime, "data": base64.b64encode(data).decode()},
			}
		)
	if pdf:
		content.append(
			{
				"type": "document",
				"source": {
					"type": "base64",
					"media_type": "application/pdf",
					"data": base64.b64encode(pdf).decode(),
				},
			}
		)
	content.append({"type": "text", "text": prompt})
	body = {
		"model": s.claude_model or "claude-opus-5-5",
		"max_tokens": max_tokens,
		"messages": [{"role": "user", "content": content}],
		"output_config": {"effort": "medium"},
		"fallbacks": "default",
	}
	if system:
		body["system"] = system
	if web:
		body["tools"] = [WEB_SEARCH_TOOL]
	headers = {
		"x-api-key": key,
		"anthropic-version": ANTHROPIC_VERSION,
		"anthropic-beta": ANTHROPIC_BETAS,
		"content-type": "application/json",
	}
	messages = body["messages"]
	# Web search can pause a long turn; continue it a few times at most.
	for _ in range(4):
		r = requests.post(ANTHROPIC_URL, json=body, headers=headers, timeout=_timeout(s))
		r.raise_for_status()
		answer = r.json()
		if answer.get("stop_reason") == "refusal":
			raise AINotAvailable("The AI declined this request")
		if answer.get("stop_reason") != "pause_turn":
			break
		messages.append({"role": "assistant", "content": answer["content"]})
	return "".join(b.get("text", "") for b in answer.get("content", []) if b.get("type") == "text")


@frappe.whitelist(methods=["POST"])
def test_connection() -> dict:
	"""Button on SME AI Settings: one tiny request so the owner sees it works."""
	frappe.only_for("System Manager")
	try:
		answer = ask("Reply with the single word OK.", max_tokens=200)
	except AINotAvailable as e:
		return {"ok": False, "message": str(e)}
	return {"ok": True, "message": answer.strip()[:100]}
