import { Switch as Primitive } from "radix-ui";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

export function Switch({ className, ...props }: ComponentProps<typeof Primitive.Root>) {
  return (
    <Primitive.Root
      data-slot="switch"
      className={cn(
        "control-focus inline-flex h-(--switch-height) w-8 shrink-0 items-center rounded-full border border-transparent p-0 disabled:opacity-50 data-[state=unchecked]:bg-(--switch-track-off) data-[state=checked]:bg-primary",
        className,
      )}
      {...props}
    >
      <Primitive.Thumb
        data-slot="switch-thumb"
        className="size-icon rounded-full transition-transform data-[state=unchecked]:bg-(--switch-thumb-off) data-[state=unchecked]:ring-1 data-[state=unchecked]:ring-inset data-[state=unchecked]:ring-(--switch-thumb-off-outline) data-[state=checked]:translate-x-3.5 data-[state=checked]:bg-(--switch-thumb-on) forced-colors:forced-color-adjust-none"
      />
    </Primitive.Root>
  );
}
