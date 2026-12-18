/** What the browser offers for keeping data (D35 risks, PRD R15). */

/** iPhone and iPad Safari outside a Home Screen app: there Safari can clear site data after 7 days of use without a visit. */
export function needsHomeScreenHint(userAgent: string, platform: string, maxTouchPoints: number, standalone: boolean): boolean {
  const ios = /iPhone|iPad|iPod/.test(userAgent) || (platform === "MacIntel" && maxTouchPoints > 1);
  return ios && !standalone;
}

export function isStandalone(): boolean {
  return matchMedia("(display-mode: standalone)").matches || (navigator as { standalone?: boolean }).standalone === true;
}

/** Asks the browser to keep this site's data; undefined when the browser has no such request. */
export async function requestPersist(): Promise<boolean | undefined> {
  return navigator.storage?.persist ? navigator.storage.persist() : undefined;
}
