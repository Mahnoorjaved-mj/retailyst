// Access and refresh tokens are kept in localStorage (ADR 0018). The refresh token works
// once: every refresh saves the new pair over the old one.
const ACCESS_KEY = "retailyst.access";
const REFRESH_KEY = "retailyst.refresh";

export interface TokenPair {
  access_token: string;
  refresh_token: string;
}

export const tokens = {
  access: () => localStorage.getItem(ACCESS_KEY),
  refresh: () => localStorage.getItem(REFRESH_KEY),
  save(pair: TokenPair) {
    localStorage.setItem(ACCESS_KEY, pair.access_token);
    localStorage.setItem(REFRESH_KEY, pair.refresh_token);
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
  },
};

/** Fired when the session ends (refresh failed). The auth provider listens for it. */
export const SESSION_EXPIRED_EVENT = "retailyst:session-expired";
