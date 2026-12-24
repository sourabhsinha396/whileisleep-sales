import type { PlanName } from "@/lib/api";

/**
 * What the paid plans cost a month in US dollars, and the most they can bring in 30 days when the credits go on that
 * alone, within what we allow a day. Dodo has the price that is charged. Change these with CREDITS, the credits a month
 * and the daily limits in the backend.
 */
export const PLANS: Record<
  PlanName,
  {
    name: string;
    price: number;
    credits: number;
    who: string;
    most: { emails: number; topics: number; reddit: number; x: number };
  }
> = {
  starter: {
    name: "Starter",
    price: 19,
    credits: 750,
    who: "For one product",
    most: {
      // The most we promise. We find about one in three, so it takes some 75 searches for people: 650 credits, and the
      // other 100 are for checking addresses we aren't sure of.
      emails: 250,
      // 10 topics a day at 2 credits, 600 in all. We check 15 videos for each.
      topics: 300,
      // 10 a day, from 4 subreddits at 4 credits, 480 in all.
      reddit: 300,
      // 3 topics a day at 6 credits, with 10 posts each, 540 in all.
      x: 900,
    },
  },
  pro: {
    name: "Pro",
    price: 99,
    credits: 5000,
    who: "For more outreach, or several products",
    most: {
      // 3,900 credits, and the rest for checks. It takes the 150 lookups a day that Pro may do.
      emails: 1500,
      // Google's searches are shared by everyone, so not more than on Starter.
      topics: 300,
      // Five products at Starter's daily limits: 2,400 and 2,700 credits.
      reddit: 1500,
      x: 4500,
    },
  },
};

export const VIDEOS_PER_TOPIC = 15;

/** The cheapest paid plan, which is what the free one is compared with. */
export const { price: PRICE, credits: CREDITS, most: AT_MOST } = PLANS.starter;

/** One month on Starter that has some of everything: 360 credits, 100, 160 and 120. */
export const MIX = { emails: 100, topics: 50, reddit: 100, x: 200 };
