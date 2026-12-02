/** Stroke model and rendering for the drawing sheet (SPEC §6.1). Pure canvas code, no React. */

/** Fixed internal resolution: A4 at 150 dpi (210 : 297). */
export const CANVAS_WIDTH = 1240;
export const CANVAS_HEIGHT = 1754;

/**
 * Slider sizes are "roughly screen px at a normal sheet size". A sheet about 620 CSS px
 * wide is normal, so 1 slider unit = CANVAS_WIDTH / 620 = 2 canvas px.
 */
export const NOMINAL_SHEET_CSS_WIDTH = 620;
export const SIZE_TO_CANVAS = CANVAS_WIDTH / NOMINAL_SHEET_CSS_WIDTH;

export type Tool = 'pencil' | 'eraser';

export interface Point {
  x: number;
  y: number;
}

export interface Stroke {
  tool: Tool;
  /** Line width in canvas px. */
  size: number;
  /** Pencil opacity 0.1–1 (ignored by the eraser). */
  alpha: number;
  points: Point[];
}

export function createLayerCanvas(): HTMLCanvasElement {
  const c = document.createElement('canvas');
  c.width = CANVAS_WIDTH;
  c.height = CANVAS_HEIGHT;
  return c;
}

/**
 * Draw one stroke. Smoothing: quadratic curves through the midpoints of consecutive
 * points. A tap without movement draws a dot. The eraser uses destination-out, so it
 * must only ever be drawn onto the transparent stroke layer.
 */
export function drawStroke(ctx: CanvasRenderingContext2D, s: Stroke): void {
  const p = s.points;
  if (p.length === 0) return;
  ctx.save();
  ctx.globalCompositeOperation = s.tool === 'eraser' ? 'destination-out' : 'source-over';
  const color = s.tool === 'eraser' ? '#000' : `rgba(24,24,26,${s.alpha})`;
  ctx.strokeStyle = color;
  ctx.fillStyle = color;
  ctx.lineWidth = s.size;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  const isDot = p.every((q) => q.x === p[0].x && q.y === p[0].y);
  if (isDot) {
    ctx.beginPath();
    ctx.arc(p[0].x, p[0].y, s.size / 2, 0, Math.PI * 2);
    ctx.fill();
  } else {
    ctx.beginPath();
    ctx.moveTo(p[0].x, p[0].y);
    for (let i = 1; i < p.length - 1; i++) {
      const mx = (p[i].x + p[i + 1].x) / 2;
      const my = (p[i].y + p[i + 1].y) / 2;
      ctx.quadraticCurveTo(p[i].x, p[i].y, mx, my);
    }
    const last = p[p.length - 1];
    ctx.lineTo(last.x, last.y);
    ctx.stroke();
  }
  ctx.restore();
}

export function renderStrokes(ctx: CanvasRenderingContext2D, strokes: readonly Stroke[]): void {
  ctx.clearRect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);
  for (const s of strokes) drawStroke(ctx, s);
}

export const hasPencilInk = (strokes: readonly Stroke[]) => strokes.some((s) => s.tool === 'pencil');

/** PNG of the strokes composited on white, at the internal resolution (SPEC §6.1 Export). */
export function exportStrokesPng(strokes: readonly Stroke[]): Promise<Blob> {
  const layer = createLayerCanvas();
  renderStrokes(layer.getContext('2d')!, strokes); // eraser acts on this layer only

  const out = createLayerCanvas();
  const octx = out.getContext('2d')!;
  octx.fillStyle = '#ffffff';
  octx.fillRect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);
  octx.drawImage(layer, 0, 0);

  return new Promise((resolve, reject) =>
    out.toBlob((b) => (b ? resolve(b) : reject(new Error('could not export the drawing as PNG'))), 'image/png'),
  );
}
