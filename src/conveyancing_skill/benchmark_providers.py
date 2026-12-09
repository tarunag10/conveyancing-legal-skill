"""Credential-safe, tool-free REST adapters for synthetic benchmark candidates."""
import json
import os
import re
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

KEYS = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY"}
BUCKETS = ("input", "cached_input", "cache_write", "output")


def structured_schema(schema):
    """Keep the providers' common subset. The team applies the full contract locally."""
    result = {k: schema[k] for k in ("type", "enum", "required", "additionalProperties") if k in schema}
    if "enum" in result:
        result["type"] = "string"
    if "items" in schema:
        result["items"] = structured_schema(schema["items"])
    if "properties" in schema:
        result["properties"] = {k: structured_schema(v) for k, v in schema["properties"].items()}
    return result


def decode_json(raw):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate JSON member")
        return result

    def reject_constant(_):
        raise ValueError("Non-finite JSON constant")

    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant)


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def post_json(url, headers, body, timeout):
    request = Request(url, json.dumps(body, allow_nan=False).encode(), headers, method="POST")
    with build_opener(ProxyHandler({}), NoRedirects()).open(request, timeout=timeout) as response:
        raw = response.read(4_000_001)
    if len(raw) > 4_000_000:
        raise ValueError("Provider response too large")
    return decode_json(raw)


def token_usage(raw, provider):
    if provider == "openai":
        data = raw.get("usage") or {}
        cached = (data.get("input_tokens_details") or {}).get("cached_tokens", 0)
        counts = (data.get("input_tokens"), cached, 0, data.get("output_tokens"))
    elif provider == "anthropic":
        data = raw.get("usage") or {}
        counts = (data.get("input_tokens"), data.get("cache_read_input_tokens") or 0,
                  data.get("cache_creation_input_tokens") or 0, data.get("output_tokens"))
    else:
        data = raw.get("usageMetadata") or {}
        cached = data.get("cachedContentTokenCount", 0)
        counts = (data.get("promptTokenCount"), cached, 0, data.get("candidatesTokenCount", 0))
    if any(type(n) is not int or n < 0 for n in counts):
        return None
    input_tokens, cached, written, output = counts
    if provider in {"openai", "gemini"}:
        input_tokens -= cached
        if input_tokens < 0:
            return None
    if provider == "gemini":
        thoughts = data.get("thoughtsTokenCount", 0)
        if type(thoughts) is not int or thoughts < 0:
            return None
        output += thoughts
        if data.get("totalTokenCount") != input_tokens + cached + output:
            return None
    return dict(zip(BUCKETS, (input_tokens, cached, written, output)))


def response_text(raw, provider):
    if provider == "openai":
        if raw.get("status") != "completed":
            raise ValueError("Incomplete response")
        blocks = [part for item in raw["output"] if item["type"] == "message" for part in item["content"]]
        valid_type = "output_text"
    elif provider == "anthropic":
        if raw.get("stop_reason") != "end_turn":
            raise ValueError("Incomplete response")
        blocks = raw["content"]
        valid_type = "text"
    else:
        candidate, = raw["candidates"]
        if candidate.get("finishReason") != "STOP":
            raise ValueError("Incomplete response")
        return "".join(part["text"] for part in candidate["content"]["parts"] if not part.get("thought"))
    if any(part["type"] == "refusal" for part in blocks):
        raise ValueError("Provider refusal")
    return "".join(part["text"] for part in blocks if part["type"] == valid_type)


class RestCandidate:
    def __init__(self, provider, model, max_output_tokens, timeout, *, transport=None, approved=False):
        if provider not in KEYS or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", model):
            raise ValueError("Choose a valid provider and model ID")
        if transport is None and not approved:
            raise ValueError("Live calls require explicit approval")
        self.provider = provider
        self.model = model
        self.max_output_tokens = max_output_tokens
        self.timeout = timeout
        self.transport = transport or post_json
        self.mocked = transport is not None

    def __call__(self, instructions, payload, schema, call):
        provider = self.provider
        message = json.dumps(payload, ensure_ascii=False)
        key = "mock-credential" if self.mocked else os.environ.get(KEYS[provider])
        if not key:
            raise ValueError("Provider credential missing")
        headers = {"Content-Type": "application/json"}
        output = {"type": "json_schema", "schema": schema}
        if provider == "openai":
            url = "https://api.openai.com/v1/responses"
            headers["Authorization"] = "Bearer " + key
            body = {"model": self.model, "instructions": instructions, "input": message, "store": False,
                    "max_output_tokens": self.max_output_tokens,
                    "text": {"format": {**output, "name": "benchmark_handoff", "strict": True}}}
        elif provider == "anthropic":
            url = "https://api.anthropic.com/v1/messages"
            headers.update({"x-api-key": key, "anthropic-version": "2023-06-01"})
            body = {"model": self.model, "system": instructions, "max_tokens": self.max_output_tokens,
                    "messages": [{"role": "user", "content": message}], "output_config": {"format": output}}
        else:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
            headers["x-goog-api-key"] = key
            body = {"systemInstruction": {"parts": [{"text": instructions}]},
                    "contents": [{"role": "user", "parts": [{"text": message}]}],
                    "generationConfig": {"maxOutputTokens": self.max_output_tokens,
                                         "responseMimeType": "application/json", "responseJsonSchema": schema}}
        raw = self.transport(url, headers, body, self.timeout)
        call["usage"] = token_usage(raw, provider)
        call["returned_model"] = raw.get("modelVersion" if provider == "gemini" else "model")
        call["response_id"] = raw.get("responseId" if provider == "gemini" else "id")
        return decode_json(response_text(raw, provider))
