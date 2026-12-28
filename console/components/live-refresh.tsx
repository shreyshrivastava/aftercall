"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

/** Fetches the page's data again every few seconds, so calls appear without a reload.
 *  Waits while the tab is hidden, someone is typing a name to claim, or the mouse is on a row (so it can't move). */
export function LiveRefresh() {
  const router = useRouter();
  useEffect(() => {
    const timer = setInterval(() => {
      const busy = document.activeElement?.tagName === "INPUT" || document.querySelector("tbody tr:hover, main ul li:hover");
      if (!document.hidden && !busy) router.refresh();
    }, 3000);
    return () => clearInterval(timer);
  }, [router]);
  return null;
}
