import { toPng } from 'html-to-image';

export const MAX_IMAGE_BYTES = 4 * 1024 * 1024; // 4MB — keep requests fast

export async function captureChart(node: HTMLElement, filename = 'chart.png'): Promise<string> {
  const dataUrl = await toPng(node, {
    pixelRatio: 2,
    backgroundColor: '#ffffff',
  });
  try {
    const blob = await (await fetch(dataUrl)).blob();
    if (blob.size > MAX_IMAGE_BYTES) {
      throw new Error(`Chart too large (${(blob.size / 1024 / 1024).toFixed(1)}MB) — capture the viewport instead.`);
    }
  } catch (e) {
    if (e instanceof Error && e.message.startsWith('Chart too large')) throw e;
    // blob check is best-effort; ignore conversion failures
  }
  return dataUrl;
}

export function fileToDataUri(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    if (!file.type.startsWith('image/')) {
      reject(new Error('Please attach an image file.'));
      return;
    }
    if (file.size > MAX_IMAGE_BYTES) {
      reject(new Error(`Image too large (${(file.size / 1024 / 1024).toFixed(1)}MB) — max 4MB.`));
      return;
    }
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(new Error('Failed to read file.'));
    reader.readAsDataURL(file);
  });
}

export function getClipboardImage(clipboardItems: DataTransferItemList): Promise<string> | null {
  for (const item of Array.from(clipboardItems)) {
    if (item.type.startsWith('image/')) {
      const file = item.getAsFile();
      if (file) return fileToDataUri(file);
    }
  }
  return null;
}

export function triggerDownload(dataUrl: string, filename: string): void {
  const a = document.createElement('a');
  a.href = dataUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
}

export function formatScanMeta(provider: string, model: string, latencyMs: number): string {
  const name = provider === 'groq' ? 'Groq' : provider === 'fallback' ? 'Offline fallback' : provider || 'unknown';
  return `Analyzed by ${name} · ${model || 'auto'} · ${Math.round(latencyMs)}ms`;
}
