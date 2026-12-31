# Production record routes

Each fixture serves a dynamic GET endpoint on IPv4 loopback. The framework resolves the key in `/records/:key` and calls the same conversion and range check as `automation/server/fixture.mjs`. A valid key returns status 200 with the ID, label and group. An invalid key returns status 400 with the error message. Both shapes use compact JSON and `Cache-Control: no-store, no-transform`.

Use `prepare(tool,base)` from `adapter.py` with a workspace reserved for the server fixtures. It installs the reviewed packages and runs the required production builds. Launch `app.serve(port)` with `cwd=app.root` and `env=app.env`. The command starts one foreground process and the caller owns its lifetime. For a functional check, run `python3 -B check.py` from a scratch directory. Optional product IDs limit the selection.

The client requests `Accept-Encoding: identity` consistently. Changing the header can enable negotiated compression on servers such as Krate. The checker verifies status, media type, exact bytes, the absence of a compressed representation, the no-store policy and HTTP connection reuse. It includes simple decimal and invalid keys plus a few additional cases accepted by JavaScript's Number conversion.

| Tools | Production path |
| --- | --- |
| Krate | Generated Node deployment. A framework rewrite maps the common path to the required API directory. |
| Next.js | Dynamic App Router handler under next start. |
| Astro | On-demand endpoint in the standalone Node adapter. |
| Nuxt | Nitro Node build with a named GET route. |
| SvelteKit | Server route with the Node adapter. |
| Remix | Remix Fetch router and Node request listener. An additional pattern handles single dotted keys because the ordinary matcher treats dots as delimiters. |
| React Router | Production framework build with a resource loader and the official Node listener. |
| SolidStart and TanStack Start | Vite server builds with the same small Node HTTP bridge to each production Fetch entry. The bridge delegates route matching and response creation to the framework. |
| Qwik City | Client and Node server builds using the Node middleware and a file-based endpoint. Static generation is disabled. |
| Fresh | Deno Vite build and native Deno process serving the Fresh file route. |

The pinned setup helper is shared with `automation/behavior/web`. Fresh additionally primes the Deno module cache during setup, then runs the build and service in cached-only mode. React Router uses matching framework and Node packages. Remix uses its Node router directly with no browser assets to compile.
