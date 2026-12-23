import { Workspace } from "@/workspace/workspace";
import "@/workspace/theme.css";

export const metadata = {
  title: "Workspace",
  robots: { index: false, follow: false },
};
export default function AppPage() {
  return <Workspace />;
}
