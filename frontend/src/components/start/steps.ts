import type { Step } from "@/lib/api";

/** The words of a step, and where it is done, below /w/<key>/. Few words: people skim a list like this. */
export const TEXTS: Record<
  string,
  { title: string; about: string; action: string; page: string }
> = {
  buyers: {
    title: "Check who you sell to",
    about: "From your website, we think it's these.",
    action: "Looks right",
    page: "product?tab=audiences",
  },
  email: {
    title: "See who to write to",
    about:
      "We found people who fit, and wrote to each. Read the emails, and send the ones you like.",
    action: "See who we picked",
    page: "today",
  },
  reply: {
    title: "Reply to a post on Reddit or X",
    about:
      "People there already talk about what you solve. Help one of them, in your own words.",
    action: "See Reddit posts",
    page: "reddit",
  },
  agent: {
    title: "Put your Claude or ChatGPT on it",
    about:
      "It finds companies that need you now. We add who to write to there, and the drafts wait here for your yes.",
    action: "Connect it",
    page: "agent",
  },
  address: {
    title: "Your postal address",
    about: "Sales emails need one",
    action: "Add it",
    page: "product?tab=sender",
  },
};

/** How far along they are. The optional ones don't count. */
export function progress(steps: Step[]) {
  const known = steps.filter((step) => TEXTS[step.key]);
  const essential = known.filter((step) => !step.optional);
  const next = essential.find((step) => !step.done);
  return {
    essential,
    optional: known.filter((step) => step.optional),
    done: essential.filter((step) => step.done).length,
    next,
    finished: !next,
  };
}
