/** Where the service answers: the parent of the admin page, also below a proxy path. */
export const serviceRoot = (page = location.href) => new URL('../', page).href.replace(/\/$/, '')

/** The port of the service on its own machine. Behind a proxy the page only knows the proxy's port. */
export function servicePort(fallback: number, page = location.href): string {
  const { pathname, port } = new URL(page)
  return /^\/admin(\/|$)/.test(pathname) && port ? port : String(fallback)
}
