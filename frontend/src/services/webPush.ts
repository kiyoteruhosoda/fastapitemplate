/**
 * Subscribing to device notifications (Web Push) (ADR-0081 §3).
 *
 * Has the browser's Service Worker create a subscription and hands its destination (endpoint)
 * and keys to the server. Receiving and showing notifications is the Service Worker's job
 * (`public/push-sw.js`).
 *
 * WARNING: **Subscriptions are per browser; registrations are per user.** Signing out removes
 * both ({@link releasePushOnSignOut}), but a session that merely expired leaves them, so someone
 * else signing in on the same browser can still find the previous user's subscription. Always ask
 * the server whether it is on (`/push/status`).
 */
import { api } from './api'

interface PushConfig {
  enabled: boolean
  public_key: string | null
}

export type PushState =
  /** This browser can't handle Web Push (e.g. Safari on iOS not added to the home screen). */
  | 'unsupported'
  /** The server isn't configured to send. */
  | 'unavailable'
  /** Notifications are denied (only the browser settings can undo it). */
  | 'denied'
  | 'off'
  | 'on'

export function pushSupported(): boolean {
  return 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window
}

/** Convert a base64url public key into the form `pushManager.subscribe` accepts. */
export function applicationServerKey(publicKey: string): Uint8Array<ArrayBuffer> {
  const padded = publicKey
    .replace(/-/g, '+')
    .replace(/_/g, '/')
    .padEnd(Math.ceil(publicKey.length / 4) * 4, '=')
  const raw = atob(padded)
  const bytes = new Uint8Array(new ArrayBuffer(raw.length))
  for (let i = 0; i < raw.length; i += 1) bytes[i] = raw.charCodeAt(i)
  return bytes
}

/** How long to wait for the Service Worker before giving up. */
export const WORKER_READY_TIMEOUT_MS = 10_000

/**
 * The active Service Worker registration, or a rejection when none becomes ready in time.
 *
 * WARNING: **`navigator.serviceWorker.ready` never settles when no worker gets registered**
 * (registration failed, or the worker failed to install). Awaiting it bare leaves the caller
 * waiting forever, and the setting stuck on "Loading...".
 */
async function readyRegistration(): Promise<ServiceWorkerRegistration> {
  let timer = 0
  const timeout = new Promise<never>((_resolve, reject) => {
    timer = window.setTimeout(() => {
      reject(new Error('service worker not ready'))
    }, WORKER_READY_TIMEOUT_MS)
  })
  try {
    return await Promise.race([navigator.serviceWorker.ready, timeout])
  } finally {
    window.clearTimeout(timer)
  }
}

async function currentSubscription(): Promise<PushSubscription | null> {
  const registration = await readyRegistration()
  return registration.pushManager.getSubscription()
}

export async function pushState(): Promise<PushState> {
  if (!pushSupported()) return 'unsupported'
  const config = await api.get<PushConfig>('/api/notifications/push')
  if (!config.enabled) return 'unavailable'
  if (Notification.permission === 'denied') return 'denied'
  let subscription: PushSubscription | null
  try {
    subscription = await currentSubscription()
  } catch {
    // No worker to receive with: this browser can't take notifications as it is now
    return 'unsupported'
  }
  if (!subscription) return 'off'
  const status = await api.post<{ subscribed: boolean }>('/api/notifications/push/status', {
    endpoint: subscription.endpoint,
  })
  return status.subscribed ? 'on' : 'off'
}

/** Ask for permission, subscribe, and hand it to the server. Returns `denied` if not allowed. */
export async function enablePush(): Promise<PushState> {
  const config = await api.get<PushConfig>('/api/notifications/push')
  if (!config.enabled || !config.public_key) return 'unavailable'
  if ((await Notification.requestPermission()) !== 'granted') return 'denied'

  const registration = await readyRegistration()
  let subscription = await registration.pushManager.getSubscription()
  if (subscription) {
    // An old subscription handed to a server whose key changed won't deliver. Recreate it if the
    // public key differs.
    const current = subscription.options.applicationServerKey
    const expected = applicationServerKey(config.public_key)
    const same =
      current !== null &&
      new Uint8Array(current).length === expected.length &&
      new Uint8Array(current).every((byte, i) => byte === expected[i])
    if (!same) {
      await subscription.unsubscribe()
      subscription = null
    }
  }
  subscription ??= await registration.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: applicationServerKey(config.public_key),
  })
  await api.post('/api/notifications/push/subscribe', subscription.toJSON())
  return 'on'
}

/** Remove it from the server and unsubscribe the browser too. */
export async function disablePush(): Promise<PushState> {
  const subscription = await currentSubscription()
  if (subscription) {
    await api.post('/api/notifications/push/unsubscribe', { endpoint: subscription.endpoint })
    await subscription.unsubscribe()
  }
  return 'off'
}

/**
 * Stop notifications to this browser when its user signs out. Never rejects (best effort).
 *
 * Without this the server keeps the registration, and notices addressed to the signed-out user
 * keep appearing on a device they left (or in front of the next person to use it).
 *
 * WARNING: Call it **before** `POST /api/auth/logout`: the server needs the session to know whose
 * registration to remove. The browser side is unsubscribed even if that request fails, so the
 * push service stops delivering either way.
 *
 * Asks for the registration instead of waiting for `ready`, so a browser with no worker does
 * not hold up the sign-out.
 */
export async function releasePushOnSignOut(): Promise<void> {
  if (!pushSupported()) return
  try {
    const registration = await navigator.serviceWorker.getRegistration()
    const subscription = await registration?.pushManager.getSubscription()
    if (!subscription) return
    try {
      await api.post('/api/notifications/push/unsubscribe', { endpoint: subscription.endpoint })
    } finally {
      await subscription.unsubscribe()
    }
  } catch {
    // Signing out goes on regardless
  }
}
