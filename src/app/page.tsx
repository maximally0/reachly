import { MotionProvider } from "@/components/motion/motion-provider";
import Image from "next/image";
import { Faq } from "@/components/faq";
import { Features } from "@/components/features";
import { Hero } from "@/components/hero";
import { Integrations } from "@/components/integrations";
import { Pricing } from "@/components/pricing";
import { ProductIntro } from "@/components/product-intro";
import { SelfHosting } from "@/components/self-hosting";
import { SiteFooter } from "@/components/site-footer";
import { SiteNav } from "@/components/site-nav";
import { Workflow } from "@/components/workflow";

export default function HomePage() {
  return (
    <MotionProvider>
      <SiteNav />
      <main id="main">
        <Hero />
        <ProductIntro />
        <Features />
        <Workflow />
        <Integrations />
        <SelfHosting />
        <Pricing />

        <div className="closing">
          <div className="closing-sky">
            <Image
              src="/images/cloud-band.jpg"
              alt="Soft white clouds resting on a pale blue sky"
              fill
              sizes="100vw"
              loading="lazy"
            />
          </div>
          <Faq />
          <SiteFooter />
        </div>
      </main>
    </MotionProvider>
  );
}
