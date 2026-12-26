"""OCR service using PaddleOCR with layout-preserving text reconstruction.

For PDFs:
- If a selectable text layer exists and `prefer_pdf_text_layer=True`, PyMuPDF
  extracts it directly with zero OCR noise.
- For scanned PDFs or image pages, pages are rendered and passed to PaddleOCR.
"""

from __future__ import annotations

import logging
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import get_settings
from app.core.exceptions import OCREngineError
from app.schemas.api import OCRBlock, OCRFileResult

logger = logging.getLogger(__name__)

_CODE_PATTERNS = re.compile(
    r"(^\s*(def |class |import |from |const |let |var |function |public |private |#include|SELECT |CREATE ))"
    r"|([{}\[\];]{1}\s*$)|(Traceback \(most recent call last\))|(File \".*\", line \d+)|(->|=>|::|==|!=)"
)
_HEADING_PATTERNS = re.compile(r"^(#{1,6}\s+.+|(\d+\.)+\s+[A-Z].+|[A-Z][A-Z0-9\s\-:]{3,60})$")


def _looks_code_like(line: str) -> bool:
    if line.startswith(("    ", "\t")):
        return True
    return bool(_CODE_PATTERNS.search(line))


def _looks_heading_like(line: str) -> bool:
    stripped = line.strip()
    if not stripped or len(stripped) > 90:
        return False
    if stripped.endswith((".", ",", ";")) and not stripped.startswith("#"):
        return False
    return bool(_HEADING_PATTERNS.match(stripped))


