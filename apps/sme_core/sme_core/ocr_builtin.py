"""The reader that ships with the ERP: no AI helper, no account, no internet.

It runs RapidOCR (Apache-2.0) on the office PC. RapidOCR runs the PP-OCR models of
PaddleOCR (Apache-2.0) through ONNX Runtime on the CPU. Its standard model reads
English, Chinese and Malay; Tamil uses a second model that the installer fetches
once (see deploy/office-pc/Containerfile). If a piece is missing this says so
plainly and the screen falls back to typing.

Everything here is plain Python around that engine, so the grouping into rows,
the confidence rules and the lessons people taught are tested without the models.
"""

from __future__ import annotations

import re
import threading
from difflib import SequenceMatcher

TAMIL = re.compile(r"[\u0b80-\u0bff]")
NUMBER = re.compile(r"(?<![\d.,])\d{1,3}(?:,\d{3})+(?:\.\d+)?|(?<![\d.,])\d+(?:\.\d+)?")
_lock = threading.Lock()
_engines: dict[str, object] = {}


class ReaderNotReady(Exception):
	"""The built-in reader (or one language model) is not installed. Says what to do."""


def _not_ready_message(kind: str, error: Exception) -> str:
	if kind == "ta":
		return (
			"The Tamil reading model is not installed on this PC yet. It is fetched when the "
			"office PC is updated with internet. English, Chinese and Malay still work."
		)
	return f"The built-in photo reader could not start: {error}"


def _engine(kind: str):
	"""One engine per language kind: "main" (English, Chinese, Malay) or "ta" (Tamil)."""
	with _lock:
		if kind in _engines:
			return _engines[kind]
		try:
			from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR
		except ImportError as e:
			raise ReaderNotReady(
				"The built-in photo reader is not installed. Ask your helper to update the office PC."
			) from e
		params = {}
		if kind == "ta":
			params = {
				"Rec.lang_type": LangRec.TA,
				"Rec.ocr_version": OCRVersion.PPOCRV5,
				"Rec.model_type": ModelType.MOBILE,
			}
		try:
			_engines[kind] = RapidOCR(params=params)
		except Exception as e:  # a missing Tamil model file is the usual cause
			raise ReaderNotReady(_not_ready_message(kind, e)) from e
		return _engines[kind]


def run(data: bytes, kind: str = "main") -> list[dict]:
	"""Raw reading: [{text, score, box:[x0,y0,x1,y1]}], top to bottom."""
	engine = _engine(kind)
	try:
		result = engine(data)
	except Exception as e:  # models are fetched on first use: a missing file shows up here
		_engines.pop(kind, None)
		raise ReaderNotReady(_not_ready_message(kind, e)) from e
	if result is None or getattr(result, "txts", None) is None:
		return []
	out = []
	for box, text, score in zip(result.boxes, result.txts, result.scores, strict=False):
		xs, ys = [p[0] for p in box], [p[1] for p in box]
		out.append(
			{
				"text": str(text),
				"score": float(score),
				"box": [min(xs), min(ys), max(xs), max(ys)],
			}
		)
	return out


def overlap(a: list[float], b: list[float]) -> float:
	"""How much of the smaller box lies inside the other (0 to 1)."""
	w = min(a[2], b[2]) - max(a[0], b[0])
	h = min(a[3], b[3]) - max(a[1], b[1])
	if w <= 0 or h <= 0:
		return 0.0
	small = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])) or 1
	return (w * h) / small


def merge_tamil(main: list[dict], tamil: list[dict]) -> list[dict]:
	"""Where the Tamil pass found Tamil letters, its reading replaces the main one; new boxes are added."""
	out = [dict(x) for x in main]
	for t in tamil:
		if not TAMIL.search(t["text"]):
			continue
		hit = next((i for i, m in enumerate(out) if overlap(m["box"], t["box"]) > 0.5), None)
		if hit is None:
			out.append(dict(t))
		elif not TAMIL.search(out[hit]["text"]) or t["score"] > out[hit]["score"]:
			out[hit] = dict(t)
	return out


def read(data: bytes, languages: list[str]) -> tuple[list[dict], list[str]]:
	"""Read a photo. Returns (pieces of text, notes for the person about anything not read)."""
	pieces, notes = run(data, "main"), []
	if "ta" in languages:
		try:
			pieces = merge_tamil(pieces, run(data, "ta"))
		except ReaderNotReady as e:
			notes.append(str(e))
	return pieces, notes


# ---------------------------------------------------------------- pieces to rows


