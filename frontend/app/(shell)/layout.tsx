import type { ReactNode } from "react";
import { AppShell } from "@/components";

/*
  A layout wraps every route inside its folder. The folder is named with
  brackets, which makes it a route group: it organises files without becoming
  part of the URL, so this layout applies to "/" and not to "/shell".

  The pages that are tools rather than screens, /components and /setup-check,
  sit outside this group and so do not get a sidebar.
*/

export default function ShellLayout({ children }: { children: ReactNode }) {
  return <AppShell>{children}</AppShell>;
}
