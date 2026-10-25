import { inject } from 'vue'

export const portalContextKey = Symbol('portal-context')

export function usePortalContext() {
  const context = inject(portalContextKey)
  if (!context) {
    throw new Error('Portal views must be rendered inside PortalLayout.')
  }
  return context
}