class OCRService:
    """Lazy-loading PaddleOCR wrapper with PDF text-layer support."""

    def __init__(self):
        self.settings = get_settings()
        self._ocr_engine: Any = None
        self._paddle_available: Optional[bool] = None
        self._init_error: Optional[str] = None
        self._pymupdf_available: bool = self._check_pymupdf()

    @staticmethod
    def _check_pymupdf() -> bool:
        try:
            import pymupdf  # noqa: F401
            return True
        except ImportError:
            return False

    def _check_paddle_installed(self) -> bool:
        if self._paddle_available is None:
            try:
                import paddleocr  # noqa: F401
                self._paddle_available = True
            except ImportError as exc:
                self._paddle_available = False
                self._init_error = (
                    "PaddleOCR is not installed in this Python environment. "
                    "Install optional OCR dependencies from backend/requirements-ml.txt "
                    f"(Python 3.9–3.12 recommended). Details: {exc}"
                )
        return self._paddle_available

    def get_status(self) -> Dict[str, Any]:
        installed = self._check_paddle_installed()
        return {
            "engine": "PaddleOCR",
            "installed": installed,
            "loaded": self._ocr_engine is not None,
            "lang": self.settings.ocr_lang,
            "use_gpu": self.settings.ocr_use_gpu,
            "pdf_text_layer_available": self._pymupdf_available,
            "notes": (
                "PaddleOCR ready for lazy initialization on first image OCR request."
                if installed and self._ocr_engine is None
                else (
                    "PaddleOCR loaded and ready."
                    if self._ocr_engine is not None
                    else (self._init_error or "PaddleOCR unavailable.")
                )
            ),
        }

    def _ensure_engine(self):
        if self._ocr_engine is not None:
            return self._ocr_engine
        if not self._check_paddle_installed():
            raise OCREngineError(
                self._init_error
                or "PaddleOCR is not installed. Run `pip install -r backend/requirements-ml.txt`."
            )
        try:
            from paddleocr import PaddleOCR

            # Support both PaddleOCR 2.x and 3.x signatures gracefully
            try:
                self._ocr_engine = PaddleOCR(
                    use_angle_cls=True,
                    lang=self.settings.ocr_lang,
                    use_gpu=self.settings.ocr_use_gpu,
                    show_log=False,
                )
            except TypeError:
                self._ocr_engine = PaddleOCR(lang=self.settings.ocr_lang)
            return self._ocr_engine
        except Exception as exc:
            self._init_error = f"Failed to initialize PaddleOCR: {exc}"
            raise OCREngineError(self._init_error, status_code=500) from exc

    @staticmethod
    def _reconstruct_lines(
        raw_items: List[Tuple[List[List[float]], str, float]],
        preserve_layout: bool = True,
    ) -> Tuple[str, List[OCRBlock]]:
        """Sort bounding boxes into natural reading order and preserve line breaks/indentation."""
        if not raw_items:
            return "", []

        entries = []
        heights = []
        for bbox, text, conf in raw_items:
            if not text or not text.strip():
                continue
            ys = [pt[1] for pt in bbox]
            xs = [pt[0] for pt in bbox]
            y_top, y_bot = min(ys), max(ys)
            x_left = min(xs)
            height = max(1.0, y_bot - y_top)
            heights.append(height)
            entries.append(
                {
                    "bbox": bbox,
                    "text": text,
                    "conf": float(conf) if conf is not None else None,
                    "y_mid": (y_top + y_bot) / 2.0,
                    "y_top": y_top,
                    "x_left": x_left,
                    "height": height,
                }
            )

        if not entries:
            return "", []

        median_h = sorted(heights)[len(heights) // 2]
        entries.sort(key=lambda e: (e["y_mid"], e["x_left"]))

        # Group boxes on the same visual row
        rows: List[List[Dict[str, Any]]] = []
        for item in entries:
            if not rows:
                rows.append([item])
                continue
            prev_row_y = sum(x["y_mid"] for x in rows[-1]) / len(rows[-1])
            if abs(item["y_mid"] - prev_row_y) <= median_h * 0.65:
                rows[-1].append(item)
            else:
                rows.append([item])

        lines: List[str] = []
        blocks: List[OCRBlock] = []
        min_x = min(e["x_left"] for e in entries)
        prev_y_mid: Optional[float] = None

        for row in rows:
            row.sort(key=lambda e: e["x_left"])
            row_y_mid = sum(x["y_mid"] for x in row) / len(row)

            # Insert blank line for vertical paragraph gaps
            if preserve_layout and prev_y_mid is not None:
                gap = row_y_mid - prev_y_mid
                if gap > median_h * 1.9:
                    lines.append("")

            # Preserve approximate left indentation for code blocks
            indent = ""
            if preserve_layout:
                dx = row[0]["x_left"] - min_x
                if dx > median_h * 1.2:
                    spaces = min(16, int(round(dx / max(6.0, median_h * 0.45))))
                    indent = " " * spaces

            line_text = indent + " ".join(part["text"].strip() for part in row)
            lines.append(line_text)
            avg_conf = (
                sum(p["conf"] for p in row if p["conf"] is not None)
                / max(1, sum(1 for p in row if p["conf"] is not None))
            )
            blocks.append(
                OCRBlock(
                    text=line_text,
                    confidence=round(avg_conf, 4),
                    bbox=row[0]["bbox"],
                    is_code_like=_looks_code_like(line_text),
                    is_heading_like=_looks_heading_like(line_text),
                )
            )
            prev_y_mid = row_y_mid

        return "\n".join(lines), blocks

    def _run_paddle_on_source(
        self,
        source: Any,
        page_num: int = 1,
        preserve_layout: bool = True,
    ) -> Tuple[str, List[OCRBlock]]:
        engine = self._ensure_engine()
        result = engine.ocr(source, cls=True) if hasattr(engine, "ocr") else engine.predict(source)
        raw_items: List[Tuple[List[List[float]], str, float]] = []

        # Parse PaddleOCR 2.x output: [[ [bbox, (text, conf)], ... ]]
        if isinstance(result, list) and result:
            page_res = result[0]
            if isinstance(page_res, list):
                for line in page_res:
                    if isinstance(line, (list, tuple)) and len(line) == 2:
                        bbox, info = line
                        if isinstance(info, (list, tuple)) and len(info) == 2:
                            raw_items.append((bbox, str(info[0]), float(info[1])))
            elif isinstance(page_res, dict) and "rec_texts" in page_res:
                # PaddleOCR 3.x dict format
                texts = page_res.get("rec_texts", [])
                scores = page_res.get("rec_scores", [1.0] * len(texts))
                polys = page_res.get("rec_polys") or page_res.get("dt_polys") or []
                for idx, txt in enumerate(texts):
                    poly = polys[idx].tolist() if idx < len(polys) and hasattr(polys[idx], "tolist") else []
                    score = float(scores[idx]) if idx < len(scores) else 0.0
                    raw_items.append((poly, str(txt), score))

        text, blocks = self._reconstruct_lines(raw_items, preserve_layout=preserve_layout)
        for blk in blocks:
            blk.page = page_num
        return text, blocks

    def extract_from_file(
        self,
        file_id: str,
        filename: str,
        file_path: Path,
        extension: str,
        *,
        prefer_pdf_text_layer: bool = True,
        preserve_layout: bool = True,
    ) -> OCRFileResult:
        start = time.perf_counter()
        warnings: List[str] = []

        if extension == ".pdf":
            return self._extract_pdf(
                file_id=file_id,
                filename=filename,
                file_path=file_path,
                prefer_pdf_text_layer=prefer_pdf_text_layer,
                preserve_layout=preserve_layout,
                start=start,
            )

        # Image file -> PaddleOCR
        if not self._check_paddle_installed():
            duration = int((time.perf_counter() - start) * 1000)
            warnings.append(
                self._init_error
                or "PaddleOCR is not installed. Paste or edit text manually in the Extracted Text tab, "
                "or install backend/requirements-ml.txt on a compatible environment."
            )
            return OCRFileResult(
                file_id=file_id,
                filename=filename,
                engine_used="unavailable (PaddleOCR not installed)",
                status="warning",
                extracted_text="",
                page_count=1,
                block_count=0,
                warnings=warnings,
                duration_ms=duration,
            )

        try:
            text, blocks = self._run_paddle_on_source(
                str(file_path), page_num=1, preserve_layout=preserve_layout
            )
            confs = [b.confidence for b in blocks if b.confidence is not None]
            avg_conf = round(sum(confs) / len(confs), 4) if confs else None
            if not text.strip():
                warnings.append("PaddleOCR completed but detected no readable text in this image.")
            return OCRFileResult(
                file_id=file_id,
                filename=filename,
                engine_used="PaddleOCR",
                status="completed" if text.strip() else "warning",
                extracted_text=text,
                page_count=1,
                block_count=len(blocks),
                avg_confidence=avg_conf,
                blocks=blocks,
                warnings=warnings,
                duration_ms=int((time.perf_counter() - start) * 1000),
            )
        except Exception as exc:
            logger.exception("OCR failed for %s", filename)
            return OCRFileResult(
                file_id=file_id,
                filename=filename,
                engine_used="PaddleOCR",
                status="failed",
                extracted_text="",
                page_count=1,
                warnings=[f"OCR extraction error: {exc}"],
                duration_ms=int((time.perf_counter() - start) * 1000),
            )

    def _extract_pdf(
        self,
        *,
        file_id: str,
        filename: str,
        file_path: Path,
        prefer_pdf_text_layer: bool,
        preserve_layout: bool,
        start: float,
    ) -> OCRFileResult:
        warnings: List[str] = []
        if not self._pymupdf_available:
            return OCRFileResult(
                file_id=file_id,
                filename=filename,
                engine_used="unavailable (PyMuPDF missing)",
                status="failed",
                extracted_text="",
                warnings=["PyMuPDF is required for PDF processing. Install `pymupdf`."],
                duration_ms=int((time.perf_counter() - start) * 1000),
            )

        import pymupdf as fitz

        page_texts: List[str] = []
        all_blocks: List[OCRBlock] = []
        used_text_layer = False
        used_ocr = False

        with fitz.open(str(file_path)) as doc:
            page_count = len(doc)
            for idx, page in enumerate(doc, start=1):
                direct_text = page.get_text("text") if prefer_pdf_text_layer else ""
                if direct_text and direct_text.strip():
                    used_text_layer = True
                    cleaned = direct_text.strip("\r\n")
                    page_texts.append(
                        f"--- Page {idx} ---\n{cleaned}" if page_count > 1 else cleaned
                    )
                    for line in cleaned.splitlines():
                        if line.strip():
                            all_blocks.append(
                                OCRBlock(
                                    text=line,
                                    confidence=1.0,
                                    page=idx,
                                    is_code_like=_looks_code_like(line),
                                    is_heading_like=_looks_heading_like(line),
                                )
                            )
                    continue

                # Scanned page -> render image & run PaddleOCR
                if not self._check_paddle_installed():
                    warnings.append(
                        f"Page {idx} appears scanned/image-only and PaddleOCR is not installed."
                    )
                    continue

                import numpy as np

                pix = page.get_pixmap(matrix=fitz.Matrix(self.settings.pdf_render_scale, self.settings.pdf_render_scale))
                img_np = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
                if pix.n == 4:
                    img_np = img_np[:, :, :3]
                txt, blks = self._run_paddle_on_source(
                    img_np, page_num=idx, preserve_layout=preserve_layout
                )
                used_ocr = True
                if txt.strip():
                    page_texts.append(
                        f"--- Page {idx} ---\n{txt}" if page_count > 1 else txt
                    )
                    all_blocks.extend(blks)

        combined = "\n\n".join(page_texts)
        if used_text_layer and used_ocr:
            engine = "PyMuPDF + PaddleOCR"
        elif used_text_layer:
            engine = "PyMuPDF (PDF text layer)"
        elif used_ocr:
            engine = "PaddleOCR"
        else:
            engine = "none"

        confs = [b.confidence for b in all_blocks if b.confidence is not None]
        avg_conf = round(sum(confs) / len(confs), 4) if confs else None

        status = "completed" if combined.strip() and not warnings else ("partial" if combined.strip() else "warning")
        return OCRFileResult(
            file_id=file_id,
            filename=filename,
            engine_used=engine,
            status=status,  # type: ignore[arg-type]
            extracted_text=combined,
            page_count=page_count,
            block_count=len(all_blocks),
            avg_confidence=avg_conf,
            blocks=all_blocks[:300],
            warnings=warnings,
            duration_ms=int((time.perf_counter() - start) * 1000),
        )


_ocr_service: Optional[OCRService] = None


def get_ocr_service() -> OCRService:
    global _ocr_service
    if _ocr_service is None:
        _ocr_service = OCRService()
    return _ocr_service
