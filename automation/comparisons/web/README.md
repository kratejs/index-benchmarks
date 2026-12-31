# Matched web catalogue

Every app contains the same 100 labels from Product 000 through Product 099. The single search field matches a case-insensitive substring. Only matching rows are present in the results list. Entering Product 04 yields ten rows, then Product 042 yields one. Clearing restores all 100. The heading, input attributes and CSS are shared.

## Running an app

Call `prepare(tool, base)` from `adapter.py` once, using an empty writable base for these fixtures. It reuses the web behavior install helper and package pins. Setup installs the local tools, preloads Fresh's Deno modules and writes the initial source files. The temporary home, package caches and build inputs stay under the base directory. Development tools and browsers used by the caller live outside the app.

* Run `app.build` with `cwd=app.root` and `env=app.env`. Wait for its exit status.
* Start `app.serve(port)` with the same working directory and environment. Open the root on IPv4 loopback. Stop the process before rebuilding.
* Call `app.edit(n)` to change only the literal `data-round` attribute on `#results`. Its initial value is 0. Rebuild and inspect the rendered attribute in a fresh browser context.
* Exercise `#query` using normal browser input events. Check list contents as well as the count under `#results li`. Server-rendered controls can appear before their interactive code is ready.

## Production targets

| Tool | Build and interaction |
| --- | --- |
| Krate | Static TSX page using the native createSignal API |
| Next.js | App Router static export with one React client component |
| Astro | Static Astro page with a bundled browser script that filters its existing row elements |
| Nuxt | Prerendered Vue page using ref, computed and v-model |
| SvelteKit | adapter-static with state and derived runes |
| Remix | Custom static packaging of Remix 3 component rendering and its production asset server |
| React Router | Framework-mode build with the Vite plugin and a prerendered root route |
| SolidStart | Production Vite Fetch entry on Node, Solid signals and For |
| Vite React | Client-rendered static React build using the React plugin |
| Angular | Production application builder, signals, computed and keyed lists |
| Qwik City | Client and SSR Vite builds with the static adapter, resumable signal and input event |
| TanStack Start | Production Vite Fetch entry on Node, React client state |
| Gatsby | Static Gatsby build and hydrated React state |
| Fresh | Deno Vite build and server, with a Preact island and Preact Signals |

Remix 3 normally compiles browser assets on demand. The fixture materialises its import map, the compiled module graph and streamed HTML as files ahead of serving. That packaging step belongs to this example. React Router uses additional pinned framework-mode packages. Fresh pins its Vite plugin, Vite, Preact and signals in deno.json. Astro needs only a standard input listener for this interaction.

Static outputs use Python's loopback file server. SolidStart and TanStack Start share a small Node adapter for generated static assets and Fetch responses. Fresh serves its own production output. These deployment paths and hydration strategies differ. Build and browser observations apply to the complete specified fixture and host.
