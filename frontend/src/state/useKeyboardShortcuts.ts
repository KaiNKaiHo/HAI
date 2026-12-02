import { useEffect } from 'react';
import type { Action } from './reducer';

const NON_TEXT_INPUTS = new Set(['range', 'checkbox', 'radio', 'button', 'submit', 'reset', 'color', 'file', 'image']);

/** True while the user is typing (text inputs, textareas, contenteditable). */
function isTyping(el: EventTarget | null): boolean {
  if (!(el instanceof HTMLElement)) return false;
  if (el.isContentEditable || el instanceof HTMLTextAreaElement) return true;
  return el instanceof HTMLInputElement && !NON_TEXT_INPUTS.has(el.type);
}

/** Arrow keys belong to any focused form control (text caret, slider value, …). */
function ownsArrowKeys(el: EventTarget | null): boolean {
  return el instanceof HTMLInputElement || el instanceof HTMLTextAreaElement || el instanceof HTMLSelectElement;
}

/**
 * Ctrl+Z undo, Ctrl+Y / Ctrl+Shift+Z redo, ←/→ previous/next step (SPEC §6.1, §6.4).
 * Ignored while typing in the attribute form.
 */
export function useKeyboardShortcuts(dispatch: React.Dispatch<Action>) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.altKey || e.isComposing) return;
      const mod = e.ctrlKey || e.metaKey;
      const key = e.key.toLowerCase();

      if (mod && (key === 'z' || key === 'y')) {
        if (isTyping(e.target)) return; // native text undo
        e.preventDefault();
        dispatch({ type: key === 'z' && !e.shiftKey ? 'undo' : 'redo' });
        return;
      }
      if (!mod && !e.shiftKey && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) {
        if (ownsArrowKeys(e.target)) return;
        e.preventDefault();
        dispatch({ type: 'stepBy', delta: e.key === 'ArrowLeft' ? -1 : 1 });
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [dispatch]);
}
