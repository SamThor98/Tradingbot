/**
 * Keyboard focus across innerHTML repaints.
 *
 * Panels repaint by replacing their markup, which drops focus to <body> and
 * sends keyboard and screen reader users back to the top of the page. Capture
 * right before the repaint, restore right after. Focus outside the panel is
 * never touched.
 */

/** State that a repaint may legitimately change on the same control. */
const VOLATILE_ATTRIBUTE = /^(class|style|disabled|tabindex|aria-.*)$/;

function signature(el) {
  const attributes = Array.from(el.attributes || [])
    .filter(({ name }) => !VOLATILE_ATTRIBUTE.test(name))
    .map(({ name, value }) => `${name}=${value}`)
    .sort();
  return `${el.tagName}|${attributes.join("|")}`;
}

function twins(root, key, tagName) {
  return Array.from(root.querySelectorAll(tagName)).filter((el) => signature(el) === key);
}

/** Returns null when focus is not inside ``root``. */
export function captureFocus(root) {
  const active = typeof document === "undefined" ? null : document.activeElement;
  if (!active || active === root || typeof root?.contains !== "function" || !root.contains(active)) return null;
  const key = signature(active);
  return {
    key,
    tagName: active.tagName,
    index: Math.max(0, twins(root, key, active.tagName).indexOf(active)),
    start: typeof active.selectionStart === "number" ? active.selectionStart : null,
    end: typeof active.selectionEnd === "number" ? active.selectionEnd : null,
  };
}

/**
 * Focus the same control in the new markup. If it is gone or disabled, focus
 * ``root`` itself so the reading position stays in this panel.
 */
export function restoreFocus(root, saved) {
  if (!saved || typeof root?.querySelectorAll !== "function") return;
  const matches = twins(root, saved.key, saved.tagName);
  const target = matches[saved.index] || matches[0];
  target?.focus?.({ preventScroll: true });
  if (target && document.activeElement === target) {
    if (saved.start != null && typeof target.setSelectionRange === "function") {
      try {
        target.setSelectionRange(saved.start, saved.end);
      } catch {
        /* number and email inputs reject selection ranges */
      }
    }
    return;
  }
  if (!root.hasAttribute("tabindex")) root.setAttribute("tabindex", "-1");
  root.focus?.({ preventScroll: true });
}
