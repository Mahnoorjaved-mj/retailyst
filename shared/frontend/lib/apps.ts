/** What each child app tells the platform about itself (name, path, sidebar text). */
export type AppKey = "assortment" | "stock" | "pricing" | "assistant";

export interface AppInfo {
  key: AppKey;
  name: string;
  path: string;
  description: string;
  /** A short line shown under the app name, for example "Products bought together". */
  tagline: string;
}
