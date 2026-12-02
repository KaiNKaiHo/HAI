import type { Tool } from '../canvas/strokes';

/** Slider ranges and defaults (SPEC §6.2). Sizes are roughly screen px at a normal sheet size. */
export const TOOL_SIZES: Record<Tool, { min: number; max: number; default: number }> = {
  pencil: { min: 1, max: 40, default: 4 },
  eraser: { min: 5, max: 120, default: 30 },
};

/** Darkness slider, in percent. Stored in state as 0.1–1. */
export const DARKNESS_PERCENT = { min: 10, max: 100, default: 85 };

/** Opacity of the Show Shadow overlay on the left sheet (SPEC §11). */
export const SHADOW_OPACITY = 0.28;

/**
 * While a pen was seen over the canvas within this many ms, touch input is
 * ignored so a resting palm cannot draw (SPEC §11).
 */
export const PEN_TOUCH_GUARD_MS = 1500;
