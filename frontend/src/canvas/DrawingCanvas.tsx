/**
 * The learner's single drawing surface (SPEC §6.1).
 *
 * - Fixed internal resolution, scaled by CSS; pointer coordinates mapped with getBoundingClientRect().
 * - Pointer Events for mouse, pen and touch. Pen = mouse (no pressure).
 * - Committed strokes live in an offscreen bitmap. While drawing, the visible canvas shows
 *   committed + current stroke, so a semi-transparent stroke never darkens where it overlaps itself.
 * - The stroke list itself is app state (undo/redo); this component keeps the bitmap in sync.
 */
import { useCallback, useEffect, useLayoutEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from 'react';
import { PEN_TOUCH_GUARD_MS } from '../config/tools';
import { useTutor } from '../state/TutorContext';
import {
  CANVAS_HEIGHT,
  CANVAS_WIDTH,
  NOMINAL_SHEET_CSS_WIDTH,
  SIZE_TO_CANVAS,
  createLayerCanvas,
  drawStroke,
  renderStrokes,
  type Point,
  type Stroke,
} from './strokes';

interface ActiveStroke {
  stroke: Stroke;
  pointerId: number;
  pointerType: string;
}

/** Circle cursor showing the eraser's real size on screen (browsers cap cursors at 128 px). */
function eraserCursor(diameter: number): string {
  const d = Math.round(Math.min(Math.max(diameter, 6), 126));
  const s = d + 2;
  const r = d / 2;
  const svg =
    `<svg xmlns="http://www.w3.org/2000/svg" width="${s}" height="${s}">` +
    `<circle cx="${s / 2}" cy="${s / 2}" r="${r}" fill="rgba(255,255,255,0.35)" stroke="#555" stroke-width="1"/></svg>`;
  return `url("data:image/svg+xml,${encodeURIComponent(svg)}") ${Math.round(s / 2)} ${Math.round(s / 2)}, cell`;
}

export function DrawingCanvas() {
  const { state, dispatch } = useTutor();
  const { tool, size, darkness, busy, strokes } = state;

  const canvasRef = useRef<HTMLCanvasElement>(null);
  const committedRef = useRef<HTMLCanvasElement | null>(null);
  const syncedStrokesRef = useRef<Stroke[]>([]);
  const activeRef = useRef<ActiveStroke | null>(null);
  /** Finished stroke that is not in app state yet (keeps it visible until the re-render). */
  const pendingRef = useRef<Stroke | null>(null);
  const frameRef = useRef(0);
  const lastPenAtRef = useRef(-Infinity);
  const [cssWidth, setCssWidth] = useState(NOMINAL_SHEET_CSS_WIDTH);

  // Latest tool settings for the pointer handlers.
  const settingsRef = useRef({ tool, size, darkness, busy });
  settingsRef.current = { tool, size, darkness, busy };

  const committed = () => (committedRef.current ??= createLayerCanvas());

  const paint = useCallback(() => {
    frameRef.current = 0;
    const ctx = canvasRef.current?.getContext('2d');
    if (!ctx) return;
    ctx.clearRect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);
    ctx.drawImage(committed(), 0, 0);
    if (pendingRef.current) drawStroke(ctx, pendingRef.current);
    if (activeRef.current) drawStroke(ctx, activeRef.current.stroke);
  }, []);

  const schedulePaint = useCallback(() => {
    if (!frameRef.current) frameRef.current = requestAnimationFrame(paint);
  }, [paint]);

  useEffect(
    () => () => {
      cancelAnimationFrame(frameRef.current);
      frameRef.current = 0;
    },
    [],
  );

  // Keep the committed bitmap in sync with the stroke list (commit, undo, redo, clear).
  useLayoutEffect(() => {
    const prev = syncedStrokesRef.current;
    if (strokes === prev) return;
    const ctx = committed().getContext('2d')!;
    const appendedOne =
      strokes.length === prev.length + 1 && (prev.length === 0 || strokes[prev.length - 1] === prev[prev.length - 1]);
    if (appendedOne) drawStroke(ctx, strokes[strokes.length - 1]);
    else renderStrokes(ctx, strokes);
    syncedStrokesRef.current = strokes;
    pendingRef.current = null;
    paint();
  }, [strokes, paint]);

  // Track the on-screen width, for the eraser cursor.
  useEffect(() => {
    const el = canvasRef.current;
    if (!el) return;
    const ro = new ResizeObserver(([entry]) => setCssWidth(entry.contentRect.width || NOMINAL_SHEET_CSS_WIDTH));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const toCanvasPoint = (e: { clientX: number; clientY: number }): Point => {
    const r = canvasRef.current!.getBoundingClientRect();
    return {
      x: ((e.clientX - r.left) * CANVAS_WIDTH) / r.width,
      y: ((e.clientY - r.top) * CANVAS_HEIGHT) / r.height,
    };
  };

  const penInUse = () =>
    activeRef.current?.pointerType === 'pen' || performance.now() - lastPenAtRef.current < PEN_TOUCH_GUARD_MS;

  const onPointerDown = (e: ReactPointerEvent<HTMLCanvasElement>) => {
    if (e.pointerType === 'pen') lastPenAtRef.current = performance.now();
    const s = settingsRef.current;
    if (s.busy || !e.isPrimary || e.button !== 0) return;
    // Palm rejection: ignore touch while the pen is in use.
    if (e.pointerType === 'touch' && penInUse()) return;

    const active = activeRef.current;
    if (active) {
      // A pen landing during a (likely palm) touch stroke wins; otherwise keep the current stroke.
      if (!(e.pointerType === 'pen' && active.pointerType === 'touch')) return;
      activeRef.current = null;
    }

    e.preventDefault();
    // Take focus away from sliders / text fields so shortcuts and arrow keys work after drawing.
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
    e.currentTarget.setPointerCapture(e.pointerId);

    activeRef.current = {
      pointerId: e.pointerId,
      pointerType: e.pointerType,
      stroke: {
        tool: s.tool,
        size: s.size[s.tool] * SIZE_TO_CANVAS,
        alpha: s.tool === 'pencil' ? s.darkness : 1,
        points: [toCanvasPoint(e)],
      },
    };
    schedulePaint();
  };

  const onPointerMove = (e: ReactPointerEvent<HTMLCanvasElement>) => {
    if (e.pointerType === 'pen') lastPenAtRef.current = performance.now(); // includes hover
    const active = activeRef.current;
    if (!active || e.pointerId !== active.pointerId) return;
    const native = e.nativeEvent;
    const events = typeof native.getCoalescedEvents === 'function' ? native.getCoalescedEvents() : [];
    const pts = active.stroke.points;
    for (const ev of events.length ? events : [native]) {
      const p = toCanvasPoint(ev);
      const last = pts[pts.length - 1];
      if (p.x !== last.x || p.y !== last.y) pts.push(p);
    }
    schedulePaint();
  };

  const finishStroke = (e: ReactPointerEvent<HTMLCanvasElement>) => {
    const active = activeRef.current;
    if (!active || e.pointerId !== active.pointerId) return;
    activeRef.current = null;
    pendingRef.current = active.stroke;
    dispatch({ type: 'commitStroke', stroke: active.stroke });
    schedulePaint();
  };

  const cursor =
    busy ? 'progress' : tool === 'eraser' ? eraserCursor((size.eraser * SIZE_TO_CANVAS * cssWidth) / CANVAS_WIDTH) : 'crosshair';

  return (
    <canvas
      ref={canvasRef}
      className="draw-canvas"
      width={CANVAS_WIDTH}
      height={CANVAS_HEIGHT}
      style={{ cursor }}
      aria-label="Drawing canvas"
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={finishStroke}
      onPointerCancel={finishStroke}
      onLostPointerCapture={finishStroke}
      onContextMenu={(e) => e.preventDefault()}
    />
  );
}
