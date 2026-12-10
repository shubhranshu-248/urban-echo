/**
 * A remembered "signed in?" hint, so the first requests can pick the cacheable public
 * view or the personal one without waiting for /me. The cookie stays the source of
 * truth: /me corrects the hint on every load.
 */
const KEY = 'ue_signed_in'

export function signedInHint(): boolean {
  try {
    return localStorage.getItem(KEY) === '1'
  } catch {
    return false
  }
}

export function setSignedInHint(signedIn: boolean) {
  try {
    if (signedIn) localStorage.setItem(KEY, '1')
    else localStorage.removeItem(KEY)
  } catch {
    // storage unavailable (private mode); the hint is only an optimisation
  }
}
