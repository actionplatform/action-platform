export const RAIL_COOKIE = "ap_rail";
export const RAIL_SHORTCUT = "[";

export function railFromCookie(value: string | undefined): boolean {
  return value === "expanded";
}

export function saveRail(expanded: boolean) {
  document.cookie = `${RAIL_COOKIE}=${expanded ? "expanded" : "collapsed"}; path=/; max-age=31536000; samesite=lax`;
}

export function typingTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  return target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName);
}
