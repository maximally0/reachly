import { Send } from "lucide-react";
import { site } from "@/lib/site";

/**
 * Brand mark: a blue rounded tile with the outbound send glyph. Used in the
 * nav, the product preview and the footer, at three different sizes.
 */
export function BrandTile({ iconSize = 14 }: { iconSize?: number }) {
  return (
    <span className="brand-tile" aria-hidden="true">
      <Send size={iconSize} strokeWidth={2.2} />
    </span>
  );
}

export function BrandLockup({ iconSize = 14 }: { iconSize?: number }) {
  return (
    <span className="flex items-center gap-[10px]">
      <BrandTile iconSize={iconSize} />
      <span className="brand-name">{site.name}</span>
    </span>
  );
}
