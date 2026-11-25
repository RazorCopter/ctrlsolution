import { cn } from "@/lib/utils";

export const tabClass = cn(
  "-mb-px border-b-2 border-transparent px-4 py-2.5 text-sm font-medium text-muted-foreground transition-colors hover:text-foreground",
  "data-[state=active]:border-accent data-[state=active]:text-foreground",
);
