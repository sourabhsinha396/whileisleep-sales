import type { Metadata } from "next";

import { Home } from "@/components/landing/Home";

export const metadata: Metadata = {
  title: "whileisleep sales: your agent finds leads, you press send",
  description:
    "Claude or ChatGPT finds companies that need what you sell and drafts the email. You read it and press send.",
};

export default function Page() {
  return <Home />;
}
