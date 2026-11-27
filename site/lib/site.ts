export const REPO = "https://github.com/JamesKevinJones/forgeai";
export const PORTFOLIO = "https://portfolio-website-eight-kappa-iwtiz3w2ef.vercel.app";
export const SITE_URL = "https://jameskevinjones.github.io/forgeai/";

/**
 * GoatCounter site code (the "xyz" in xyz.goatcounter.com). Empty = no analytics script at
 * all. Cookie-free, aggregate counts only. The script is pinned to count.v5.js and checked
 * with SRI, so a changed file on gc.zgo.at is refused by the browser instead of run.
 */
export const GOATCOUNTER = "forgeai-kevin";
export const GOATCOUNTER_SCRIPT = {
  src: "https://gc.zgo.at/count.v5.js",
  integrity: "sha384-atnOLvQb9t+jTSipvd75X2yginT4PjVbqDdlJAmxMm+wYElFmeR6EmLP5bYeoRVQ",
};

/** Link to a file in the repo, so every quoted artifact can be checked at its source. */
export const blob = (path: string) => `${REPO}/blob/main/${path}`;