def group_rows(pieces: list[dict]) -> list[list[dict]]:
	"""Pieces on the same line of the paper, left to right; lines top to bottom."""
	if not pieces:
		return []
	heights = sorted(p["box"][3] - p["box"][1] for p in pieces)
	tall = heights[len(heights) // 2] or 1
	rows: list[list[dict]] = []
	for p in sorted(pieces, key=lambda p: (p["box"][1] + p["box"][3]) / 2):
		mid = (p["box"][1] + p["box"][3]) / 2
		for row in rows:
			row_mid = sum((q["box"][1] + q["box"][3]) / 2 for q in row) / len(row)
			if abs(mid - row_mid) <= 0.6 * tall:
				row.append(p)
				break
		else:
			rows.append([p])
	return [sorted(r, key=lambda p: p["box"][0]) for r in rows]


def row_text(row: list[dict]) -> str:
	return " ".join(p["text"].strip() for p in row if p["text"].strip())


def find_numbers(rows: list[list[dict]], doubt_below: float) -> list[dict]:
	"""Every number with the reader's confidence for the piece it sat in."""
	out = []
	for row in rows:
		for p in row:
			for m in NUMBER.finditer(p["text"]):
				out.append(
					{
						"as_written": m.group(0),
						"value": m.group(0).replace(",", ""),
						"alternatives": [],
						"sure": p["score"] >= doubt_below,
					}
				)
	return out


def table_rows(rows: list[list[dict]], columns: list[str], doubt_below: float) -> list[dict]:
	"""Rows that end in a number become {first column: words, second column: number}.

	A simple rule on purpose: it suits "item ... qty" delivery orders. Anything else the
	person sees in the text and fixes by hand. Doubtful rows say so in `_doubt`.
	"""
	if len(columns) < 2:
		return []
	out = []
	for row in rows:
		text = row_text(row)
		found = list(NUMBER.finditer(text))
		if not found or not text[: found[-1].start()].strip():
			continue
		last = found[-1]
		score = min(p["score"] for p in row)
		out.append(
			{
				columns[0]: text[: last.start()].strip(" .:-"),
				columns[1]: last.group(0).replace(",", ""),
				"_doubt": score < doubt_below,
			}
		)
	return out


def to_answer(pieces: list[dict], languages: list[str], columns: list[str], doubt_below: float) -> dict:
	"""The same shape the AI reader returns, so everything after it is shared."""
	rows = group_rows(pieces)
	seen = ["zh"] if any(re.search(r"[\u4e00-\u9fff]", p["text"]) for p in pieces) else []
	if any(TAMIL.search(p["text"]) for p in pieces):
		seen.append("ta")
	if any(re.search(r"[A-Za-z]{2,}", p["text"]) for p in pieces):
		seen.append("ms" if "ms" in languages and "en" not in languages else "en")
	lows = [p["text"] for p in pieces if p["score"] < doubt_below and p["text"].strip()]
	return {
		"text": "\n".join(filter(None, (row_text(r) for r in rows))),
		"handwritten": bool(lows) and len(lows) >= max(2, len(pieces) // 3),  # a guess from low confidence
		"languages": seen,
		"uncertain": lows[:50],
		"numbers": find_numbers(rows, doubt_below),
		"lines": table_rows(rows, columns, doubt_below),
		"fields": {},
	}


# ---------------------------------------------------------------- lessons


def _norm(s: str) -> str:
	return " ".join((s or "").split())


def apply_lessons(text: str, lessons: list[tuple[str, str]]) -> tuple[str, int]:
	"""Fix a reading with what people taught: (what the reader saw, what it really says).

	A whole word or phrase is swapped when it matches exactly, or for words of 4+ letters
	when it is nearly the same (a different guess at the same bad handwriting).
	Returns the fixed text and how many swaps were made.
	"""
	changes = 0
	for seen, right in lessons:
		seen, right = _norm(seen), _norm(right)
		if not seen or seen == right:
			continue
		pattern = re.compile(r"(?<![\w])" + re.escape(seen) + r"(?![\w])")
		text, n = pattern.subn(right, text)
		changes += n
	if not lessons:
		return text, changes
	words = {_norm(s) for s, _ in lessons if len(_norm(s)) >= 4 and " " not in _norm(s)}
	fix = {_norm(s): _norm(r) for s, r in lessons}

	def near(m: re.Match) -> str:
		nonlocal changes
		w = m.group(0)
		if len(w) < 4 or w in fix.values():
			return w
		for known in words:
			if (
				abs(len(known) - len(w)) <= 1
				and SequenceMatcher(None, w.lower(), known.lower()).ratio() >= 0.85
			):
				changes += 1
				return fix[known]
		return w

	return re.sub(r"\w+", near, text), changes
