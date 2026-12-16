import { Avatar as RadixAvatar } from "radix-ui";
import { cn } from "@/lib/utils";

export function Avatar({ src, initials, className }: { src?: string; initials: string; className?: string }) {
  return (
    <RadixAvatar.Root
      aria-hidden="true"
      className={cn(
        "relative inline-flex aspect-square h-6 w-auto shrink-0 items-center justify-center overflow-hidden rounded-full bg-muted text-caption",
        className,
      )}
    >
      {src && <RadixAvatar.Image src={src} alt="" className="absolute inset-0 size-full object-cover" />}
      <RadixAvatar.Fallback>{initials}</RadixAvatar.Fallback>
    </RadixAvatar.Root>
  );
}
