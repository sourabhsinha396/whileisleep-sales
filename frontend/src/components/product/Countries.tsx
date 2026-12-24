"use client";

import { Combobox } from "@base-ui/react/combobox";
import { Check, ChevronDown, Search, X } from "lucide-react";

import { COUNTRIES, countryName, isCountry } from "@/lib/countries";

/** Pick any number of countries from a list that can be searched. */
export function Countries({
  value,
  onChange,
}: {
  value: string[];
  onChange: (codes: string[]) => void;
}) {
  return (
    <div>
      <Combobox.Root
        multiple
        items={COUNTRIES}
        value={value}
        onValueChange={onChange}
        itemToStringLabel={countryName}
        filter={isCountry}
        autoHighlight
      >
        <Combobox.Label className="mb-1.5 block text-sm font-medium">
          Countries their companies are in
        </Combobox.Label>
        <Combobox.Trigger className="flex h-11 w-full items-center justify-between gap-2 rounded-lg border border-input bg-background px-3.5 text-left text-sm outline-none transition focus-visible:border-primary focus-visible:ring-3 focus-visible:ring-primary/15 data-popup-open:border-primary data-popup-open:ring-3 data-popup-open:ring-primary/15">
          {value.length === 0
            ? "Anywhere"
            : value.length === 1
              ? "1 country"
              : `${value.length} countries`}
          <ChevronDown
            className="size-4 shrink-0 text-muted-foreground"
            aria-hidden="true"
          />
        </Combobox.Trigger>
        <Combobox.Portal>
          <Combobox.Positioner sideOffset={6} className="z-50">
            <Combobox.Popup
              aria-label="Countries"
              className="w-(--anchor-width) min-w-64 origin-(--transform-origin) overflow-hidden rounded-xl border bg-popover text-popover-foreground shadow-lg outline-none transition-[opacity,transform] duration-150 data-ending-style:scale-95 data-ending-style:opacity-0 data-starting-style:scale-95 data-starting-style:opacity-0"
            >
              <div className="flex items-center gap-2 border-b px-3.5">
                <Search
                  className="size-4 shrink-0 text-muted-foreground"
                  aria-hidden="true"
                />
                <Combobox.Input
                  aria-label="Search countries"
                  placeholder="Search countries"
                  className="h-11 min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground/70"
                />
              </div>
              <Combobox.Empty className="px-3.5 py-6 text-center text-sm text-muted-foreground empty:hidden">
                No country by that name
              </Combobox.Empty>
              <Combobox.List className="max-h-[min(16rem,calc(var(--available-height)-3.5rem))] scroll-py-1 overflow-y-auto overscroll-contain p-1 data-empty:p-0">
                {(code: string) => (
                  <Combobox.Item
                    key={code}
                    value={code}
                    className="flex cursor-default select-none items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-sm outline-none data-highlighted:bg-accent data-highlighted:text-accent-foreground"
                  >
                    {countryName(code)}
                    <Combobox.ItemIndicator>
                      <Check
                        className="size-4 text-primary"
                        aria-hidden="true"
                      />
                    </Combobox.ItemIndicator>
                  </Combobox.Item>
                )}
              </Combobox.List>
            </Combobox.Popup>
          </Combobox.Positioner>
        </Combobox.Portal>
      </Combobox.Root>
      {value.length ? (
        <ul className="mt-2 flex flex-wrap gap-1.5">
          {value.map((code) => (
            <li
              key={code}
              className="flex items-center gap-1 rounded-full bg-muted py-1 pr-1 pl-3 text-sm"
            >
              {countryName(code)}
              <button
                type="button"
                aria-label={`Remove ${countryName(code)}`}
                onClick={() => onChange(value.filter((c) => c !== code))}
                className="grid size-6 place-items-center rounded-full text-muted-foreground hover:bg-background hover:text-foreground"
              >
                <X className="size-3.5" aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
