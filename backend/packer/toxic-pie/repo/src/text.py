"""Tokenizer for the tf-idf vectorizer.

Kept as a module-level function (not a lambda or a closure) on purpose: the fitted
vectorizer pickles a *reference* to it by dotted path, so it has to be importable as
`src.text.tokenize` at load time. Move or rename it and previously-saved bundles stop
unpickling. Found that out the annoying way. -- M.
"""
import re
import string

_RE_TOK = re.compile(f"([{string.punctuation}“”¨«»®´·º½¾¿¡§£₤‘’])")


def tokenize(s):
    # pad punctuation with spaces so it splits into its own tokens, then whitespace-split
    return _RE_TOK.sub(r" \1 ", s).split()
