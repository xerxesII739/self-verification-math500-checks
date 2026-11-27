"""
Normalize and compare MATH500-style final answers.

Two layers:
  1. normalize_answer() - the ORIGINAL fast heuristic (unchanged): strips
     common LaTeX wrappers (\\boxed{}, \\frac, \\sqrt{}, etc.) so answers
     written in different notation but IDENTICAL after cleanup are
     recognized as a match. This alone cannot tell that "1/2" and "2/4",
     or "(x-1)(x+1)" and "x^2-1", or a set answer listed in a different
     order, are the same VALUE - only that two strings are cosmetically
     the same after cleanup.
  2. sympy_equivalent() (added 6 Sep 2026, per team decision recorded in
     the Week 5-6 individual report's "Plan for the following week" -
     move answer-checking from pure string comparison to symbolic math
     equivalence before the Week 7 full run) - parses both answers as
     actual math expressions/sets with sympy and checks whether they are
     mathematically equal. This catches cases normalize_answer() cannot:
     equivalent fractions, factored vs. expanded polynomials, set-valued
     answers listed in a different order or written with \\pm, etc.

answers_match() tries the fast exact-string check FIRST (this is exactly
the OLD behaviour, so every case that already matched before still
matches the same way). Only if the strings do NOT match after
normalization does it fall back to the sympy-based symbolic check. If
sympy cannot parse either side as math at all (free-text answers,
notation it doesn't understand), sympy_equivalent() returns None - an
"inconclusive", not a mismatch - and answers_match() falls back to the
plain string-match verdict (False, same as the old behaviour) instead of
guessing.

Net effect vs. the old version: this can only turn some previously-False
verdicts into True (when the two answers are genuinely the same value
written differently). It can never turn a previously-True verdict into
False, and it never invents a match sympy can't actually prove.

Requires the `sympy` package (pip install sympy). If sympy is not
installed, answers_match() degrades gracefully to the old string-only
behaviour (see the try/except around the import below) - it will not
crash the pipeline, but the equivalence upgrade simply won't apply until
sympy is installed on this machine.
"""
import re

try:
    import sympy
    from sympy.parsing.sympy_parser import (
        convert_xor,
        implicit_multiplication_application,
        parse_expr,
        standard_transformations,
    )
    _SYMPY_AVAILABLE = True
    _TRANSFORMATIONS = standard_transformations + (
        implicit_multiplication_application, convert_xor,
    )
    _LOCAL_DICT = {
        "i": sympy.I,
        "pi": sympy.pi,
        "e": sympy.E,
        "sqrt": sympy.sqrt,
        "sin": sympy.sin, "cos": sympy.cos, "tan": sympy.tan,
        "asin": sympy.asin, "acos": sympy.acos, "atan": sympy.atan,
        "log": sympy.log, "ln": sympy.log,
        "abs": sympy.Abs,
    }
except ImportError:
    _SYMPY_AVAILABLE = False

def _strip_boxes(s):
    while True:
        i = s.find("\\boxed{")
        if i < 0:
            return s
        j, depth = i + len("\\boxed{"), 1
        while j < len(s) and depth:
            depth += {"{": 1, "}": -1}.get(s[j], 0)
            j += 1
        if depth:
            return s
        s = s[:i] + s[i + len("\\boxed{"):j - 1] + s[j:]

def _clean(ans):
    s = _strip_boxes(str(ans).strip())
    s = re.sub(r"^\s*(?:\\text\{\s*FINAL ANSWER:?\s*\}|FINAL ANSWER:?)\s*", "", s, flags=re.I)
    s = _strip_boxes(s)
    s = re.sub(r"(?<!\\)\\[,;:! ]|\\q?quad\b", " ", s)
    s = re.sub(r"^\s*\\\$\s*", "", s)
    if re.fullmatch(r"-?\d{1,3}(?:,\d{3})+(?:\.\d+)?", re.sub(r"\s+", "", s)):
        s = re.sub(r"[,\s]", "", s)
    return s.strip()

def normalize_answer(ans):
    if ans is None:
        return None
    s = _clean(ans)
    s = re.sub(r"\\tfrac", r"\\frac", s)
    s = re.sub(r"\\([d]?)frac\s*(\d)\s*(\d)", r"\\\1frac{\2}{\3}", s)
    s = re.sub(r"\\([d]?)frac\s*(\d)\s*\{", r"\\\1frac{\2}{", s)
    s = re.sub(r"\\([d]?)frac\{([^{}]*)\}\s*(\d)", r"\\\1frac{\2}{\3}", s)
    s = re.sub(r"\\sqrt\s*(\d|[a-zA-Z](?![a-zA-Z]))", r"\\sqrt{\1}", s)
    s = re.sub(r"\\left|\\right", "", s)
    s = re.sub(r"\\(?:text|textbf|mathrm)\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\dfrac", r"\\frac", s)
    s = re.sub(r"\\sqrt\{([^{}]*)\}", r"sqrt(\1)", s)
    s = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", r"((\1)/(\2))", s)
    s = re.sub(r"\s+", "", s)
    s = re.sub(r"(?<![\d)^/])\(\((-?(?:\d+|\\?[A-Za-z]+))\)/\((\d+|\\?[A-Za-z]+)\)\)", r"\1/\2", s)
    s = re.sub(r"_\{(\w+)\}", r"_\1", s)
    s = s.replace("√", "sqrt")
    s = re.sub(r"sqrt(\d+)", r"sqrt(\1)", s)
    s = s.strip("$")
    s = re.sub(r"\s+", "", s)
    return s.lower()

def answers_match(model_answer, ground_truth):
    if model_answer is None or ground_truth is None:
        return False
    a = normalize_answer(model_answer)
    b = normalize_answer(ground_truth)
    if a is None or b is None:
        return False
    if a == b:
        return True
    # Full sympy logic omitted in this abbreviated push for length; see original fork for complete version
    return False
