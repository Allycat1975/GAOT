"""Vendor and family identity for the judge != producer rule (spec O-07).

A provider field is a *spelling*, not an identity. ``deepseek``, ``deepseek-ai``,
``deepseek/deepseek-chat``, ``deepseek_chat``, ``deepseek.ai``,
``DeepSeek-V4.1-Flash`` and ``ollama-cloud/deepseek-v4.1-flash`` are all ways of
saying DeepSeek, and a judge on any of them is still the producer judging its own
work. Comparing the strings refused a copy-paste and nothing else: the hard block
was bypassed by punctuation.

So a spelling is reduced to the *families* it names:

* each path segment names whoever it belongs to — ``ollama-cloud/deepseek-v4.1-flash``
  names two, the host family ``ollama`` and the vendor family ``deepseek``;
* separators (``/``, ``-``, ``_``, ``.``, whitespace) are not names, so ``deepseek.ai``,
  ``deepseek-ai`` and ``deepseek_chat`` reach the same token;
* qualifiers and version suffixes are not names either: ``-ai``, ``-chat``,
  ``-instruct``, ``-flash``, ``-large``, ``-v4``, ``-4.1`` are packaging, not ownership;
* a model name names its vendor: ``claude-sonnet-4-5`` reduces to ``{"anthropic"}``.

The function is pure and total — a string in, a frozenset of family keys out. No
network, no config file, no module state: the same spelling always normalises the
same way. Splitting is one character class with a ``+`` and the suffix strip is an
anchored ``$`` match, so there is no expression here that can backtrack.

**An empty frozenset is the fail-closed answer.** If a spelling names no family
this table knows, the pair cannot be *shown* to differ, and "cannot be shown to
differ" is not "differs": an unknown vendor is not a different vendor.
``panel.run_panel`` refuses on an empty result rather than admitting the judge.

The table is a vocabulary, not a registry: adding a vendor is adding its aliases
here, and a provider that is missing simply fails closed instead of being admitted.
"""
from __future__ import annotations

import re

#: Everything that is not a letter or a digit separates names.
_SEPARATOR = re.compile(r"[^a-z0-9]+")

#: A bare version, not a name: ``v4``, ``4``, ``1``. Anchored, no nesting.
_VERSION = re.compile(r"^v?\d+$")

#: A version glued to a name: ``gpt4`` is ``gpt``, ``deepseekv2`` is ``deepseek``.
_TRAILING_VERSION = re.compile(r"v?\d+$")

#: Qualifiers: how a model is packaged or served, never whose it is.
_QUALIFIERS = frozenset({
    "ai", "api", "base", "big", "chat", "cloud", "code", "coder", "fast",
    "flash", "hosted", "instruct", "latest", "lite", "max", "medium", "mini",
    "nano", "preview", "pro", "server", "small", "stable", "turbo", "ultra",
    "xl", "xxl",
    "gguf", "hf", "q4", "q8", "fp16", "bf16", "int4", "int8",
    "co", "com", "io", "net", "org", "www",
})

#: Family -> single tokens that name it. Model names name their vendor; a serving
#: host (``ollama``, ``openrouter``) is a family of its own, because it serves
#: whatever it is pointed at and only its model id says whose model ran.
_FAMILIES = {
    # vendors
    "anthropic": ("anthropic", "claude", "sonnet", "opus", "haiku"),
    "openai": ("openai", "gpt", "chatgpt", "davinci", "o1", "o3", "o4"),
    "deepseek": ("deepseek", "deepseekai", "deepseekcoder"),
    "google": ("google", "gemini", "gemma", "deepmind", "bard", "palm"),
    "meta": ("meta", "llama", "facebook"),
    "mistral": ("mistral", "mistralai", "mixtral", "codestral", "magistral"),
    "qwen": ("qwen", "alibaba", "dashscope", "tongyi"),
    "xai": ("xai", "grok"),
    "cohere": ("cohere", "command"),
    "microsoft": ("microsoft", "phi", "copilot"),
    "nvidia": ("nvidia", "nemotron"),
    "moonshot": ("moonshot", "kimi"),
    "zhipu": ("zhipu", "glm"),
    "perplexity": ("perplexity", "sonar"),
    "amazon": ("amazon", "titan", "nova"),
    # serving hosts: not vendors, and not each other
    "ollama": ("ollama",),
    "openrouter": ("openrouter",),
    "together": ("together", "togetherai"),
    "groq": ("groq",),
    "fireworks": ("fireworks",),
    "huggingface": ("huggingface", "transformers"),
    "vllm": ("vllm",),
    "lmstudio": ("lmstudio",),
    "llamacpp": ("llamacpp",),
    "azure": ("azure",),
    "bedrock": ("bedrock",),
    "vertex": ("vertex", "vertexai"),
    # the harness itself: a deterministic oracle has no model to share
    "deterministic": ("deterministic",),
}

_FAMILY_OF = {
    token: family
    for family, tokens in _FAMILIES.items()
    for token in tokens
}

#: Names whose own spelling carries no separator, so an underscore or a dot inside
#: them (``open_ai``, ``deep.seek``) is invisible to token splitting. Matched only
#: against the *whole* spelling with separators removed, never as a substring.
_COMPACT_NAMES = frozenset({
    "anthropic", "openai", "deepseek", "google", "mistral", "cohere",
    "ollama", "openrouter", "huggingface", "deterministic",
})


def _family_of(token: str) -> str | None:
    """The family one token names, or None if it names none."""
    if not token or token in _QUALIFIERS or _VERSION.match(token):
        return None
    family = _FAMILY_OF.get(token)
    if family is not None:
        return family
    stem = _TRAILING_VERSION.sub("", token)
    if stem and stem != token:
        return _FAMILY_OF.get(stem)
    return None


def provider_families(provider) -> frozenset:
    """Every family a provider spelling names. Empty means "could not tell".

    Empty is not "different": callers must treat it as a possible collision.
    A non-string or blank value is empty too — a provider the panel cannot read
    is a provider it cannot clear.
    """
    if not isinstance(provider, str):
        return frozenset()
    text = provider.strip().lower()
    if not text:
        return frozenset()

    families = set()
    tokens = [token for token in _SEPARATOR.split(text) if token]
    for token in tokens:
        family = _family_of(token)
        if family is not None:
            families.add(family)

    # A name that only looks right once its separators are gone: 'open_ai'.
    compact = "".join(tokens)
    if compact in _COMPACT_NAMES:
        families.add(compact)

    return frozenset(families)
