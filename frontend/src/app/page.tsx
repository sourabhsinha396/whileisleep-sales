import type { Metadata } from "next";

import { Home } from "@/components/landing/Home";

export const metadata: Metadata = {
  title: "whileisleep sales: find customers with the AI you already pay for",
  description:
    "Your Claude or ChatGPT picks the companies and writes the emails. We tell it who works there and find their work email. No API key, no AI bill. You press send.",
};

export default function Page() {
  return <Home />;
}
