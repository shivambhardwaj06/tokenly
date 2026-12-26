/**
 * Private, zero-server-cost browser OCR powered by Tesseract.js.
 *
 * Used automatically for PNG/JPG/JPEG uploads when the backend does not have
 * PaddleOCR installed (for example on Render's 512 MB free tier).
 * Images are recognized locally in a Web Worker — zero server RAM required.
 */

import { createWorker } from 'tesseract.js';

export async function runBrowserOCR(file, { onProgress } = {}) {
  const start = performance.now();
  const worker = await createWorker('eng', 1, {
    logger: (msg) => {
      if (msg.status === 'recognizing text' && typeof msg.progress === 'number') {
        onProgress?.(Math.round(msg.progress * 100), 'Recognizing text');
      } else if (msg.status === 'loading tesseract core' || msg.status === 'loading language traineddata') {
        onProgress?.(typeof msg.progress === 'number' ? Math.round(msg.progress * 100) : 0, 'Loading OCR engine');
      }
    },
  });

  try {
    const { data } = await worker.recognize(file);
    const rawText = (data?.text || '').replace(/\r\n/g, '\n').trim();
    const confidence =
      typeof data?.confidence === 'number' ? Math.max(0, Math.min(1, data.confidence / 100)) : null;
    const lines = rawText ? rawText.split('\n').filter((l) => l.trim()).length : 0;

    return {
      extracted_text: rawText,
      engine_used: 'Tesseract.js (Browser OCR)',
      status: rawText ? 'completed' : 'warning',
      block_count: lines,
      avg_confidence: confidence !== null ? Number(confidence.toFixed(4)) : null,
      warnings: rawText
        ? []
        : ['Tesseract.js completed but detected no readable text in this image.'],
      duration_ms: Math.round(performance.now() - start),
    };
  } finally {
    await worker.terminate();
  }
}
