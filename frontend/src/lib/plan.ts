/**
 * What the paid plan costs a month in US dollars, and the most it can bring in 30 days when the credits go on that
 * alone, within what we allow a day. Dodo has the price that is charged. Change these with CREDITS, the credits a month
 * and the daily limits in the backend.
 */
export const PLAN = {
  price: 19,
  credits: 750,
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
};

export const VIDEOS_PER_TOPIC = 15;

export const { price: PRICE, credits: CREDITS, most: AT_MOST } = PLAN;

/** One month that has some of everything: 360 credits, 100, 160 and 120. */
export const MIX = { emails: 100, topics: 50, reddit: 100, x: 200 };
