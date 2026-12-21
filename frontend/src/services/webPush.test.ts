/**
 * Device notifications (Web Push): a missing Service Worker does not leave the setting waiting
 * forever, and signing out releases the subscription on both the server and the browser.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { WORKER_READY_TIMEOUT_MS, enablePush, pushState, releasePushOnSignOut } from './webPush'

const { get, post } = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }))

vi.mock('./api', () => ({ api: { get, post } }))

const ENDPOINT = 'https://push.example/endpoint/1'

function subscription() {
  return { endpoint: ENDPOINT, unsubscribe: vi.fn(() => Promise.resolve(true)) }
}

/** Make the browser look push-capable, with the given Service Worker container. */
function stubBrowser(serviceWorker: object) {
  vi.stubGlobal('navigator', { serviceWorker })
  vi.stubGlobal('PushManager', vi.fn())
  vi.stubGlobal('Notification', { permission: 'default', requestPermission: vi.fn() })
}

function registrationWith(current: ReturnType<typeof subscription> | null) {
  return { pushManager: { getSubscription: vi.fn(() => Promise.resolve(current)) } }
}

describe('webPush', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    get.mockResolvedValue({ enabled: true, public_key: 'AQAB' })
    post.mockResolvedValue(undefined)
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  describe('when no Service Worker ever becomes ready', () => {
    const never = new Promise<never>(() => undefined)

    it('pushState settles as unsupported instead of waiting forever', async () => {
      vi.useFakeTimers()
      stubBrowser({ ready: never })
      const state = pushState()
      await vi.advanceTimersByTimeAsync(WORKER_READY_TIMEOUT_MS)
      await expect(state).resolves.toBe('unsupported')
    })

    it('enablePush rejects instead of leaving the button pending', async () => {
      vi.useFakeTimers()
      stubBrowser({ ready: never })
      vi.stubGlobal('Notification', {
        permission: 'default',
        requestPermission: () => Promise.resolve('granted'),
      })
      const enabling = enablePush()
      const settled = expect(enabling).rejects.toThrow('service worker not ready')
      await vi.advanceTimersByTimeAsync(WORKER_READY_TIMEOUT_MS)
      await settled
      expect(post).not.toHaveBeenCalled()
    })
  })

  it('pushState still answers from the server when the worker is ready', async () => {
    stubBrowser({ ready: Promise.resolve(registrationWith(subscription())) })
    post.mockResolvedValue({ subscribed: true })
    await expect(pushState()).resolves.toBe('on')
    expect(post).toHaveBeenCalledWith('/api/notifications/push/status', { endpoint: ENDPOINT })
  })

  describe('releasePushOnSignOut', () => {
    it('removes the registration from the server and unsubscribes the browser', async () => {
      const current = subscription()
      stubBrowser({ getRegistration: () => Promise.resolve(registrationWith(current)) })
      await releasePushOnSignOut()
      expect(post).toHaveBeenCalledWith('/api/notifications/push/unsubscribe', {
        endpoint: ENDPOINT,
      })
      expect(current.unsubscribe).toHaveBeenCalledOnce()
    })

    it('unsubscribes the browser even when the server cannot be reached, without rejecting', async () => {
      const current = subscription()
      stubBrowser({ getRegistration: () => Promise.resolve(registrationWith(current)) })
      post.mockRejectedValue(new TypeError('Failed to fetch'))
      await expect(releasePushOnSignOut()).resolves.toBeUndefined()
      expect(current.unsubscribe).toHaveBeenCalledOnce()
    })

    it('does nothing when this browser has no worker or no subscription', async () => {
      stubBrowser({ getRegistration: () => Promise.resolve(undefined) })
      await releasePushOnSignOut()
      stubBrowser({ getRegistration: () => Promise.resolve(registrationWith(null)) })
      await releasePushOnSignOut()
      expect(post).not.toHaveBeenCalled()
    })

    it('does nothing in a browser without Web Push', async () => {
      await releasePushOnSignOut()
      expect(post).not.toHaveBeenCalled()
    })
  })
})
