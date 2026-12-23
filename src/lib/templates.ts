import t0 from "../../public/templates/saas.json";
import t1 from "../../public/templates/services.json";
import t2 from "../../public/templates/recruitment.json";
import t3 from "../../public/templates/immigration.json";
import t4 from "../../public/templates/accounting.json";
import t5 from "../../public/templates/agencies.json";
import t6 from "../../public/templates/local.json";
import t7 from "../../public/templates/investors.json";
import type { Definition } from "@/workspace/types";
export const templates = [
  {
    slug: "saas",
    description:
      "Find a founder, check their contact and open a focused draft.",
    definition: t0 as Definition,
  },
  {
    slug: "services",
    description: "Qualify service firms and prepare introductions.",
    definition: t1 as Definition,
  },
  {
    slug: "recruitment",
    description: "Look for hiring signals before drafting.",
    definition: t2 as Definition,
  },
  {
    slug: "immigration",
    description:
      "Research each practice and check for a contact before drafting.",
    definition: t3 as Definition,
  },
  {
    slug: "accounting",
    description: "Check client focus before suggesting an introduction.",
    definition: t4 as Definition,
  },
  {
    slug: "agencies",
    description: "Find agency sites and identify a relevant service.",
    definition: t5 as Definition,
  },
  {
    slug: "local",
    description: "Gather public details and route contacts to manual review.",
    definition: t6 as Definition,
  },
  {
    slug: "investors",
    description: "Collect investment evidence and save a research list.",
    definition: t7 as Definition,
  },
];
