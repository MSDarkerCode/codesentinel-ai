"use client";

import { Monitor, Moon, Sun, type LucideIcon } from "lucide-react";
import { useTheme } from "next-themes";
import { useSyncExternalStore } from "react";
import { Button } from "@/components/ui/button";

const options: { value: string; label: string; Icon: LucideIcon }[] = [
  { value: "system", label: "System", Icon: Monitor },
  { value: "light", label: "Light", Icon: Sun },
  { value: "dark", label: "Dark", Icon: Moon },
];

const subscribe = () => () => {};

export function ThemeToggle() {
  const { theme, setTheme } = useTheme();
  // The stored theme is only known in the browser; render no selection on the server and during
  // hydration so the markup matches.
  const mounted = useSyncExternalStore(
    subscribe,
    () => true,
    () => false,
  );

  return (
    <div role="group" aria-label="Theme" className="inline-flex gap-1">
      {options.map(({ value, label, Icon }) => {
        const selected = mounted && theme === value;
        return (
          <Button
            key={value}
            variant={selected ? "secondary" : "ghost"}
            size="sm"
            aria-pressed={selected}
            onClick={() => setTheme(value)}
          >
            <Icon aria-hidden className="size-4" />
            {label}
          </Button>
        );
      })}
    </div>
  );
}
