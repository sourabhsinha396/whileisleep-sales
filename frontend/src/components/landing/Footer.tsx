import Link from "next/link";

import { LogoMark } from "@/components/shell/LogoMark";

/**
 * Every page someone can find without an account. A new kind of page, such as alternatives to other tools, is a new
 * group here, and the columns make room for it.
 */
const GROUPS: { title: string; links: [label: string, href: string][] }[] = [
  {
    title: "Product",
    links: [
      ["How it works", "/#demo"],
      ["Pricing", "/#pricing"],
      ["Questions", "/#questions"],
    ],
  },
  {
    title: "For agents",
    links: [
      ["llms.txt", "/llms.txt"],
      ["Skill", "/skill.md"],
    ],
  },
  {
    title: "Company",
    links: [
      ["whileisleep.chat", "https://whileisleep.chat"],
      ["Book a demo", "/demo"],
      ["Log in", "/login"],
      ["Sign up", "/signup"],
    ],
  },
  {
    title: "Legal",
    links: [
      ["Privacy", "/privacy"],
      ["Terms", "/terms"],
      ["Refunds", "/refunds"],
    ],
  },
];

/**
 * Files from the backend, and other sites, aren't pages of ours to preload. A part of the homepage is the browser's to
 * scroll to.
 */
const isPage = (href: string) => /^\/[^.#]*$/.test(href);

export function Footer() {
  return (
    <footer className="mx-auto max-w-[88rem] px-5 pt-16 pb-10 sm:px-7 md:pt-20">
      <div className="grid gap-12 lg:grid-cols-12">
        <div className="lg:col-span-4">
          <Link
            href="/"
            className="flex w-fit items-center gap-2.5 text-lg font-bold tracking-tight"
          >
            <LogoMark className="size-9" />
            whileisleep sales
          </Link>
          <p className="mt-4 text-sm text-muted-foreground">
            Find customers with the AI you already pay for.
          </p>
        </div>
        <nav
          aria-label="Footer"
          className="grid grid-cols-[repeat(auto-fill,minmax(8rem,1fr))] gap-x-6 gap-y-10 lg:col-span-8"
        >
          {GROUPS.map(({ title, links }) => (
            <section key={title}>
              <h2 className="text-sm font-semibold">{title}</h2>
              <ul className="mt-4 flex flex-col gap-3 text-sm text-muted-foreground">
                {links.map(([label, href]) => (
                  <li key={href}>
                    {isPage(href) ? (
                      <Link href={href} className="hover:text-foreground">
                        {label}
                      </Link>
                    ) : (
                      <a href={href} className="hover:text-foreground">
                        {label}
                      </a>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </nav>
      </div>
      <p className="mt-14 border-t pt-7 text-xs text-muted-foreground">
        &copy; {new Date().getFullYear()} whileisleep. All rights reserved.
      </p>
    </footer>
  );
}
