import Image from "next/image";
import { BrandTile } from "@/components/brand";
import {
  footerProductLinks,
  footerResourceLinks,
  site,
} from "@/lib/site";

export function SiteFooter() {
  return (
    <footer>
      <div className="wrap">
        <div className="footer-grid">
          <div className="f-about">
            <div className="f-brand">
              <BrandTile />
              <span>{site.name}</span>
            </div>
            <p className="f-note">{site.footerNote}</p>
          </div>

          <div>
            <p className="f-col-label">Product</p>
            <div className="f-links">
              {footerProductLinks.map((link) => (
                <a key={link.href} href={link.href}>
                  {link.label}
                </a>
              ))}
            </div>
          </div>

          <div>
            <p className="f-col-label">Resources</p>
            <div className="f-links">
              {footerResourceLinks.map((link) => (
                <a
                  key={link.label}
                  href={link.href}
                  {...(link.href.startsWith("http")
                    ? { target: "_blank", rel: "noreferrer noopener" }
                    : {})}
                >
                  {link.label}
                </a>
              ))}
            </div>
          </div>
        </div>

        <div className="f-copy">{site.copyright}</div>
      </div>

      <div className="wordmark-zone" aria-hidden="true">
        <Image
          src="/images/cloud-band.jpg"
          alt=""
          width={1440}
          height={420}
          sizes="100vw"
          className="wm-clouds"
          loading="lazy"
        />
        <div className="wm-wash" />
        <div className="wordmark">{site.name}</div>
      </div>
    </footer>
  );
}
