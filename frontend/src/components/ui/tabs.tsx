import { Tabs as Primitive } from "radix-ui";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

const listStyles = {
  segmented: "inline-flex h-8 w-max items-center rounded-lg bg-muted p-0.75 align-top",
  underline: "inline-flex h-11.5 w-max items-center gap-6 align-top",
  pill: "inline-flex max-w-full items-center rounded-lg bg-muted p-0.5",
  inset: "flex h-8 rounded-lg bg-muted p-0.75",
};

const triggerStyles = {
  segmented:
    "inline-flex h-6.25 shrink-0 items-center justify-center rounded-md border border-transparent px-3 text-body font-medium whitespace-nowrap text-foreground/60 transition-colors hover:text-foreground focus-visible:-outline-offset-2 data-[state=active]:bg-outline-control data-[state=active]:text-foreground data-[state=active]:shadow-sm dark:data-[state=active]:border-input",
  underline:
    "inline-flex h-full shrink-0 items-center justify-center gap-1.5 border-x border-b-2 border-transparent pt-0.5 text-body font-medium whitespace-nowrap text-muted-foreground transition-colors hover:text-foreground focus-visible:rounded-md focus-visible:-outline-offset-2 data-[state=active]:border-b-foreground data-[state=active]:text-foreground",
  pill: "rounded-md px-2 py-1 text-muted-foreground data-[state=active]:bg-card data-[state=active]:text-foreground data-[state=active]:shadow-(--shadow-card)",
  inset:
    "rounded-md text-body text-muted-foreground data-[state=active]:bg-background data-[state=active]:font-medium data-[state=active]:text-foreground data-[state=active]:shadow-card dark:data-[state=active]:bg-outline-control",
};

type TabsAppearance = keyof typeof listStyles;

export const Tabs = Primitive.Root;
export const TabsContent = Primitive.Content;

export function TabsList({
  appearance = "segmented",
  className,
  ...props
}: ComponentProps<typeof Primitive.List> & { appearance?: TabsAppearance }) {
  return <Primitive.List className={cn(listStyles[appearance], className)} {...props} />;
}

export function TabsTrigger({
  appearance = "segmented",
  className,
  ...props
}: ComponentProps<typeof Primitive.Trigger> & { appearance?: TabsAppearance }) {
  return (
    <Primitive.Trigger
      className={cn(triggerStyles[appearance], "disabled:opacity-50", className)}
      {...props}
    />
  );
}
